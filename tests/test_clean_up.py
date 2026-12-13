"""Unit and integration tests for src.data.clean_up."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.clean_up import (
    SANCTIONED_REQUIRED_COLUMNS,
    extract_work_id,
    parse_indian_currency,
    parse_mplads_date,
    run_etl,
    split_sanctioned_work,
    strip_grand_total_row,
    validate_schema,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_UP_DIR = PROJECT_ROOT / "data" / "raw" / "up"


class TestCleanUpHelpers(unittest.TestCase):
    """Unit tests for ETL parsing, normalization, and validation helpers."""

    def test_parse_indian_currency(self) -> None:
        raw = pd.Series(["8,75,40,63,335.45", "₹ 1,50,000", "300000", "\xa0", "NA", "-"])
        parsed = parse_indian_currency(raw)
        self.assertAlmostEqual(parsed.iloc[0], 8754063335.45, places=2)
        self.assertAlmostEqual(parsed.iloc[1], 150000.0, places=2)
        self.assertAlmostEqual(parsed.iloc[2], 300000.0, places=2)
        self.assertTrue(np.isnan(parsed.iloc[3]))
        self.assertTrue(np.isnan(parsed.iloc[4]))
        self.assertTrue(np.isnan(parsed.iloc[5]))

    def test_parse_mplads_date(self) -> None:
        raw = pd.Series(["19-Feb-2025", "03-Mar-2025", "NA", "\xa0", "invalid-date"])
        parsed = parse_mplads_date(raw)
        self.assertEqual(parsed.iloc[0], pd.Timestamp("2025-02-19"))
        self.assertEqual(parsed.iloc[1], pd.Timestamp("2025-03-03"))
        self.assertTrue(pd.isna(parsed.iloc[2]))
        self.assertTrue(pd.isna(parsed.iloc[3]))
        self.assertTrue(pd.isna(parsed.iloc[4]))

    def test_extract_and_split_sanctioned_work(self) -> None:
        raw = pd.Series(
            [
                "WS/MP18200/2024-2025/176400-9.6 Providing drains and gutters for public drainage",
                "WS/MP814/2026-2027/323248-1.5 Construction of community centers",
            ]
        )
        ids = extract_work_id(raw)
        self.assertEqual(ids.iloc[0], "WS/MP18200/2024-2025/176400")
        self.assertEqual(ids.iloc[1], "WS/MP814/2026-2027/323248")

        split = split_sanctioned_work(raw)
        self.assertEqual(split["activity_code"].iloc[0], "9.6")
        self.assertEqual(split["activity_name"].iloc[0], "Providing drains and gutters for public drainage")
        self.assertEqual(split["activity_code"].iloc[1], "1.5")

    def test_strip_grand_total_row_normal_and_shifted(self) -> None:
        df_shifted = pd.DataFrame(
            {
                "Sr. No.": ["1", "2", "Grand Total"],
                "Sanction Amount ( ₹ )": ["1000", "2500.50", "\xa0"],
                "Work Status": ["Sanction", "Physical Inspection", "35,00.50"],
            }
        )
        cleaned, reported = strip_grand_total_row(
            df_shifted,
            amount_col="Sanction Amount ( ₹ )",
            fallback_cols=("Work Status",),
        )
        self.assertEqual(len(cleaned), 2)
        self.assertAlmostEqual(reported or 0.0, 3500.50, places=2)

        df_normal = pd.DataFrame(
            {
                "Sr. No.": ["1", "Grand Total"],
                "Fund Disbursed Amount ( ₹ )": ["500", "5,00.00"],
            }
        )
        cleaned_exp, reported_exp = strip_grand_total_row(
            df_normal,
            amount_col="Fund Disbursed Amount ( ₹ )",
        )
        self.assertEqual(len(cleaned_exp), 1)
        self.assertAlmostEqual(reported_exp or 0.0, 500.0, places=2)

    def test_validate_schema_raises_on_missing_columns(self) -> None:
        bad_df = pd.DataFrame({"Sr. No.": ["1"], "Work": ["abc"]})
        with self.assertRaises(ValueError):
            validate_schema(bad_df, SANCTIONED_REQUIRED_COLUMNS, "up_sanctioned")


class TestUpEtlIntegration(unittest.TestCase):
    """Integration test against actual UP raw CSV datasets."""

    @unittest.skipUnless(
        (RAW_UP_DIR / "up_sanctioned.csv").exists() and (RAW_UP_DIR / "up_expenditure.csv").exists(),
        "Raw UP CSV files not found.",
    )
    def test_run_etl_reconciliation_and_parquet_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            summary = run_etl(raw_dir=RAW_UP_DIR, processed_dir=tmp_dir)
            self.assertEqual(summary["sanctioned"]["clean_rows"], 16764)
            self.assertEqual(summary["expenditure"]["clean_rows"], 20226)
            self.assertEqual(summary["sanctioned"]["work_id_match_rate"], 1.0)
            self.assertEqual(summary["expenditure"]["work_id_match_rate"], 1.0)
            self.assertLess(abs(summary["sanctioned"]["reconciliation_delta"]), 1.0)
            self.assertLess(abs(summary["expenditure"]["reconciliation_delta"]), 1.0)

            out_dir = Path(tmp_dir)
            sanctioned_pq = pd.read_parquet(out_dir / "up_sanctioned_clean.parquet")
            expenditure_pq = pd.read_parquet(out_dir / "up_expenditure_clean.parquet")
            audit_pq = pd.read_parquet(out_dir / "up_work_audit.parquet")

            self.assertEqual(len(sanctioned_pq), 16764)
            self.assertEqual(len(expenditure_pq), 20226)
            self.assertEqual(len(audit_pq), 16764)


if __name__ == "__main__":
    unittest.main()
