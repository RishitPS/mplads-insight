"""In-memory data store and real-time inference engine for the MPLADS audit API."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.schemas import (
    FilterOptions,
    NetworkEdge,
    NetworkNode,
    NetworkResponse,
    NetworkTriad,
    OverviewResponse,
    PeerBenchmarks,
    ReasonItem,
    ScoreWorkRequest,
    ScoreWorkResponse,
    ThresholdBin,
    TopHhiIda,
    TransactionItem,
    VendorShareItem,
    WorkDossierResponse,
    WorksPageResponse,
    WorkSummaryItem,
)
from src.features.build_features import COMPLETED_STATUSES, PROCUREMENT_THRESHOLDS_INR
from src.models.anomaly_pipeline import (
    FEATURE_LABELS,
    _extract_triggered_rules,
    compute_rule_scores,
    compute_surrogate_attributions,
)
from src.models.bundle import AnomalyModelBundle

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "up"
DEFAULT_BUNDLE_PATH = PROJECT_ROOT / "models" / "up_anomaly_bundle.joblib"

SORTABLE_COLUMNS: set[str] = {
    "composite_risk_score",
    "rule_risk_score",
    "ml_anomaly_score",
    "sanction_amount",
    "total_disbursed",
    "days_to_sanction",
}


def _opt_str(val: Any) -> str | None:
    if val is None or pd.isna(val):
        return None
    return str(val)


def _opt_float(val: Any) -> float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    return None if math.isnan(f) or math.isinf(f) else round(f, 4)


def _opt_int(val: Any) -> int | None:
    if val is None or pd.isna(val):
        return None
    return int(val)


def _fmt_date(val: Any) -> str | None:
    if val is None or pd.isna(val):
        return None
    return pd.Timestamp(val).strftime("%Y-%m-%d")


def _parse_reasons(raw: Any) -> list[ReasonItem]:
    if raw is None or pd.isna(raw):
        return []
    try:
        items = json.loads(str(raw))
        return [ReasonItem(**item) for item in items]
    except Exception:
        return []


class AuditDataStore:
    """Loads scored Parquet tables and trained model bundle once at startup."""

    def __init__(
        self,
        processed_dir: Path | str = DEFAULT_PROCESSED_DIR,
        bundle_path: Path | str = DEFAULT_BUNDLE_PATH,
    ) -> None:
        proc = Path(processed_dir)
        self.works_df = pd.read_parquet(proc / "up_work_scored.parquet")
        self.exp_df = pd.read_parquet(proc / "up_expenditure_clean.parquet")
        self.bundle: AnomalyModelBundle = joblib.load(bundle_path)

        # Normalize key search fields for fast filtering
        self.works_df["_search_blob"] = (
            self.works_df["work_id"].fillna("").astype(str)
            + " | "
            + self.works_df["mp_name_norm"].fillna("").astype(str)
            + " | "
            + self.works_df["primary_vendor"].fillna("").astype(str)
            + " | "
            + self.works_df["work_description"].fillna("").astype(str)
        ).str.lower()

        self.works_by_id: dict[str, pd.Series] = {
            str(row["work_id"]): row for _, row in self.works_df.iterrows()
        }
        self.tx_by_work_id: dict[str, list[TransactionItem]] = {}
        for wid, grp in self.exp_df.groupby("work_id", sort=False):
            self.tx_by_work_id[str(wid)] = [
                TransactionItem(
                    sr_no=_opt_int(r["sr_no"]),
                    expenditure_date=_fmt_date(r["expenditure_date"]),
                    vendor_name=_opt_str(r["vendor_name"]),
                    vendor_name_norm=_opt_str(r["vendor_name_norm"]),
                    payment_status=_opt_str(r["payment_status"]),
                    disbursed_amount=float(r["disbursed_amount"]),
                )
                for _, r in grp.sort_values("expenditure_date").iterrows()
            ]

        self.peer_median_map: dict[tuple[str, str], float] = (
            self.works_df.groupby(["work_category", "district"], dropna=True)["sanction_amount"]
            .median()
            .to_dict()
        )

        # Reference sorted raw scores for single-row percentile calibration in POST /api/score
        x_ref = (
            self.works_df[self.bundle.feature_columns]
            .apply(pd.to_numeric, errors="coerce")
            .fillna(self.bundle.medians)
            .to_numpy(dtype="float64")
        )
        x_ref_scaled = np.clip(self.bundle.scaler.transform(x_ref), -10.0, 10.0)
        self.iforest_raw_ref = np.sort(-self.bundle.iforest.decision_function(x_ref_scaled))
        self.lof_raw_ref = np.sort(-self.bundle.lof.decision_function(x_ref_scaled))

        # Pre-compute IDA-level HHI summary for network filtering and overview
        self.ida_stats_df = self._compute_ida_hhi_table()
        self.overview_cache = self._build_overview()

    def _compute_ida_hhi_table(self) -> pd.DataFrame:
        exp = self.exp_df.copy()
        gv = exp.groupby(["ida", "vendor_name_norm"], dropna=True)["disbursed_amount"].sum().reset_index()
        totals = (
            exp.groupby("ida", dropna=True)
            .agg(
                district=("district", "first"),
                total_disbursed=("disbursed_amount", "sum"),
                tx_count=("sr_no", "count"),
                unique_works=("work_id", "nunique"),
                unique_vendors=("vendor_name_norm", "nunique"),
            )
            .reset_index()
        )
        merged = gv.merge(totals[["ida", "total_disbursed"]], on="ida", how="left")
        merged["share"] = np.where(
            merged["total_disbursed"] > 0, merged["disbursed_amount"] / merged["total_disbursed"], 0.0
        )
        merged["sq_10k"] = (merged["share"] ** 2) * 10_000.0
        merged_sorted = merged.sort_values(["ida", "share"], ascending=[True, False])
        top1 = merged_sorted.groupby("ida", as_index=False).first()[["ida", "vendor_name_norm", "share"]].rename(
            columns={"vendor_name_norm": "top_vendor", "share": "top1_share"}
        )
        hhi = merged.groupby("ida", as_index=False)["sq_10k"].sum().rename(columns={"sq_10k": "hhi"})
        return totals.merge(hhi, on="ida").merge(top1, on="ida").sort_values("hhi", ascending=False)

    def _build_overview(self) -> OverviewResponse:
        total_sanctioned = float(self.works_df["sanction_amount"].sum(skipna=True))
        total_disbursed = float(self.exp_df["disbursed_amount"].sum(skipna=True))
        utilization_pct = (total_disbursed / total_sanctioned * 100.0) if total_sanctioned > 0 else 0.0

        tier_counts_raw = self.works_df["risk_tier"].value_counts().to_dict()
        risk_tier_counts = {
            t: int(tier_counts_raw.get(t, 0)) for t in ("Critical", "High", "Medium", "Low")
        }

        top10_df = self.ida_stats_df[self.ida_stats_df["tx_count"] >= 10].head(10)
        top_hhi_idas = [
            TopHhiIda(
                ida=str(r["ida"]),
                district=_opt_str(r["district"]),
                hhi=round(float(r["hhi"]), 1),
                total_disbursed=round(float(r["total_disbursed"]), 2),
                tx_count=int(r["tx_count"]),
                unique_works=int(r["unique_works"]),
                unique_vendors=int(r["unique_vendors"]),
                top_vendor=str(r["top_vendor"]),
                top1_share=round(float(r["top1_share"]), 4),
            )
            for _, r in top10_df.iterrows()
        ]

        # Threshold-bunching histogram bins around 5L, 10L, 25L (+/- 15% in 12 bins)
        threshold_bins: list[ThresholdBin] = []
        sanc_amt = self.works_df["sanction_amount"].dropna()
        for label, thr in PROCUREMENT_THRESHOLDS_INR:
            low, high = thr * 0.85, thr * 1.15
            edges = np.linspace(low, high, 13)
            counts, _ = np.histogram(sanc_amt[(sanc_amt >= low) & (sanc_amt <= high)], bins=edges)
            for i, cnt in enumerate(counts):
                b_start, b_end = float(edges[i]), float(edges[i + 1])
                mid = (b_start + b_end) / 2.0
                threshold_bins.append(
                    ThresholdBin(
                        threshold_label=label.upper(),
                        threshold_inr=thr,
                        bin_start_inr=round(b_start, 0),
                        bin_end_inr=round(b_end, 0),
                        bin_label=f"₹{b_start / 1e5:.2f}L",
                        work_count=int(cnt),
                        is_below_threshold=mid < thr,
                    )
                )

        filter_options = FilterOptions(
            risk_tiers=["Critical", "High", "Medium", "Low"],
            constituencies=sorted(self.works_df["constituency_norm"].dropna().unique().tolist()),
            districts=sorted(self.works_df["district"].dropna().unique().tolist()),
            idas=sorted(self.works_df["ida"].dropna().unique().tolist()),
            work_statuses=sorted(self.works_df["work_status"].dropna().unique().tolist()),
        )

        return OverviewResponse(
            total_works=int(len(self.works_df)),
            matched_works=int((self.works_df["join_status"] == "matched").sum()),
            total_sanctioned_inr=round(total_sanctioned, 2),
            total_disbursed_inr=round(total_disbursed, 2),
            overall_utilization_pct=round(utilization_pct, 2),
            total_transactions=int(len(self.exp_df)),
            unique_vendors=int(self.exp_df["vendor_name_norm"].nunique()),
            completed_zero_exp_count=int((self.works_df["zero_exp_on_completed"] == 1).sum()),
            exact_dup_works_count=int((self.works_df["exact_dup_tx_count"] > 0).sum()),
            risk_tier_counts=risk_tier_counts,
            top_hhi_idas=top_hhi_idas,
            threshold_bins=threshold_bins,
            filter_options=filter_options,
        )

    def get_overview(self) -> OverviewResponse:
        return self.overview_cache

    def query_works(
        self,
        risk_tier: str | None = None,
        district: str | None = None,
        ida: str | None = None,
        constituency: str | None = None,
        work_status: str | None = None,
        min_score: float | None = None,
        max_score: float | None = None,
        search: str | None = None,
        sort_by: str = "composite_risk_score",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> WorksPageResponse:
        mask = pd.Series(True, index=self.works_df.index)
        if risk_tier:
            mask &= self.works_df["risk_tier"] == risk_tier
        if district:
            mask &= self.works_df["district"] == district.upper()
        if ida:
            mask &= self.works_df["ida"] == ida
        if constituency:
            mask &= self.works_df["constituency_norm"] == constituency.upper()
        if work_status:
            mask &= self.works_df["work_status"] == work_status
        if min_score is not None:
            mask &= self.works_df["composite_risk_score"] >= min_score
        if max_score is not None:
            mask &= self.works_df["composite_risk_score"] <= max_score
        if search and search.strip():
            q = search.strip().lower()
            mask &= self.works_df["_search_blob"].str.contains(q, regex=False)

        filtered = self.works_df.loc[mask]
        sort_col = sort_by if sort_by in SORTABLE_COLUMNS else "composite_risk_score"
        ascending = sort_dir.lower() == "asc"
        filtered = filtered.sort_values(sort_col, ascending=ascending, na_position="last")

        total = int(len(filtered))
        total_pages = max(1, math.ceil(total / page_size))
        start = (page - 1) * page_size
        page_df = filtered.iloc[start : start + page_size]

        items = [
            WorkSummaryItem(
                work_id=str(r["work_id"]),
                mp_name_norm=_opt_str(r["mp_name_norm"]),
                constituency_norm=_opt_str(r["constituency_norm"]),
                district=_opt_str(r["district"]),
                ida=_opt_str(r["ida"]),
                work_category=_opt_str(r["work_category"]),
                activity_name=_opt_str(r["activity_name"]),
                work_status=_opt_str(r["work_status"]),
                recommended_date=_fmt_date(r["recommended_date"]),
                sanction_date=_fmt_date(r["sanction_date"]),
                sanction_amount=_opt_float(r["sanction_amount"]),
                total_disbursed=float(r["total_disbursed"]),
                utilization_ratio=_opt_float(r["utilization_ratio"]),
                payment_count=int(r["payment_count"]),
                primary_vendor=_opt_str(r["primary_vendor"]),
                rule_risk_score=round(float(r["rule_risk_score"]), 2),
                ml_anomaly_score=round(float(r["ml_anomaly_score"]), 2),
                composite_risk_score=round(float(r["composite_risk_score"]), 2),
                risk_tier=str(r["risk_tier"]),
                top_reasons=_parse_reasons(r["top_reasons"]),
            )
            for _, r in page_df.iterrows()
        ]
        return WorksPageResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=items,
        )

    def get_work_dossier(self, work_id: str) -> WorkDossierResponse | None:
        row = self.works_by_id.get(work_id)
        if row is None:
            return None

        peer_key = (str(row["work_category"]), str(row["district"]))
        peer_med = self.peer_median_map.get(peer_key)

        return WorkDossierResponse(
            work_id=str(row["work_id"]),
            mp_name_norm=_opt_str(row["mp_name_norm"]),
            constituency_norm=_opt_str(row["constituency_norm"]),
            district=_opt_str(row["district"]),
            ida=_opt_str(row["ida"]),
            work_category=_opt_str(row["work_category"]),
            activity_name=_opt_str(row["activity_name"]),
            work_description=_opt_str(row["work_description"]),
            work_status=_opt_str(row["work_status"]),
            recommended_date=_fmt_date(row["recommended_date"]),
            sanction_date=_fmt_date(row["sanction_date"]),
            sanction_amount=_opt_float(row["sanction_amount"]),
            total_disbursed=float(row["total_disbursed"]),
            utilization_ratio=_opt_float(row["utilization_ratio"]),
            payment_count=int(row["payment_count"]),
            unique_vendor_count=int(row["unique_vendor_count"]),
            primary_vendor=_opt_str(row["primary_vendor"]),
            days_to_sanction=_opt_int(row["days_to_sanction"]),
            days_sanction_to_first_disbursement=_opt_int(row["days_sanction_to_first_disbursement"]),
            stalled_work_age_days=round(float(row["stalled_work_age_days"]), 1),
            exact_dup_tx_count=int(row["exact_dup_tx_count"]),
            max_same_day_vendor_batch_size=int(row["max_same_day_vendor_batch_size"]),
            threshold_proximity_score=round(float(row["threshold_proximity_score"]), 4),
            financial_risk=round(float(row["financial_risk"]), 2),
            duplication_risk=round(float(row["duplication_risk"]), 2),
            latency_risk=round(float(row["latency_risk"]), 2),
            concentration_risk=round(float(row["concentration_risk"]), 2),
            rule_risk_score=round(float(row["rule_risk_score"]), 2),
            iforest_score=round(float(row["iforest_score"]), 2),
            lof_score=round(float(row["lof_score"]), 2),
            ml_anomaly_score=round(float(row["ml_anomaly_score"]), 2),
            composite_risk_score=round(float(row["composite_risk_score"]), 2),
            risk_tier=str(row["risk_tier"]),
            top_reasons=_parse_reasons(row["top_reasons"]),
            peer_benchmarks=PeerBenchmarks(
                sanction_peer_robust_z=round(float(row["sanction_peer_robust_z"]), 3),
                sanction_activity_robust_z=round(float(row["sanction_activity_robust_z"]), 3),
                sanction_latency_peer_robust_z=round(float(row["sanction_latency_peer_robust_z"]), 3),
                disbursement_latency_peer_robust_z=round(float(row["disbursement_latency_peer_robust_z"]), 3),
                peer_median_sanction_inr=_opt_float(peer_med),
                ida_vendor_hhi=round(float(row["ida_vendor_hhi"]), 1),
                constituency_vendor_hhi=round(float(row["constituency_vendor_hhi"]), 1),
                primary_vendor_ida_spend_share=round(float(row["primary_vendor_ida_spend_share"]), 4),
                mp_vendor_repeat_work_count=int(row["mp_vendor_repeat_work_count"]),
                mp_vendor_repeat_spend_share=round(float(row["mp_vendor_repeat_spend_share"]), 4),
                vendor_ida_degree=int(row["vendor_ida_degree"]),
                vendor_mp_degree=int(row["vendor_mp_degree"]),
            ),
            transactions=self.tx_by_work_id.get(work_id, []),
        )

    def get_network(
        self,
        constituency: str | None = None,
        ida: str | None = None,
        min_spend: float = 0.0,
        min_hhi: float = 0.0,
        limit: int = 40,
    ) -> NetworkResponse:
        df = self.exp_df
        if constituency:
            df = df[df["constituency_norm"] == constituency.upper()]
        if ida:
            df = df[df["ida"] == ida]
        if min_hhi > 0 and not constituency and not ida:
            qualifying_idas = set(self.ida_stats_df.loc[self.ida_stats_df["hhi"] >= min_hhi, "ida"].tolist())
            df = df[df["ida"].isin(qualifying_idas)]

        if df.empty:
            return NetworkResponse(
                constituency=constituency,
                ida=ida,
                slice_hhi=0.0,
                slice_total_disbursed=0.0,
                slice_unique_vendors=0,
                nodes=[],
                edges=[],
                vendor_shares=[],
                top_triads=[],
            )

        slice_total = float(df["disbursed_amount"].sum())
        vendor_agg = (
            df.groupby("vendor_name_norm", as_index=False)
            .agg(
                total_disbursed=("disbursed_amount", "sum"),
                work_count=("work_id", "nunique"),
                tx_count=("sr_no", "count"),
            )
            .sort_values("total_disbursed", ascending=False)
        )
        shares = (vendor_agg["total_disbursed"] / slice_total) if slice_total > 0 else 0.0
        slice_hhi = float(((shares**2) * 10_000.0).sum()) if slice_total > 0 else 0.0

        vendor_shares = [
            VendorShareItem(
                vendor_name_norm=str(r["vendor_name_norm"]),
                total_disbursed=round(float(r["total_disbursed"]), 2),
                share_pct=round((float(r["total_disbursed"]) / slice_total * 100.0) if slice_total > 0 else 0.0, 2),
                work_count=int(r["work_count"]),
                tx_count=int(r["tx_count"]),
            )
            for _, r in vendor_agg.head(15).iterrows()
        ]

        triads_df = (
            df.groupby(["mp_name_norm", "ida", "vendor_name_norm"], as_index=False)
            .agg(
                total_disbursed=("disbursed_amount", "sum"),
                work_count=("work_id", "nunique"),
                tx_count=("sr_no", "count"),
            )
            .query("total_disbursed >= @min_spend")
            .sort_values("total_disbursed", ascending=False)
            .head(limit)
        )

        top_triads = [
            NetworkTriad(
                mp_name_norm=str(r["mp_name_norm"]),
                ida=str(r["ida"]),
                vendor_name_norm=str(r["vendor_name_norm"]),
                total_disbursed=round(float(r["total_disbursed"]), 2),
                work_count=int(r["work_count"]),
                tx_count=int(r["tx_count"]),
            )
            for _, r in triads_df.iterrows()
        ]

        mp_ida_df = (
            triads_df.groupby(["mp_name_norm", "ida"], as_index=False)
            .agg(total_spend=("total_disbursed", "sum"), work_count=("work_count", "sum"), tx_count=("tx_count", "sum"))
        )
        ida_vendor_df = (
            triads_df.groupby(["ida", "vendor_name_norm"], as_index=False)
            .agg(total_spend=("total_disbursed", "sum"), work_count=("work_count", "sum"), tx_count=("tx_count", "sum"))
        )

        nodes_dict: dict[str, NetworkNode] = {}
        for _, r in triads_df.groupby("mp_name_norm", as_index=False).agg(
            total_spend=("total_disbursed", "sum"), work_count=("work_count", "sum")
        ).iterrows():
            nid = f"MP::{r['mp_name_norm']}"
            nodes_dict[nid] = NetworkNode(
                id=nid, label=str(r["mp_name_norm"]), node_type="MP",
                total_spend=round(float(r["total_spend"]), 2), work_count=int(r["work_count"]),
            )
        for _, r in triads_df.groupby("ida", as_index=False).agg(
            total_spend=("total_disbursed", "sum"), work_count=("work_count", "sum")
        ).iterrows():
            nid = f"IDA::{r['ida']}"
            nodes_dict[nid] = NetworkNode(
                id=nid, label=str(r["ida"]), node_type="IDA",
                total_spend=round(float(r["total_spend"]), 2), work_count=int(r["work_count"]),
            )
        for _, r in triads_df.groupby("vendor_name_norm", as_index=False).agg(
            total_spend=("total_disbursed", "sum"), work_count=("work_count", "sum")
        ).iterrows():
            nid = f"VENDOR::{r['vendor_name_norm']}"
            nodes_dict[nid] = NetworkNode(
                id=nid, label=str(r["vendor_name_norm"]), node_type="VENDOR",
                total_spend=round(float(r["total_spend"]), 2), work_count=int(r["work_count"]),
            )

        edges: list[NetworkEdge] = []
        for _, r in mp_ida_df.iterrows():
            edges.append(
                NetworkEdge(
                    source=f"MP::{r['mp_name_norm']}",
                    target=f"IDA::{r['ida']}",
                    edge_type="MP_TO_IDA",
                    total_spend=round(float(r["total_spend"]), 2),
                    work_count=int(r["work_count"]),
                    tx_count=int(r["tx_count"]),
                )
            )
        for _, r in ida_vendor_df.iterrows():
            edges.append(
                NetworkEdge(
                    source=f"IDA::{r['ida']}",
                    target=f"VENDOR::{r['vendor_name_norm']}",
                    edge_type="IDA_TO_VENDOR",
                    total_spend=round(float(r["total_spend"]), 2),
                    work_count=int(r["work_count"]),
                    tx_count=int(r["tx_count"]),
                )
            )

        return NetworkResponse(
            constituency=constituency,
            ida=ida,
            slice_hhi=round(slice_hhi, 1),
            slice_total_disbursed=round(slice_total, 2),
            slice_unique_vendors=int(len(vendor_agg)),
            nodes=list(nodes_dict.values()),
            edges=edges,
            vendor_shares=vendor_shares,
            top_triads=top_triads,
        )

    def _calibrate_single(self, val: float, ref_sorted: np.ndarray) -> float:
        pos = int(np.searchsorted(ref_sorted, val, side="right"))
        return float(np.clip((pos / max(len(ref_sorted), 1)) * 100.0, 0.0, 100.0))

    def score_custom_work(self, payload: ScoreWorkRequest) -> ScoreWorkResponse:
        util = (payload.total_disbursed / payload.sanction_amount) if payload.sanction_amount > 0 else 0.0
        zero_exp_comp = int(payload.work_status in COMPLETED_STATUSES and payload.total_disbursed <= 0.0)
        is_overrun = bool(payload.total_disbursed > payload.sanction_amount + 1e-2)
        single_full = int(payload.payment_count == 1 and util >= 0.999)

        margins = [
            (thr - payload.sanction_amount) / thr
            for _, thr in PROCUREMENT_THRESHOLDS_INR
            if 0.0 < (thr - payload.sanction_amount) / thr <= 0.10
        ]
        min_margin = min(margins) if margins else None
        thresh_prox = float(np.clip(1.0 - (min_margin / 0.10), 0.0, 1.0)) if min_margin is not None else 0.0

        row_df = pd.DataFrame(
            [
                {
                    "sanction_amount": payload.sanction_amount,
                    "total_disbursed": payload.total_disbursed,
                    "is_cost_overrun": is_overrun,
                    "cost_overrun_amount": payload.total_disbursed - payload.sanction_amount,
                    "work_status": payload.work_status,
                    "primary_vendor": payload.primary_vendor,
                    "log1p_sanction_amount": float(np.log1p(payload.sanction_amount)),
                    "utilization_ratio_filled": float(util),
                    "zero_exp_on_completed": zero_exp_comp,
                    "below_threshold_margin_pct": min_margin if min_margin is not None else np.nan,
                    "threshold_proximity_score": thresh_prox,
                    "sanction_peer_robust_z": payload.sanction_peer_robust_z,
                    "sanction_activity_robust_z": payload.sanction_activity_robust_z,
                    "exact_dup_tx_count": payload.exact_dup_tx_count,
                    "max_same_day_vendor_batch_size": payload.max_same_day_vendor_batch_size,
                    "single_tranche_full_payout": single_full,
                    "disbursement_cv": payload.disbursement_cv,
                    "recommendation_to_sanction_days": payload.recommendation_to_sanction_days,
                    "sanction_to_first_disbursement_days": payload.sanction_to_first_disbursement_days,
                    "sanction_latency_peer_robust_z": payload.sanction_latency_peer_robust_z,
                    "disbursement_latency_peer_robust_z": payload.disbursement_latency_peer_robust_z,
                    "stalled_work_age_days": payload.stalled_work_age_days,
                    "ida_vendor_hhi": payload.ida_vendor_hhi,
                    "constituency_vendor_hhi": payload.constituency_vendor_hhi,
                    "primary_vendor_ida_spend_share": payload.primary_vendor_ida_spend_share,
                    "mp_vendor_repeat_spend_share": payload.mp_vendor_repeat_spend_share,
                    "vendor_ida_degree": payload.vendor_ida_degree,
                    "vendor_mp_degree": payload.vendor_mp_degree,
                }
            ]
        )
        scored = compute_rule_scores(row_df)
        x = (
            scored[self.bundle.feature_columns]
            .apply(pd.to_numeric, errors="coerce")
            .fillna(self.bundle.medians)
            .to_numpy(dtype="float64")
        )
        x_scaled = np.clip(self.bundle.scaler.transform(x), -10.0, 10.0)

        if_raw = float(-self.bundle.iforest.decision_function(x_scaled)[0])
        lof_raw = float(-self.bundle.lof.decision_function(x_scaled)[0])
        if_score = self._calibrate_single(if_raw, self.iforest_raw_ref)
        lof_score = self._calibrate_single(lof_raw, self.lof_raw_ref)
        ml_score = float(np.clip(0.55 * if_score + 0.45 * lof_score, 0.0, 100.0))

        rule_score = float(scored["rule_risk_score"].iloc[0])
        composite = float(np.clip(0.60 * rule_score + 0.40 * ml_score, 0.0, 100.0))
        tier = "Critical" if composite >= 65.0 else "High" if composite >= 45.0 else "Medium" if composite >= 25.0 else "Low"

        attributions = compute_surrogate_attributions(self.bundle.surrogate, x_scaled)[0]
        rule_reasons = [ReasonItem(**r) for r in _extract_triggered_rules(scored.iloc[0])]
        ml_reasons: list[ReasonItem] = []
        for f_idx in np.argsort(attributions)[::-1]:
            impact = float(attributions[f_idx])
            if impact <= 1.0:
                break
            col_name = self.bundle.feature_columns[f_idx]
            ml_reasons.append(
                ReasonItem(
                    source="ml",
                    code=f"ML_{col_name.upper()}",
                    signal=f"{FEATURE_LABELS[col_name]} contributed +{impact:.1f} pts",
                    impact=round(impact, 2),
                )
            )
            if len(ml_reasons) >= 3:
                break

        return ScoreWorkResponse(
            financial_risk=round(float(scored["financial_risk"].iloc[0]), 2),
            duplication_risk=round(float(scored["duplication_risk"].iloc[0]), 2),
            latency_risk=round(float(scored["latency_risk"].iloc[0]), 2),
            concentration_risk=round(float(scored["concentration_risk"].iloc[0]), 2),
            rule_risk_score=round(rule_score, 2),
            iforest_score=round(if_score, 2),
            lof_score=round(lof_score, 2),
            ml_anomaly_score=round(ml_score, 2),
            composite_risk_score=round(composite, 2),
            risk_tier=tier,
            top_reasons=(rule_reasons[:3] + ml_reasons)[:5],
        )
