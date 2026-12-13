"""Work-level feature engineering across financial, duplication, latency, and entity-graph signals."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PROCUREMENT_THRESHOLDS_INR: tuple[tuple[str, float], ...] = (
    ("5l", 500_000.0),
    ("10l", 1_000_000.0),
    ("25l", 2_500_000.0),
)
COMPLETED_STATUSES: set[str] = {"Work Completed", "Work partially Completed"}


def robust_group_zscore(
    series: pd.Series,
    group_keys: list[pd.Series],
    min_group_size: int = 5,
    clip_bound: float = 50.0,
) -> pd.Series:
    """Compute robust (MAD/IQR) z-scores within groups, falling back to global scale when sparse."""
    values = pd.to_numeric(series, errors="coerce").astype("float64")
    global_valid = values.dropna()
    if global_valid.empty:
        return pd.Series(0.0, index=series.index, dtype="float64")

    global_med = float(global_valid.median())
    global_mad = float((global_valid - global_med).abs().median())
    global_scale = 1.4826 * global_mad
    if global_scale <= 1e-9:
        global_iqr = float(global_valid.quantile(0.75) - global_valid.quantile(0.25))
        global_scale = (global_iqr / 1.349) if global_iqr > 1e-9 else 1.0

    key_df = pd.DataFrame({f"_k{i}": k.astype("string").fillna("__MISSING__") for i, k in enumerate(group_keys)})
    key_df["_val"] = values
    group_cols = [c for c in key_df.columns if c != "_val"]

    def _group_stats(g: pd.Series) -> pd.Series:
        valid = g.dropna()
        n = len(valid)
        if n < min_group_size:
            return pd.Series({"med": global_med, "scale": global_scale})
        med = float(valid.median())
        mad = float((valid - med).abs().median())
        scale = 1.4826 * mad
        if scale <= 1e-9:
            iqr = float(valid.quantile(0.75) - valid.quantile(0.25))
            scale = (iqr / 1.349) if iqr > 1e-9 else global_scale
        return pd.Series({"med": med, "scale": scale})

    stats = key_df.groupby(group_cols, dropna=False)["_val"].apply(_group_stats).unstack()
    merged = key_df.join(stats, on=group_cols)
    z = (merged["_val"] - merged["med"]) / merged["scale"].replace(0.0, global_scale)
    z = z.fillna(0.0).clip(lower=-clip_bound, upper=clip_bound)
    return z.astype("float64")


def add_financial_threshold_features(work_df: pd.DataFrame) -> pd.DataFrame:
    """Compute financial magnitude, utilization, zero-exp-completed, and threshold-bunching features."""
    df = work_df.copy()
    sanction_amt = pd.to_numeric(df["sanction_amount"], errors="coerce").astype("float64")
    total_disb = pd.to_numeric(df["total_disbursed"], errors="coerce").fillna(0.0).astype("float64")
    util = pd.to_numeric(df["utilization_ratio"], errors="coerce").astype("float64")

    df["log1p_sanction_amount"] = np.log1p(sanction_amt.clip(lower=0.0).fillna(0.0)).astype("float64")
    df["utilization_ratio_filled"] = util.fillna(0.0).astype("float64")
    df["zero_exp_on_completed"] = (
        df["work_status"].isin(COMPLETED_STATUSES) & (total_disb <= 0.0)
    ).astype("int8")

    margins: list[pd.Series] = []
    for label, thr in PROCUREMENT_THRESHOLDS_INR:
        near_col = f"near_threshold_{label}"
        df[near_col] = ((sanction_amt >= 0.95 * thr) & (sanction_amt < thr)).fillna(False).astype("int8")
        margin = (thr - sanction_amt) / thr
        valid_margin = margin.where((margin > 0.0) & (margin <= 0.10), np.nan)
        margins.append(valid_margin)

    margin_df = pd.concat(margins, axis=1)
    min_margin = margin_df.min(axis=1, skipna=True)
    df["below_threshold_margin_pct"] = min_margin.astype("float64")
    df["threshold_proximity_score"] = (1.0 - (min_margin / 0.10)).fillna(0.0).clip(0.0, 1.0).astype("float64")

    df["sanction_peer_robust_z"] = robust_group_zscore(
        sanction_amt,
        [df["work_category"], df["district"]],
        min_group_size=5,
    )
    df["sanction_activity_robust_z"] = robust_group_zscore(
        sanction_amt,
        [df["activity_name"], df["district"]],
        min_group_size=5,
    )
    return df


def add_transaction_duplication_features(
    work_df: pd.DataFrame,
    expenditure_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute exact duplicate counts, same-day vendor batch sizes, single-tranche flag, and CV."""
    df = work_df.copy()
    if expenditure_df.empty:
        df["exact_dup_tx_count"] = np.int64(0)
        df["max_same_day_vendor_batch_size"] = np.int64(0)
        df["single_tranche_full_payout"] = np.int8(0)
        df["disbursement_cv"] = np.float64(0.0)
        return df

    exp = expenditure_df.copy()
    exp["disbursed_amount"] = pd.to_numeric(exp["disbursed_amount"], errors="coerce").astype("float64")

    exact_cols = ["work_id", "expenditure_date", "vendor_name_norm", "disbursed_amount"]
    exp["_is_exact_dup"] = exp.duplicated(subset=exact_cols, keep=False).astype("int64")

    batch_cols = ["expenditure_date", "vendor_name_norm", "disbursed_amount"]
    exp["_batch_size"] = exp.groupby(batch_cols, dropna=False)["work_id"].transform("count").astype("int64")

    tx_agg = (
        exp.groupby("work_id", as_index=False)
        .agg(
            exact_dup_tx_count=("_is_exact_dup", "sum"),
            max_same_day_vendor_batch_size=("_batch_size", "max"),
            _tx_mean=("disbursed_amount", "mean"),
            _tx_std=("disbursed_amount", "std"),
            _tx_n=("disbursed_amount", "count"),
        )
    )
    tx_agg["disbursement_cv"] = np.where(
        (tx_agg["_tx_n"] > 1) & (tx_agg["_tx_mean"] > 0),
        tx_agg["_tx_std"].fillna(0.0) / tx_agg["_tx_mean"],
        0.0,
    ).astype("float64")
    tx_agg = tx_agg.drop(columns=["_tx_mean", "_tx_std", "_tx_n"])

    df = df.merge(tx_agg, on="work_id", how="left")
    df["exact_dup_tx_count"] = df["exact_dup_tx_count"].fillna(0).astype("int64")
    df["max_same_day_vendor_batch_size"] = df["max_same_day_vendor_batch_size"].fillna(0).astype("int64")
    df["disbursement_cv"] = df["disbursement_cv"].fillna(0.0).astype("float64")

    pay_cnt = pd.to_numeric(df["payment_count"], errors="coerce").fillna(0)
    util = pd.to_numeric(df["utilization_ratio"], errors="coerce").fillna(0.0)
    df["single_tranche_full_payout"] = ((pay_cnt == 1) & (util >= 0.999)).astype("int8")
    return df


def add_temporal_latency_features(
    work_df: pd.DataFrame,
    reference_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Compute peer-normalized sanction/disbursement latencies and stalled-work age."""
    df = work_df.copy()
    rec_to_sanc = pd.to_numeric(df["days_to_sanction"], errors="coerce").astype("float64")
    sanc_to_disb = pd.to_numeric(df["days_sanction_to_first_disbursement"], errors="coerce").astype("float64")

    df["recommendation_to_sanction_days"] = rec_to_sanc
    df["sanction_to_first_disbursement_days"] = sanc_to_disb

    df["sanction_latency_peer_robust_z"] = robust_group_zscore(
        rec_to_sanc,
        [df["ida"]],
        min_group_size=10,
    )
    df["disbursement_latency_peer_robust_z"] = robust_group_zscore(
        sanc_to_disb,
        [df["ida"]],
        min_group_size=10,
    )

    if reference_date is None:
        max_sanction = pd.to_datetime(df["sanction_date"], errors="coerce").max()
        max_exp = pd.to_datetime(df["last_expenditure_date"], errors="coerce").max()
        candidates = [d for d in (max_sanction, max_exp) if pd.notna(d)]
        reference_date = max(candidates) if candidates else pd.Timestamp.utcnow().tz_localize(None)

    sanction_dt = pd.to_datetime(df["sanction_date"], errors="coerce")
    total_disb = pd.to_numeric(df["total_disbursed"], errors="coerce").fillna(0.0)
    age_days = (reference_date - sanction_dt).dt.days.astype("float64").clip(lower=0.0)
    df["stalled_work_age_days"] = np.where(total_disb <= 0.0, age_days.fillna(0.0), 0.0).astype("float64")
    return df


def _compute_group_hhi_and_share(
    expenditure_df: pd.DataFrame,
    group_col: str,
    hhi_col: str,
    share_col: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute vendor HHI (0-10,000) and per-(group, vendor) spend share from expenditure rows."""
    gv = (
        expenditure_df.groupby([group_col, "vendor_name_norm"], dropna=True)["disbursed_amount"]
        .sum()
        .reset_index()
    )
    gtot = (
        expenditure_df.groupby(group_col, dropna=True)["disbursed_amount"]
        .sum()
        .rename("_group_total")
        .reset_index()
    )
    merged = gv.merge(gtot, on=group_col, how="left")
    merged[share_col] = np.where(
        merged["_group_total"] > 0,
        merged["disbursed_amount"] / merged["_group_total"],
        0.0,
    ).astype("float64")
    merged["_sq_10k"] = (merged[share_col] ** 2) * 10_000.0

    hhi_df = merged.groupby(group_col, as_index=False)["_sq_10k"].sum().rename(columns={"_sq_10k": hhi_col})
    share_df = merged[[group_col, "vendor_name_norm", share_col]].rename(columns={"vendor_name_norm": "primary_vendor"})
    return hhi_df, share_df


def add_entity_graph_features(
    work_df: pd.DataFrame,
    expenditure_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute vendor HHI, spend shares, (MP, Vendor) repeat metrics, and vendor degree centrality."""
    df = work_df.copy()
    zero_cols = [
        "ida_vendor_hhi",
        "constituency_vendor_hhi",
        "primary_vendor_ida_spend_share",
        "primary_vendor_constituency_spend_share",
        "mp_vendor_repeat_work_count",
        "mp_vendor_repeat_spend_share",
        "vendor_ida_degree",
        "vendor_mp_degree",
    ]
    if expenditure_df.empty:
        for col in zero_cols:
            df[col] = 0 if col in {"mp_vendor_repeat_work_count", "vendor_ida_degree", "vendor_mp_degree"} else 0.0
        return df

    exp = expenditure_df.copy()
    exp["disbursed_amount"] = pd.to_numeric(exp["disbursed_amount"], errors="coerce").fillna(0.0).astype("float64")

    ida_hhi, ida_share = _compute_group_hhi_and_share(
        exp, "ida", "ida_vendor_hhi", "primary_vendor_ida_spend_share"
    )
    const_hhi, const_share = _compute_group_hhi_and_share(
        exp, "constituency_norm", "constituency_vendor_hhi", "primary_vendor_constituency_spend_share"
    )

    mp_tot = (
        exp.groupby("mp_name_norm", dropna=True)["disbursed_amount"]
        .sum()
        .rename("_mp_total")
        .reset_index()
    )
    mp_vendor = (
        exp.groupby(["mp_name_norm", "vendor_name_norm"], dropna=True)
        .agg(
            mp_vendor_repeat_work_count=("work_id", "nunique"),
            _mp_vendor_spend=("disbursed_amount", "sum"),
        )
        .reset_index()
        .merge(mp_tot, on="mp_name_norm", how="left")
    )
    mp_vendor["mp_vendor_repeat_spend_share"] = np.where(
        mp_vendor["_mp_total"] > 0,
        mp_vendor["_mp_vendor_spend"] / mp_vendor["_mp_total"],
        0.0,
    ).astype("float64")
    mp_vendor = mp_vendor[
        ["mp_name_norm", "vendor_name_norm", "mp_vendor_repeat_work_count", "mp_vendor_repeat_spend_share"]
    ].rename(columns={"vendor_name_norm": "primary_vendor"})

    vendor_degree = (
        exp.groupby("vendor_name_norm", dropna=True)
        .agg(
            vendor_ida_degree=("ida", "nunique"),
            vendor_mp_degree=("mp_name_norm", "nunique"),
        )
        .reset_index()
        .rename(columns={"vendor_name_norm": "primary_vendor"})
    )

    df = (
        df.merge(ida_hhi, on="ida", how="left")
        .merge(const_hhi, on="constituency_norm", how="left")
        .merge(ida_share, on=["ida", "primary_vendor"], how="left")
        .merge(const_share, on=["constituency_norm", "primary_vendor"], how="left")
        .merge(mp_vendor, on=["mp_name_norm", "primary_vendor"], how="left")
        .merge(vendor_degree, on="primary_vendor", how="left")
    )

    for col in (
        "ida_vendor_hhi",
        "constituency_vendor_hhi",
        "primary_vendor_ida_spend_share",
        "primary_vendor_constituency_spend_share",
        "mp_vendor_repeat_spend_share",
    ):
        df[col] = df[col].fillna(0.0).astype("float64")
    for col in ("mp_vendor_repeat_work_count", "vendor_ida_degree", "vendor_mp_degree"):
        df[col] = df[col].fillna(0).astype("int64")
    return df


def build_work_features(
    work_audit_df: pd.DataFrame,
    expenditure_df: pd.DataFrame,
    reference_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Build the complete work-level feature matrix combining all four signal families."""
    features = add_financial_threshold_features(work_audit_df)
    features = add_transaction_duplication_features(features, expenditure_df)
    features = add_temporal_latency_features(features, reference_date=reference_date)
    features = add_entity_graph_features(features, expenditure_df)
    return features


def run_feature_pipeline(processed_dir: Path | str = Path("data/processed/up")) -> pd.DataFrame:
    """Load cleaned UP Parquet artifacts, engineer features, and save up_work_features.parquet."""
    proc_path = Path(processed_dir)
    work_audit_df = pd.read_parquet(proc_path / "up_work_audit.parquet")
    expenditure_df = pd.read_parquet(proc_path / "up_expenditure_clean.parquet")

    features_df = build_work_features(work_audit_df, expenditure_df)
    out_path = proc_path / "up_work_features.parquet"
    features_df.to_parquet(out_path, index=False)
    print(f"Saved {len(features_df):,} work feature rows ({features_df.shape[1]} cols) to {out_path}")
    return features_df


def main() -> None:
    """CLI entrypoint for building UP work-level anomaly features."""
    parser = argparse.ArgumentParser(description="Build work-level features for UP MPLADS anomaly detection.")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=Path("data/processed/up"),
        help="Directory containing cleaned Parquet files and where features will be written.",
    )
    args = parser.parse_args()
    run_feature_pipeline(processed_dir=args.processed_dir)


if __name__ == "__main__":
    main()
