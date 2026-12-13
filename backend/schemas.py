"""Pydantic v2 request and response schemas for the MPLADS Insight audit API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ReasonItem(BaseModel):
    """Structured rule or ML feature attribution explaining a work's risk score."""

    source: Literal["rule", "ml"]
    code: str
    signal: str
    impact: float


class ThresholdBin(BaseModel):
    """Histogram bin around a procurement threshold (5L, 10L, 25L)."""

    threshold_label: str
    threshold_inr: float
    bin_start_inr: float
    bin_end_inr: float
    bin_label: str
    work_count: int
    is_below_threshold: bool


class TopHhiIda(BaseModel):
    """High-concentration Implementing District Authority (IDA) summary."""

    ida: str
    district: str | None = None
    hhi: float
    total_disbursed: float
    tx_count: int
    unique_works: int
    unique_vendors: int
    top_vendor: str
    top1_share: float


class FilterOptions(BaseModel):
    """Available distinct filter dropdown options."""

    risk_tiers: list[str]
    constituencies: list[str]
    districts: list[str]
    idas: list[str]
    work_statuses: list[str]


class OverviewResponse(BaseModel):
    """Executive audit KPIs, risk tier counts, HHI leaderboard, and threshold bins."""

    total_works: int
    matched_works: int
    total_sanctioned_inr: float
    total_disbursed_inr: float
    overall_utilization_pct: float
    total_transactions: int
    unique_vendors: int
    completed_zero_exp_count: int
    exact_dup_works_count: int
    risk_tier_counts: dict[str, int]
    top_hhi_idas: list[TopHhiIda]
    threshold_bins: list[ThresholdBin]
    filter_options: FilterOptions


class WorkSummaryItem(BaseModel):
    """Summary row for the paginated Anomaly Triage work explorer."""

    work_id: str
    mp_name_norm: str | None = None
    constituency_norm: str | None = None
    district: str | None = None
    ida: str | None = None
    work_category: str | None = None
    activity_name: str | None = None
    work_status: str | None = None
    recommended_date: str | None = None
    sanction_date: str | None = None
    sanction_amount: float | None = None
    total_disbursed: float
    utilization_ratio: float | None = None
    payment_count: int
    primary_vendor: str | None = None
    rule_risk_score: float
    ml_anomaly_score: float
    composite_risk_score: float
    risk_tier: str
    top_reasons: list[ReasonItem]


class WorksPageResponse(BaseModel):
    """Paginated response for GET /api/works."""

    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[WorkSummaryItem]


class TransactionItem(BaseModel):
    """Line-item disbursement transaction from up_expenditure_clean."""

    sr_no: int | None = None
    expenditure_date: str | None = None
    vendor_name: str | None = None
    vendor_name_norm: str | None = None
    payment_status: str | None = None
    disbursed_amount: float


class PeerBenchmarks(BaseModel):
    """District/category/IDA peer comparison benchmarks for a single work."""

    sanction_peer_robust_z: float
    sanction_activity_robust_z: float
    sanction_latency_peer_robust_z: float
    disbursement_latency_peer_robust_z: float
    peer_median_sanction_inr: float | None = None
    ida_vendor_hhi: float
    constituency_vendor_hhi: float
    primary_vendor_ida_spend_share: float
    mp_vendor_repeat_work_count: int
    mp_vendor_repeat_spend_share: float
    vendor_ida_degree: int
    vendor_mp_degree: int


class WorkDossierResponse(BaseModel):
    """Full audit dossier for GET /api/works/{work_id}."""

    work_id: str
    mp_name_norm: str | None = None
    constituency_norm: str | None = None
    district: str | None = None
    ida: str | None = None
    work_category: str | None = None
    activity_name: str | None = None
    work_description: str | None = None
    work_status: str | None = None
    recommended_date: str | None = None
    sanction_date: str | None = None
    sanction_amount: float | None = None
    total_disbursed: float
    utilization_ratio: float | None = None
    payment_count: int
    unique_vendor_count: int
    primary_vendor: str | None = None
    days_to_sanction: int | None = None
    days_sanction_to_first_disbursement: int | None = None
    stalled_work_age_days: float
    exact_dup_tx_count: int
    max_same_day_vendor_batch_size: int
    threshold_proximity_score: float
    financial_risk: float
    duplication_risk: float
    latency_risk: float
    concentration_risk: float
    rule_risk_score: float
    iforest_score: float
    lof_score: float
    ml_anomaly_score: float
    composite_risk_score: float
    risk_tier: str
    top_reasons: list[ReasonItem]
    peer_benchmarks: PeerBenchmarks
    transactions: list[TransactionItem]


class NetworkNode(BaseModel):
    """Node in the MP -> IDA -> Vendor bipartite/tripartite entity graph."""

    id: str
    label: str
    node_type: Literal["MP", "IDA", "VENDOR"]
    total_spend: float
    work_count: int


class NetworkEdge(BaseModel):
    """Weighted edge connecting MP -> IDA or IDA -> Vendor."""

    source: str
    target: str
    edge_type: Literal["MP_TO_IDA", "IDA_TO_VENDOR"]
    total_spend: float
    work_count: int
    tx_count: int


class NetworkTriad(BaseModel):
    """MP -> IDA -> Vendor triad aggregated by spend and work count."""

    mp_name_norm: str
    ida: str
    vendor_name_norm: str
    total_disbursed: float
    work_count: int
    tx_count: int


class VendorShareItem(BaseModel):
    """Vendor spend share inside the selected constituency/IDA slice."""

    vendor_name_norm: str
    total_disbursed: float
    share_pct: float
    work_count: int
    tx_count: int


class NetworkResponse(BaseModel):
    """Entity concentration graph, HHI summary, vendor shares, and triads."""

    constituency: str | None = None
    ida: str | None = None
    slice_hhi: float
    slice_total_disbursed: float
    slice_unique_vendors: int
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    vendor_shares: list[VendorShareItem]
    top_triads: list[NetworkTriad]


class ScoreWorkRequest(BaseModel):
    """Hypothetical or custom work payload for real-time POST /api/score inference."""

    sanction_amount: float = Field(default=985_000.0, gt=0)
    total_disbursed: float = Field(default=985_000.0, ge=0)
    payment_count: int = Field(default=1, ge=0)
    work_status: str = Field(default="Physical Inspection")
    primary_vendor: str | None = Field(default="CUSTOM VENDOR")
    exact_dup_tx_count: int = Field(default=0, ge=0)
    max_same_day_vendor_batch_size: int = Field(default=1, ge=0)
    disbursement_cv: float = Field(default=0.0, ge=0)
    recommendation_to_sanction_days: float = Field(default=60.0)
    sanction_to_first_disbursement_days: float = Field(default=85.0)
    stalled_work_age_days: float = Field(default=0.0, ge=0)
    sanction_peer_robust_z: float = Field(default=0.0)
    sanction_activity_robust_z: float = Field(default=0.0)
    sanction_latency_peer_robust_z: float = Field(default=0.0)
    disbursement_latency_peer_robust_z: float = Field(default=0.0)
    ida_vendor_hhi: float = Field(default=1500.0, ge=0, le=10000)
    constituency_vendor_hhi: float = Field(default=1500.0, ge=0, le=10000)
    primary_vendor_ida_spend_share: float = Field(default=0.10, ge=0, le=1)
    mp_vendor_repeat_spend_share: float = Field(default=0.10, ge=0, le=1)
    vendor_ida_degree: int = Field(default=1, ge=0)
    vendor_mp_degree: int = Field(default=1, ge=0)


class ScoreWorkResponse(BaseModel):
    """Real-time scoring output from POST /api/score."""

    financial_risk: float
    duplication_risk: float
    latency_risk: float
    concentration_risk: float
    rule_risk_score: float
    iforest_score: float
    lof_score: float
    ml_anomaly_score: float
    composite_risk_score: float
    risk_tier: str
    top_reasons: list[ReasonItem]
