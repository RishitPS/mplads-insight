# Uttar Pradesh MPLADS — Hybrid Anomaly Detection & Risk Scoring Report

## 1. Pipeline Diagnostics
- **Works Scored:** 16,764
- **Composite Risk Score:** Mean `27.39`, p95 `46.59`, Max `66.48`
- **IF vs LOF Spearman Correlation:** `0.1667`
- **Rule vs ML Pearson Correlation:** `0.1882`
- **Surrogate Tree Explainer $R^2$:** `0.7557`

## 2. Risk Tier Distribution
- **Critical:** 1 (0.01%)
- **High:** 1,091 (6.51%)
- **Medium:** 8,130 (48.50%)
- **Low:** 7,542 (44.99%)

## 3. Top 20 Flagged Works Audit Table

| Rank | Work ID | Constituency | Sanction (₹) | Disbursed (₹) | Rule | ML | Composite | Tier | Top Reasons |
|---:|---|---|---:|---:|---:|---:|---:|---|---|
| 1 | `WS/MP18201/2024-2025/141045` | AONLA | 46,470,400 | 46,470,400 | 46.4 | 96.6 | **66.5** | Critical | [EXACT_DUPLICATE_TX] 45 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 18 transactions |
| 2 | `WS/MP18201/2025-2026/194865` | AONLA | 21,030,400 | 21,030,400 | 42.3 | 96.3 | **63.9** | High | [EXACT_DUPLICATE_TX] 19 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 16 transactions |
| 3 | `WS/MP18201/2026-2027/301697` | AONLA | 7,462,400 | 5,596,765 | 41.0 | 96.2 | **63.1** | High | [EXACT_DUPLICATE_TX] 5 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 18 transactions |
| 4 | `WS/MP18201/2026-2027/301701` | AONLA | 6,105,600 | 4,579,128 | 40.7 | 95.7 | **62.7** | High | [EXACT_DUPLICATE_TX] 4 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 18 transactions |
| 5 | `WS/MP18201/2026-2027/301699` | AONLA | 5,596,800 | 4,197,516 | 40.6 | 95.8 | **62.7** | High | [EXACT_DUPLICATE_TX] 4 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 18 transactions |
| 6 | `WS/MP18201/2026-2027/301698` | AONLA | 5,257,600 | 3,943,103 | 36.1 | 95.3 | **59.8** | High | [EXACT_DUPLICATE_TX] 3 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 18 transactions |
| 7 | `WS/MP507/2025-2026/196288` | MISRIKH(SC) | 37,797,900 | 37,797,900 | 35.5 | 95.0 | **59.3** | High | [EXACT_DUPLICATE_TX] 2 exact duplicate expenditure rows (date, vendor, amount); [ML_SANCTION_PEER_ROBUST_Z] High Sanction vs Category/District Peers contributed +11.3 pts |
| 8 | `WS/MP814/2025-2026/230590` | BULANDSHAHR(SC) | 980,000 | 977,309 | 34.6 | 92.7 | **57.8** | High | [THRESHOLD_BUNCHING] Sanction amount 2.00% below procurement threshold; [ML_THRESHOLD_PROXIMITY_SCORE] Near Procurement Threshold contributed +20.8 pts |
| 9 | `WS/MP18203/2025-2026/231653` | BADAUN | 6,060,000 | 5,833,816 | 36.3 | 90.1 | **57.8** | High | [EXACT_DUPLICATE_TX] 11 exact duplicate expenditure rows (date, vendor, amount); [SAME_DAY_VENDOR_BATCH] Same-day identical-amount vendor batch of 6 transactions |
| 10 | `WS/MP814/2025-2026/230588` | BULANDSHAHR(SC) | 2,495,000 | 0 | 33.3 | 94.2 | **57.6** | High | [THRESHOLD_BUNCHING] Sanction amount 0.20% below procurement threshold; [STALLED_WORK] Sanctioned 357 days ago with ₹0 disbursed |
| 11 | `WS/MP465/2025-2026/257160` | UNNAO | 2,495,000 | 2,493,079 | 35.3 | 90.9 | **57.5** | High | [VENDOR_CONCENTRATION] Vendor 'RAJESH KUMAR PAL' holds 91.0% IDA spend (HHI 8,298); [THRESHOLD_BUNCHING] Sanction amount 0.20% below procurement threshold |
| 12 | `WS/MP18225/2025-2026/150544` | KAUSHAMBI(SC) | 50,800 | 0 | 29.6 | 98.0 | **56.9** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 13 | `WS/MP18225/2025-2026/150438` | KAUSHAMBI(SC) | 50,800 | 0 | 29.6 | 98.0 | **56.9** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 14 | `WS/MP18225/2025-2026/150442` | KAUSHAMBI(SC) | 50,800 | 0 | 29.6 | 98.0 | **56.9** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 15 | `WS/MP18225/2025-2026/150564` | KAUSHAMBI(SC) | 50,800 | 0 | 29.6 | 98.0 | **56.9** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 16 | `WS/MP18225/2025-2026/150830` | KAUSHAMBI(SC) | 50,800 | 0 | 29.3 | 98.0 | **56.8** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 17 | `WS/MP18225/2025-2026/150834` | KAUSHAMBI(SC) | 50,800 | 0 | 29.3 | 98.0 | **56.8** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 18 | `WS/MP18225/2025-2026/151096` | KAUSHAMBI(SC) | 50,800 | 0 | 29.3 | 98.0 | **56.8** | High | [COMPLETED_ZERO_EXPENDITURE] Status 'Work partially Completed' with ₹0 recorded expenditure; [STALLED_WORK] Sanctioned 593 days ago with ₹0 disbursed |
| 19 | `WS/MP18203/2025-2026/204861` | BADAUN | 3,636,000 | 3,635,960 | 35.7 | 88.4 | **56.8** | High | [EXACT_DUPLICATE_TX] 8 exact duplicate expenditure rows (date, vendor, amount); [ML_LOG1P_SANCTION_AMOUNT] Sanction Amount Magnitude contributed +14.7 pts |
| 20 | `WS/MP18346/2025-2026/250553` | RAE BARELI | 959,316 | 959,316 | 33.0 | 92.0 | **56.6** | High | [EXACT_DUPLICATE_TX] 6 exact duplicate expenditure rows (date, vendor, amount); [THRESHOLD_BUNCHING] Sanction amount 4.07% below procurement threshold |
