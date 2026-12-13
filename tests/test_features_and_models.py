"""Unit tests for src.features.build_features and src.models.anomaly_pipeline."""

from __future__ import annotations

import json
import unittest

import numpy as np
import pandas as pd

from src.data.clean_up import build_work_audit_table
from src.features.build_features import build_work_features
from src.models.anomaly_pipeline import compute_surrogate_attributions, run_scoring


def _make_synthetic_datasets() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create a 40-work synthetic dataset with baseline works and explicit anomaly edge cases."""
    sanctioned_rows: list[dict] = []
    exp_rows: list[dict] = []
    exp_sr = 1

    # 35 normal baseline works across 5 IDAs, 5 MPs, and 5 distinct vendors
    for i in range(1, 36):
        wid = f"WS/MP1/{2025}-{2026}/{1000 + i}"
        ida_idx = (i % 5) + 1
        vendor_idx = (i % 5) + 1
        amt = 300_000.0 + (i % 7) * 25_000.0
        rec_dt = pd.Timestamp("2025-01-01") + pd.Timedelta(days=i)
        sanc_dt = rec_dt + pd.Timedelta(days=30 + (i % 10))
        exp_dt = sanc_dt + pd.Timedelta(days=40 + (i % 15))

        sanctioned_rows.append(
            {
                "sr_no": i,
                "work_category": "Normal/Others",
                "work_id": wid,
                "mp_code": f"MP{ida_idx}",
                "financial_year": "2025-2026",
                "work_seq_id": 1000 + i,
                "activity_code": "11.9",
                "activity_name": "Construction of roads",
                "state": "Uttar Pradesh",
                "ida": f"DIST{ida_idx}(DM DIST{ida_idx}_IDA)",
                "district": f"DIST{ida_idx}",
                "ida_authority": f"DM DIST{ida_idx}_IDA",
                "mp_name": f"MP {ida_idx}",
                "mp_name_norm": f"MP {ida_idx}",
                "constituency": f"CONST {ida_idx}",
                "constituency_norm": f"CONST {ida_idx}",
                "work_description": "Baseline road work",
                "recommended_date": rec_dt,
                "sanction_date": sanc_dt,
                "sanction_amount": amt,
                "work_status": "Physical Inspection",
                "days_to_sanction": (sanc_dt - rec_dt).days,
            }
        )
        # Split into 2 normal installments
        for part in (0.6, 0.4):
            exp_rows.append(
                {
                    "sr_no": exp_sr,
                    "state": "Uttar Pradesh",
                    "work_id": wid,
                    "mp_code": f"MP{ida_idx}",
                    "financial_year": "2025-2026",
                    "work_seq_id": 1000 + i,
                    "activity_code": "11.9",
                    "activity_name": "Construction of roads",
                    "ida": f"DIST{ida_idx}(DM DIST{ida_idx}_IDA)",
                    "district": f"DIST{ida_idx}",
                    "ida_authority": f"DM DIST{ida_idx}_IDA",
                    "mp_name": f"MP {ida_idx}",
                    "mp_name_norm": f"MP {ida_idx}",
                    "constituency": f"CONST {ida_idx}",
                    "constituency_norm": f"CONST {ida_idx}",
                    "expenditure_date": exp_dt,
                    "vendor_name": f"VENDOR {vendor_idx}",
                    "vendor_name_norm": f"VENDOR {vendor_idx}",
                    "payment_status": "Payment Success",
                    "disbursed_amount": round(amt * part, 2),
                }
            )
            exp_sr += 1

    # Anomaly 1: Duplicate burst work (4 exact duplicate rows)
    sanctioned_rows.append(
        {
            "sr_no": 36,
            "work_category": "Normal/Others",
            "work_id": "WS/MP99/2025-2026/9001",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9001,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "state": "Uttar Pradesh",
            "ida": "DIST1(DM DIST1_IDA)",
            "district": "DIST1",
            "ida_authority": "DM DIST1_IDA",
            "mp_name": "MP 1",
            "mp_name_norm": "MP 1",
            "constituency": "CONST 1",
            "constituency_norm": "CONST 1",
            "work_description": "Duplicate burst work",
            "recommended_date": pd.Timestamp("2025-02-01"),
            "sanction_date": pd.Timestamp("2025-03-01"),
            "sanction_amount": 800_000.0,
            "work_status": "Physical Inspection",
            "days_to_sanction": 28,
        }
    )
    for _ in range(4):
        exp_rows.append(
            {
                "sr_no": exp_sr,
                "state": "Uttar Pradesh",
                "work_id": "WS/MP99/2025-2026/9001",
                "mp_code": "MP99",
                "financial_year": "2025-2026",
                "work_seq_id": 9001,
                "activity_code": "11.9",
                "activity_name": "Construction of roads",
                "ida": "DIST1(DM DIST1_IDA)",
                "district": "DIST1",
                "ida_authority": "DM DIST1_IDA",
                "mp_name": "MP 1",
                "mp_name_norm": "MP 1",
                "constituency": "CONST 1",
                "constituency_norm": "CONST 1",
                "expenditure_date": pd.Timestamp("2025-04-15"),
                "vendor_name": "DUP VENDOR",
                "vendor_name_norm": "DUP VENDOR",
                "payment_status": "Payment Success",
                "disbursed_amount": 200_000.0,
            }
        )
        exp_sr += 1

    # Anomaly 2: Threshold bunching work (0.5% below 10L = 9,95,000)
    sanctioned_rows.append(
        {
            "sr_no": 37,
            "work_category": "Normal/Others",
            "work_id": "WS/MP99/2025-2026/9002",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9002,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "state": "Uttar Pradesh",
            "ida": "DIST2(DM DIST2_IDA)",
            "district": "DIST2",
            "ida_authority": "DM DIST2_IDA",
            "mp_name": "MP 2",
            "mp_name_norm": "MP 2",
            "constituency": "CONST 2",
            "constituency_norm": "CONST 2",
            "work_description": "Threshold bunching work",
            "recommended_date": pd.Timestamp("2025-02-05"),
            "sanction_date": pd.Timestamp("2025-03-05"),
            "sanction_amount": 995_000.0,
            "work_status": "Work Completed",
            "days_to_sanction": 28,
        }
    )
    exp_rows.append(
        {
            "sr_no": exp_sr,
            "state": "Uttar Pradesh",
            "work_id": "WS/MP99/2025-2026/9002",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9002,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "ida": "DIST2(DM DIST2_IDA)",
            "district": "DIST2",
            "ida_authority": "DM DIST2_IDA",
            "mp_name": "MP 2",
            "mp_name_norm": "MP 2",
            "constituency": "CONST 2",
            "constituency_norm": "CONST 2",
            "expenditure_date": pd.Timestamp("2025-04-20"),
            "vendor_name": "VENDOR 2",
            "vendor_name_norm": "VENDOR 2",
            "payment_status": "Payment Success",
            "disbursed_amount": 995_000.0,
        }
    )
    exp_sr += 1

    # Anomaly 3: Single-vendor monopoly IDA (HHI = 10,000)
    sanctioned_rows.append(
        {
            "sr_no": 38,
            "work_category": "Normal/Others",
            "work_id": "WS/MP99/2025-2026/9003",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9003,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "state": "Uttar Pradesh",
            "ida": "MONOPOLY(DM MONOPOLY_IDA)",
            "district": "MONOPOLY",
            "ida_authority": "DM MONOPOLY_IDA",
            "mp_name": "MP MONOPOLY",
            "mp_name_norm": "MP MONOPOLY",
            "constituency": "CONST MONOPOLY",
            "constituency_norm": "CONST MONOPOLY",
            "work_description": "Monopoly IDA work",
            "recommended_date": pd.Timestamp("2025-02-10"),
            "sanction_date": pd.Timestamp("2025-03-10"),
            "sanction_amount": 600_000.0,
            "work_status": "Physical Inspection",
            "days_to_sanction": 28,
        }
    )
    exp_rows.append(
        {
            "sr_no": exp_sr,
            "state": "Uttar Pradesh",
            "work_id": "WS/MP99/2025-2026/9003",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9003,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "ida": "MONOPOLY(DM MONOPOLY_IDA)",
            "district": "MONOPOLY",
            "ida_authority": "DM MONOPOLY_IDA",
            "mp_name": "MP MONOPOLY",
            "mp_name_norm": "MP MONOPOLY",
            "constituency": "CONST MONOPOLY",
            "constituency_norm": "CONST MONOPOLY",
            "expenditure_date": pd.Timestamp("2025-04-25"),
            "vendor_name": "SOLE VENDOR",
            "vendor_name_norm": "SOLE VENDOR",
            "payment_status": "Payment Success",
            "disbursed_amount": 600_000.0,
        }
    )
    exp_sr += 1

    # Anomaly 4: Completed work with zero expenditure + long stalled age
    sanctioned_rows.append(
        {
            "sr_no": 39,
            "work_category": "Normal/Others",
            "work_id": "WS/MP99/2025-2026/9004",
            "mp_code": "MP99",
            "financial_year": "2025-2026",
            "work_seq_id": 9004,
            "activity_code": "11.9",
            "activity_name": "Construction of roads",
            "state": "Uttar Pradesh",
            "ida": "DIST3(DM DIST3_IDA)",
            "district": "DIST3",
            "ida_authority": "DM DIST3_IDA",
            "mp_name": "MP 3",
            "mp_name_norm": "MP 3",
            "constituency": "CONST 3",
            "constituency_norm": "CONST 3",
            "work_description": "Completed with zero expenditure",
            "recommended_date": pd.Timestamp("2024-08-01"),
            "sanction_date": pd.Timestamp("2024-09-01"),
            "sanction_amount": 400_000.0,
            "work_status": "Work Completed",
            "days_to_sanction": 31,
        }
    )

    sanctioned_df = pd.DataFrame(sanctioned_rows)
    expenditure_df = pd.DataFrame(exp_rows)
    return sanctioned_df, expenditure_df


class TestFeaturesAndModels(unittest.TestCase):
    """Verify feature math, score bounds, explainability, and pipeline determinism."""

    def test_synthetic_features_scoring_and_determinism(self) -> None:
        sanctioned_df, expenditure_df = _make_synthetic_datasets()
        audit_df = build_work_audit_table(sanctioned_df, expenditure_df)
        features_df = build_work_features(
            audit_df,
            expenditure_df,
            reference_date=pd.Timestamp("2025-08-01"),
        )

        # Verify exact feature math on injected edge cases
        f_idx = features_df.set_index("work_id")
        self.assertEqual(int(f_idx.loc["WS/MP99/2025-2026/9001", "exact_dup_tx_count"]), 4)
        self.assertEqual(int(f_idx.loc["WS/MP99/2025-2026/9002", "near_threshold_10l"]), 1)
        self.assertAlmostEqual(float(f_idx.loc["WS/MP99/2025-2026/9002", "below_threshold_margin_pct"]), 0.005, places=4)
        self.assertAlmostEqual(float(f_idx.loc["WS/MP99/2025-2026/9003", "ida_vendor_hhi"]), 10000.0, places=2)
        self.assertAlmostEqual(
            float(f_idx.loc["WS/MP99/2025-2026/9003", "primary_vendor_ida_spend_share"]), 1.0, places=4
        )
        self.assertEqual(int(f_idx.loc["WS/MP99/2025-2026/9004", "zero_exp_on_completed"]), 1)

        scored_1, bundle_1, diag_1 = run_scoring(features_df, random_state=42)
        scored_2, _, _ = run_scoring(features_df, random_state=42)

        # Bounds and zero-NaN check across all risk scores
        score_cols = [
            "financial_risk",
            "duplication_risk",
            "latency_risk",
            "concentration_risk",
            "rule_risk_score",
            "iforest_score",
            "lof_score",
            "ml_anomaly_score",
            "composite_risk_score",
        ]
        for col in score_cols:
            self.assertFalse(scored_1[col].isna().any(), f"NaN found in {col}")
            self.assertTrue((scored_1[col] >= 0.0).all(), f"{col} below 0")
            self.assertTrue((scored_1[col] <= 100.0).all(), f"{col} above 100")

        # Determinism check
        pd.testing.assert_series_equal(scored_1["composite_risk_score"], scored_2["composite_risk_score"])
        pd.testing.assert_series_equal(scored_1["top_reasons"], scored_2["top_reasons"])

        # Anomalies must outscore normal baseline median
        s_idx = scored_1.set_index("work_id")
        baseline_scores = scored_1.loc[scored_1["work_id"].str.startswith("WS/MP1/"), "composite_risk_score"]
        baseline_median = float(baseline_scores.median())
        for anom_id in (
            "WS/MP99/2025-2026/9001",
            "WS/MP99/2025-2026/9002",
            "WS/MP99/2025-2026/9003",
            "WS/MP99/2025-2026/9004",
        ):
            self.assertGreater(float(s_idx.loc[anom_id, "composite_risk_score"]), baseline_median)
            reasons = json.loads(str(s_idx.loc[anom_id, "top_reasons"]))
            self.assertIsInstance(reasons, list)
            self.assertGreater(len(reasons), 0)

        # Verify Saabas path attribution additivity vs surrogate prediction
        x_scaled = np.clip(
            bundle_1.scaler.transform(
                features_df[bundle_1.feature_columns]
                .apply(pd.to_numeric, errors="coerce")
                .fillna(bundle_1.medians)
                .to_numpy(dtype="float64")
            ),
            -10.0,
            10.0,
        )
        contrib = compute_surrogate_attributions(bundle_1.surrogate, x_scaled)
        root_bias = float(np.mean([est.tree_.value[0, 0, 0] for est in bundle_1.surrogate.estimators_]))
        reconstructed = root_bias + contrib.sum(axis=1)
        preds = bundle_1.surrogate.predict(x_scaled)
        np.testing.assert_allclose(reconstructed, preds, atol=1e-6)
        self.assertGreater(diag_1["surrogate_r2"], 0.70)


if __name__ == "__main__":
    unittest.main()
