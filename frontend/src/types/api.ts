export interface ReasonItem {
  source: 'rule' | 'ml';
  code: string;
  signal: string;
  impact: number;
}

export interface ThresholdBin {
  threshold_label: string;
  threshold_inr: number;
  bin_start_inr: number;
  bin_end_inr: number;
  bin_label: string;
  work_count: number;
  is_below_threshold: boolean;
}

export interface TopHhiIda {
  ida: string;
  district: string | null;
  hhi: number;
  total_disbursed: number;
  tx_count: number;
  unique_works: number;
  unique_vendors: number;
  top_vendor: string;
  top1_share: number;
}

export interface FilterOptions {
  risk_tiers: string[];
  constituencies: string[];
  districts: string[];
  idas: string[];
  work_statuses: string[];
}

export interface OverviewResponse {
  total_works: number;
  matched_works: number;
  total_sanctioned_inr: number;
  total_disbursed_inr: number;
  overall_utilization_pct: number;
  total_transactions: number;
  unique_vendors: number;
  completed_zero_exp_count: number;
  exact_dup_works_count: number;
  risk_tier_counts: Record<string, number>;
  top_hhi_idas: TopHhiIda[];
  threshold_bins: ThresholdBin[];
  filter_options: FilterOptions;
}

export interface WorkSummaryItem {
  work_id: string;
  mp_name_norm: string | null;
  constituency_norm: string | null;
  district: string | null;
  ida: string | null;
  work_category: string | null;
  activity_name: string | null;
  work_status: string | null;
  recommended_date: string | null;
  sanction_date: string | null;
  sanction_amount: number | null;
  total_disbursed: number;
  utilization_ratio: number | null;
  payment_count: number;
  primary_vendor: string | null;
  rule_risk_score: number;
  ml_anomaly_score: number;
  composite_risk_score: number;
  risk_tier: 'Critical' | 'High' | 'Medium' | 'Low' | string;
  top_reasons: ReasonItem[];
}

export interface WorksPageResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: WorkSummaryItem[];
}

export interface TransactionItem {
  sr_no: number | null;
  expenditure_date: string | null;
  vendor_name: string | null;
  vendor_name_norm: string | null;
  payment_status: string | null;
  disbursed_amount: number;
}

export interface PeerBenchmarks {
  sanction_peer_robust_z: number;
  sanction_activity_robust_z: number;
  sanction_latency_peer_robust_z: number;
  disbursement_latency_peer_robust_z: number;
  peer_median_sanction_inr: number | null;
  ida_vendor_hhi: number;
  constituency_vendor_hhi: number;
  primary_vendor_ida_spend_share: number;
  mp_vendor_repeat_work_count: number;
  mp_vendor_repeat_spend_share: number;
  vendor_ida_degree: number;
  vendor_mp_degree: number;
}

export interface WorkDossierResponse {
  work_id: string;
  mp_name_norm: string | null;
  constituency_norm: string | null;
  district: string | null;
  ida: string | null;
  work_category: string | null;
  activity_name: string | null;
  work_description: string | null;
  work_status: string | null;
  recommended_date: string | null;
  sanction_date: string | null;
  sanction_amount: number | null;
  total_disbursed: number;
  utilization_ratio: number | null;
  payment_count: number;
  unique_vendor_count: number;
  primary_vendor: string | null;
  days_to_sanction: number | null;
  days_sanction_to_first_disbursement: number | null;
  stalled_work_age_days: number;
  exact_dup_tx_count: number;
  max_same_day_vendor_batch_size: number;
  threshold_proximity_score: number;
  financial_risk: number;
  duplication_risk: number;
  latency_risk: number;
  concentration_risk: number;
  rule_risk_score: number;
  iforest_score: number;
  lof_score: number;
  ml_anomaly_score: number;
  composite_risk_score: number;
  risk_tier: string;
  top_reasons: ReasonItem[];
  peer_benchmarks: PeerBenchmarks;
  transactions: TransactionItem[];
}

export interface NetworkNode {
  id: string;
  label: string;
  node_type: 'MP' | 'IDA' | 'VENDOR';
  total_spend: number;
  work_count: number;
}

export interface NetworkEdge {
  source: string;
  target: string;
  edge_type: 'MP_TO_IDA' | 'IDA_TO_VENDOR';
  total_spend: number;
  work_count: number;
  tx_count: number;
}

export interface NetworkTriad {
  mp_name_norm: string;
  ida: string;
  vendor_name_norm: string;
  total_disbursed: number;
  work_count: number;
  tx_count: number;
}

export interface VendorShareItem {
  vendor_name_norm: string;
  total_disbursed: number;
  share_pct: number;
  work_count: number;
  tx_count: number;
}

export interface NetworkResponse {
  constituency: string | null;
  ida: string | null;
  slice_hhi: number;
  slice_total_disbursed: number;
  slice_unique_vendors: number;
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  vendor_shares: VendorShareItem[];
  top_triads: NetworkTriad[];
}

export interface ScoreWorkRequest {
  sanction_amount: number;
  total_disbursed: number;
  payment_count: number;
  work_status: string;
  primary_vendor: string | null;
  exact_dup_tx_count: number;
  max_same_day_vendor_batch_size: number;
  disbursement_cv: number;
  recommendation_to_sanction_days: number;
  sanction_to_first_disbursement_days: number;
  stalled_work_age_days: number;
  sanction_peer_robust_z: number;
  sanction_activity_robust_z: number;
  sanction_latency_peer_robust_z: number;
  disbursement_latency_peer_robust_z: number;
  ida_vendor_hhi: number;
  constituency_vendor_hhi: number;
  primary_vendor_ida_spend_share: number;
  mp_vendor_repeat_spend_share: number;
  vendor_ida_degree: number;
  vendor_mp_degree: number;
}

export interface ScoreWorkResponse {
  financial_risk: number;
  duplication_risk: number;
  latency_risk: number;
  concentration_risk: number;
  rule_risk_score: number;
  iforest_score: number;
  lof_score: number;
  ml_anomaly_score: number;
  composite_risk_score: number;
  risk_tier: string;
  top_reasons: ReasonItem[];
}
