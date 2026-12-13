"""Hybrid rule-based + unsupervised ML anomaly detection and explainability pipeline."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, rankdata, spearmanr
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler

from src.models.bundle import AnomalyModelBundle

RANDOM_STATE = 42

ML_FEATURE_COLUMNS: list[str] = [
    "log1p_sanction_amount",
    "utilization_ratio_filled",
    "zero_exp_on_completed",
    "threshold_proximity_score",
    "sanction_peer_robust_z",
    "sanction_activity_robust_z",
    "exact_dup_tx_count",
    "max_same_day_vendor_batch_size",
    "single_tranche_full_payout",
    "disbursement_cv",
    "recommendation_to_sanction_days",
    "sanction_to_first_disbursement_days",
    "sanction_latency_peer_robust_z",
    "disbursement_latency_peer_robust_z",
    "stalled_work_age_days",
    "ida_vendor_hhi",
    "primary_vendor_ida_spend_share",
    "mp_vendor_repeat_spend_share",
    "vendor_ida_degree",
    "vendor_mp_degree",
]

FEATURE_LABELS: dict[str, str] = {
    "log1p_sanction_amount": "Sanction Amount Magnitude",
    "utilization_ratio_filled": "Fund Utilization Ratio",
    "zero_exp_on_completed": "Completed Work with Zero Expenditure",
    "threshold_proximity_score": "Near Procurement Threshold",
    "sanction_peer_robust_z": "High Sanction vs Category/District Peers",
    "sanction_activity_robust_z": "High Sanction vs Activity/District Peers",
    "exact_dup_tx_count": "Exact Duplicate Expenditure Transactions",
    "max_same_day_vendor_batch_size": "Same-Day Vendor Batch Size",
    "single_tranche_full_payout": "Single-Tranche 100% Payout",
    "disbursement_cv": "Installment Amount Variance (CV)",
    "recommendation_to_sanction_days": "Recommendation-to-Sanction Latency",
    "sanction_to_first_disbursement_days": "Sanction-to-Disbursement Latency",
    "sanction_latency_peer_robust_z": "Sanction Delay vs IDA Peers",
    "disbursement_latency_peer_robust_z": "Disbursement Delay vs IDA Peers",
    "stalled_work_age_days": "Stalled Work Age (Zero Expenditure)",
    "ida_vendor_hhi": "IDA Vendor Concentration (HHI)",
    "primary_vendor_ida_spend_share": "Vendor Share of IDA Spend",
    "mp_vendor_repeat_spend_share": "MP-Vendor Repeat Spend Share",
    "vendor_ida_degree": "Vendor IDA Degree Centrality",
    "vendor_mp_degree": "Vendor MP Degree Centrality",
}


# AnomalyModelBundle imported from src.models.bundle for pickle portability across entrypoints.


def compute_rule_scores(features_df: pd.DataFrame) -> pd.DataFrame:
    """Compute modular deterministic risk sub-scores (0-100) and weighted rule_risk_score."""
    df = features_df.copy()

    is_overrun = df["is_cost_overrun"].fillna(False).astype("float64")
    zero_exp_comp = pd.to_numeric(df["zero_exp_on_completed"], errors="coerce").fillna(0.0)
    thresh_prox = pd.to_numeric(df["threshold_proximity_score"], errors="coerce").fillna(0.0)
    peer_z = pd.to_numeric(df["sanction_peer_robust_z"], errors="coerce").fillna(0.0)
    act_z = pd.to_numeric(df["sanction_activity_robust_z"], errors="coerce").fillna(0.0)

    financial_risk = (
        is_overrun * 50.0
        + zero_exp_comp * 45.0
        + thresh_prox * 30.0
        + np.clip(peer_z, 0.0, 10.0) * 2.5
        + np.clip(act_z, 0.0, 10.0) * 2.0
    ).clip(0.0, 100.0)

    dup_cnt = pd.to_numeric(df["exact_dup_tx_count"], errors="coerce").fillna(0.0)
    batch_sz = pd.to_numeric(df["max_same_day_vendor_batch_size"], errors="coerce").fillna(0.0)
    single_full = pd.to_numeric(df["single_tranche_full_payout"], errors="coerce").fillna(0.0)
    sanction_amt = pd.to_numeric(df["sanction_amount"], errors="coerce").fillna(0.0)

    duplication_risk = (
        np.minimum(60.0, dup_cnt * 15.0)
        + np.minimum(30.0, np.maximum(0.0, batch_sz - 4.0) * 2.0)
        + np.where((single_full == 1) & (sanction_amt >= 500_000.0), 10.0, 0.0)
    ).clip(0.0, 100.0)

    rec_days = pd.to_numeric(df["recommendation_to_sanction_days"], errors="coerce").fillna(0.0)
    disb_days = pd.to_numeric(df["sanction_to_first_disbursement_days"], errors="coerce").fillna(0.0)
    sanc_lat_z = pd.to_numeric(df["sanction_latency_peer_robust_z"], errors="coerce").fillna(0.0)
    disb_lat_z = pd.to_numeric(df["disbursement_latency_peer_robust_z"], errors="coerce").fillna(0.0)
    stalled_age = pd.to_numeric(df["stalled_work_age_days"], errors="coerce").fillna(0.0)

    neg_lat_flag = ((rec_days < 0.0) | (disb_days < 0.0)).astype("float64")
    latency_risk = (
        neg_lat_flag * 50.0
        + np.clip(sanc_lat_z, 0.0, 10.0) * 4.0
        + np.clip(disb_lat_z, 0.0, 10.0) * 4.0
        + np.clip((stalled_age - 180.0) / 10.0, 0.0, 40.0)
    ).clip(0.0, 100.0)

    has_vendor = df["primary_vendor"].notna()
    ida_hhi = pd.to_numeric(df["ida_vendor_hhi"], errors="coerce").fillna(0.0)
    const_hhi = pd.to_numeric(df["constituency_vendor_hhi"], errors="coerce").fillna(0.0)
    ida_share = pd.to_numeric(df["primary_vendor_ida_spend_share"], errors="coerce").fillna(0.0)
    mp_share = pd.to_numeric(df["mp_vendor_repeat_spend_share"], errors="coerce").fillna(0.0)

    raw_conc = (
        (ida_hhi / 10_000.0) * 35.0
        + (const_hhi / 10_000.0) * 25.0
        + ida_share * 25.0
        + np.minimum(15.0, mp_share * 20.0)
    )
    concentration_risk = np.where(has_vendor, np.clip(raw_conc, 0.0, 100.0), 0.0)

    rule_risk_score = np.clip(
        0.30 * financial_risk + 0.30 * duplication_risk + 0.20 * latency_risk + 0.20 * concentration_risk,
        0.0,
        100.0,
    )

    df["financial_risk"] = financial_risk.astype("float64")
    df["duplication_risk"] = duplication_risk.astype("float64")
    df["latency_risk"] = latency_risk.astype("float64")
    df["concentration_risk"] = pd.Series(concentration_risk, index=df.index, dtype="float64")
    df["rule_risk_score"] = rule_risk_score.astype("float64")
    return df


def _prepare_ml_matrix(
    features_df: pd.DataFrame,
    feature_columns: list[str],
    medians: dict[str, float] | None = None,
    scaler: RobustScaler | None = None,
) -> tuple[np.ndarray, dict[str, float], RobustScaler]:
    """Impute missing feature values with medians and apply RobustScaler with clipping."""
    x_df = features_df[feature_columns].apply(pd.to_numeric, errors="coerce").astype("float64")
    if medians is None:
        medians = {col: float(x_df[col].median()) if x_df[col].notna().any() else 0.0 for col in feature_columns}
    x_imputed = x_df.fillna(medians)

    if scaler is None:
        scaler = RobustScaler()
        x_scaled = scaler.fit_transform(x_imputed.to_numpy(dtype="float64"))
    else:
        x_scaled = scaler.transform(x_imputed.to_numpy(dtype="float64"))

    x_scaled = np.clip(x_scaled, -10.0, 10.0)
    return x_scaled, medians, scaler


def _percentile_calibrate(raw_outlier_scores: np.ndarray) -> np.ndarray:
    """Calibrate higher-is-more-anomalous raw scores into [0, 100] percentiles."""
    n = len(raw_outlier_scores)
    if n == 0:
        return np.array([], dtype="float64")
    if n == 1:
        return np.array([50.0], dtype="float64")
    ranks = rankdata(raw_outlier_scores, method="average")
    pct = ((ranks - 1.0) / (n - 1.0)) * 100.0
    return np.clip(pct, 0.0, 100.0).astype("float64")


def compute_surrogate_attributions(
    surrogate: RandomForestRegressor,
    x_scaled: np.ndarray,
) -> np.ndarray:
    """Compute exact Saabas tree-path feature attributions averaged over surrogate forest trees."""
    n_samples, n_features = x_scaled.shape
    total_contrib = np.zeros((n_samples, n_features), dtype="float64")

    for estimator in surrogate.estimators_:
        tree = estimator.tree_
        n_nodes = tree.node_count
        node_feature_delta = np.zeros((n_nodes, n_features), dtype="float64")

        for parent in range(n_nodes):
            feat = int(tree.feature[parent])
            if feat < 0:
                continue
            parent_val = float(tree.value[parent, 0, 0])
            left = int(tree.children_left[parent])
            right = int(tree.children_right[parent])
            if left >= 0:
                node_feature_delta[left, feat] += float(tree.value[left, 0, 0]) - parent_val
            if right >= 0:
                node_feature_delta[right, feat] += float(tree.value[right, 0, 0]) - parent_val

        dp = estimator.decision_path(x_scaled)
        total_contrib += dp @ node_feature_delta

    return total_contrib / float(len(surrogate.estimators_))


def _extract_triggered_rules(row: pd.Series) -> list[dict[str, Any]]:
    """Return triggered deterministic rule reasons ordered by severity impact."""
    reasons: list[dict[str, Any]] = []
    if bool(row.get("is_cost_overrun", False)):
        overrun = float(row.get("cost_overrun_amount", 0.0) or 0.0)
        reasons.append(
            {
                "source": "rule",
                "code": "COST_OVERRUN",
                "signal": f"Disbursed exceeds sanctioned by ₹{overrun:,.0f}",
                "impact": 50.0,
            }
        )
    if int(row.get("zero_exp_on_completed", 0) or 0) == 1:
        reasons.append(
            {
                "source": "rule",
                "code": "COMPLETED_ZERO_EXPENDITURE",
                "signal": f"Status '{row.get('work_status')}' with ₹0 recorded expenditure",
                "impact": 45.0,
            }
        )
    dup_cnt = int(row.get("exact_dup_tx_count", 0) or 0)
    if dup_cnt > 0:
        reasons.append(
            {
                "source": "rule",
                "code": "EXACT_DUPLICATE_TX",
                "signal": f"{dup_cnt} exact duplicate expenditure rows (date, vendor, amount)",
                "impact": min(60.0, dup_cnt * 15.0),
            }
        )
    batch_sz = int(row.get("max_same_day_vendor_batch_size", 0) or 0)
    if batch_sz >= 5:
        reasons.append(
            {
                "source": "rule",
                "code": "SAME_DAY_VENDOR_BATCH",
                "signal": f"Same-day identical-amount vendor batch of {batch_sz} transactions",
                "impact": min(30.0, (batch_sz - 4) * 2.0),
            }
        )
    thresh_prox = float(row.get("threshold_proximity_score", 0.0) or 0.0)
    if thresh_prox > 0.0:
        margin_pct = float(row.get("below_threshold_margin_pct", 0.0) or 0.0) * 100.0
        reasons.append(
            {
                "source": "rule",
                "code": "THRESHOLD_BUNCHING",
                "signal": f"Sanction amount {margin_pct:.2f}% below procurement threshold",
                "impact": round(thresh_prox * 30.0, 2),
            }
        )
    ida_hhi = float(row.get("ida_vendor_hhi", 0.0) or 0.0)
    ida_share = float(row.get("primary_vendor_ida_spend_share", 0.0) or 0.0)
    if pd.notna(row.get("primary_vendor")) and (ida_hhi >= 2500.0 or ida_share >= 0.40):
        reasons.append(
            {
                "source": "rule",
                "code": "VENDOR_CONCENTRATION",
                "signal": f"Vendor '{row.get('primary_vendor')}' holds {ida_share:.1%} IDA spend (HHI {ida_hhi:,.0f})",
                "impact": round((ida_hhi / 10_000.0) * 35.0 + ida_share * 25.0, 2),
            }
        )
    stalled = float(row.get("stalled_work_age_days", 0.0) or 0.0)
    if stalled > 180.0:
        reasons.append(
            {
                "source": "rule",
                "code": "STALLED_WORK",
                "signal": f"Sanctioned {int(stalled)} days ago with ₹0 disbursed",
                "impact": round(min(40.0, (stalled - 180.0) / 10.0), 2),
            }
        )
    return sorted(reasons, key=lambda r: r["impact"], reverse=True)


def run_scoring(
    features_df: pd.DataFrame,
    random_state: int = RANDOM_STATE,
) -> tuple[pd.DataFrame, AnomalyModelBundle, dict[str, Any]]:
    """Score all works using deterministic rules, Isolation Forest + LOF, and surrogate explanations."""
    scored_df = compute_rule_scores(features_df)
    x_scaled, medians, scaler = _prepare_ml_matrix(scored_df, ML_FEATURE_COLUMNS)

    n_samples = len(scored_df)
    iforest = IsolationForest(
        n_estimators=200,
        contamination="auto",
        max_samples=min(512, n_samples),
        random_state=random_state,
        n_jobs=1,
    )
    iforest.fit(x_scaled)
    iforest_raw = -iforest.decision_function(x_scaled)
    iforest_score = _percentile_calibrate(iforest_raw)

    lof = LocalOutlierFactor(
        n_neighbors=min(35, max(2, n_samples - 1)),
        novelty=True,
        n_jobs=1,
    )
    lof.fit(x_scaled)
    lof_raw = -lof.decision_function(x_scaled)
    lof_score = _percentile_calibrate(lof_raw)

    ml_anomaly_score = np.clip(0.55 * iforest_score + 0.45 * lof_score, 0.0, 100.0).astype("float64")

    surrogate = RandomForestRegressor(
        n_estimators=40,
        max_depth=8,
        random_state=random_state,
        n_jobs=1,
    )
    surrogate.fit(x_scaled, ml_anomaly_score)
    surrogate_r2 = float(surrogate.score(x_scaled, ml_anomaly_score))
    attributions = compute_surrogate_attributions(surrogate, x_scaled)

    scored_df["iforest_score"] = iforest_score
    scored_df["lof_score"] = lof_score
    scored_df["ml_anomaly_score"] = ml_anomaly_score
    scored_df["composite_risk_score"] = np.clip(
        0.60 * scored_df["rule_risk_score"] + 0.40 * scored_df["ml_anomaly_score"],
        0.0,
        100.0,
    ).astype("float64")

    scored_df["risk_tier"] = pd.cut(
        scored_df["composite_risk_score"],
        bins=[-0.001, 25.0, 45.0, 65.0, 100.001],
        labels=["Low", "Medium", "High", "Critical"],
        right=False,
    ).astype("string")

    top_reasons_list: list[str] = []
    for idx in range(n_samples):
        row = scored_df.iloc[idx]
        rule_reasons = _extract_triggered_rules(row)
        row_contrib = attributions[idx]
        top_pos_idx = np.argsort(row_contrib)[::-1]
        ml_reasons: list[dict[str, Any]] = []
        for f_idx in top_pos_idx:
            impact = float(row_contrib[f_idx])
            if impact <= 1.0:
                break
            col_name = ML_FEATURE_COLUMNS[f_idx]
            ml_reasons.append(
                {
                    "source": "ml",
                    "code": f"ML_{col_name.upper()}",
                    "signal": f"{FEATURE_LABELS[col_name]} contributed +{impact:.1f} pts",
                    "impact": round(impact, 2),
                }
            )
            if len(ml_reasons) >= 3:
                break
        combined = (rule_reasons[:3] + ml_reasons)[:5]
        top_reasons_list.append(json.dumps(combined, ensure_ascii=False))

    scored_df["top_reasons"] = pd.Series(top_reasons_list, index=scored_df.index, dtype="string")

    if_lof_spearman = float(spearmanr(iforest_score, lof_score).statistic) if n_samples > 2 else 1.0
    rule_ml_pearson = float(pearsonr(scored_df["rule_risk_score"], ml_anomaly_score).statistic) if n_samples > 2 else 1.0

    bundle = AnomalyModelBundle(
        feature_columns=ML_FEATURE_COLUMNS,
        medians=medians,
        scaler=scaler,
        iforest=iforest,
        lof=lof,
        surrogate=surrogate,
        surrogate_r2=surrogate_r2,
        random_state=random_state,
    )
    diagnostics: dict[str, Any] = {
        "n_works": int(n_samples),
        "surrogate_r2": round(surrogate_r2, 4),
        "if_lof_spearman": round(if_lof_spearman, 4),
        "rule_ml_pearson": round(rule_ml_pearson, 4),
        "tier_counts": {str(k): int(v) for k, v in scored_df["risk_tier"].value_counts().items()},
        "composite_mean": round(float(scored_df["composite_risk_score"].mean()), 2),
        "composite_p95": round(float(scored_df["composite_risk_score"].quantile(0.95)), 2),
        "composite_max": round(float(scored_df["composite_risk_score"].max()), 2),
    }
    return scored_df, bundle, diagnostics


def write_modeling_summary(
    scored_df: pd.DataFrame,
    diagnostics: dict[str, Any],
    summary_path: Path,
) -> None:
    """Write model diagnostics, tier breakdown, and Top 20 flagged works audit report."""
    top20 = scored_df.sort_values("composite_risk_score", ascending=False).head(20)
    lines = [
        "# Uttar Pradesh MPLADS — Hybrid Anomaly Detection & Risk Scoring Report",
        "",
        "## 1. Pipeline Diagnostics",
        f"- **Works Scored:** {diagnostics['n_works']:,}",
        f"- **Composite Risk Score:** Mean `{diagnostics['composite_mean']:.2f}`, p95 `{diagnostics['composite_p95']:.2f}`, Max `{diagnostics['composite_max']:.2f}`",
        f"- **IF vs LOF Spearman Correlation:** `{diagnostics['if_lof_spearman']:.4f}`",
        f"- **Rule vs ML Pearson Correlation:** `{diagnostics['rule_ml_pearson']:.4f}`",
        f"- **Surrogate Tree Explainer $R^2$:** `{diagnostics['surrogate_r2']:.4f}`",
        "",
        "## 2. Risk Tier Distribution",
    ]
    for tier in ("Critical", "High", "Medium", "Low"):
        cnt = diagnostics["tier_counts"].get(tier, 0)
        pct = (cnt / max(diagnostics["n_works"], 1)) * 100.0
        lines.append(f"- **{tier}:** {cnt:,} ({pct:.2f}%)")

    lines.extend(
        [
            "",
            "## 3. Top 20 Flagged Works Audit Table",
            "",
            "| Rank | Work ID | Constituency | Sanction (₹) | Disbursed (₹) | Rule | ML | Composite | Tier | Top Reasons |",
            "|---:|---|---|---:|---:|---:|---:|---:|---|---|",
        ]
    )

    for rank, (_, row) in enumerate(top20.iterrows(), start=1):
        reasons = json.loads(row["top_reasons"]) if pd.notna(row["top_reasons"]) else []
        reason_str = "; ".join(f"[{r['code']}] {r['signal']}" for r in reasons[:2]).replace("|", "/")
        sanc_amt = float(row["sanction_amount"]) if pd.notna(row["sanction_amount"]) else 0.0
        disb_amt = float(row["total_disbursed"]) if pd.notna(row["total_disbursed"]) else 0.0
        lines.append(
            f"| {rank} | `{row['work_id']}` | {row.get('constituency_norm', '')} | "
            f"{sanc_amt:,.0f} | {disb_amt:,.0f} | {row['rule_risk_score']:.1f} | "
            f"{row['ml_anomaly_score']:.1f} | **{row['composite_risk_score']:.1f}** | "
            f"{row['risk_tier']} | {reason_str} |"
        )

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_anomaly_pipeline(
    processed_dir: Path | str = Path("data/processed/up"),
    models_dir: Path | str = Path("models"),
    summary_path: Path | str = Path("docs/up_modeling_summary.md"),
) -> dict[str, Any]:
    """Run hybrid anomaly scoring on engineered UP work features and persist outputs."""
    proc_path = Path(processed_dir)
    model_path = Path(models_dir)
    model_path.mkdir(parents=True, exist_ok=True)

    features_df = pd.read_parquet(proc_path / "up_work_features.parquet")
    scored_df, bundle, diagnostics = run_scoring(features_df, random_state=RANDOM_STATE)

    scored_out = proc_path / "up_work_scored.parquet"
    bundle_out = model_path / "up_anomaly_bundle.joblib"
    report_out = Path(summary_path)

    scored_df.to_parquet(scored_out, index=False)
    joblib.dump(bundle, bundle_out)
    write_modeling_summary(scored_df, diagnostics, report_out)

    print(json.dumps(diagnostics, indent=2))
    print(f"Saved scored works to {scored_out}, bundle to {bundle_out}, report to {report_out}")
    return diagnostics


def main() -> None:
    """CLI entrypoint for UP MPLADS hybrid anomaly detection."""
    parser = argparse.ArgumentParser(description="Score UP MPLADS works for financial and behavioral anomalies.")
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed/up"))
    parser.add_argument("--models-dir", type=Path, default=Path("models"))
    parser.add_argument("--summary-path", type=Path, default=Path("docs/up_modeling_summary.md"))
    args = parser.parse_args()
    run_anomaly_pipeline(
        processed_dir=args.processed_dir,
        models_dir=args.models_dir,
        summary_path=args.summary_path,
    )


if __name__ == "__main__":
    main()
