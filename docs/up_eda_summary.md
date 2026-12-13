# Uttar Pradesh MPLADS (18th Lok Sabha) — EDA & Financial Audit Summary

## 1. ETL & Grand Total Reconciliation
- **Sanctioned Works (`up_sanctioned.csv`):** 16,764 clean rows (stripped 1 trailing `Grand Total` row where total amount `₹8,754,063,335.45` was shifted into `Work Status`).
  - Computed sum: `₹8,754,063,335.45` (Reconciliation delta: `₹0.0000`).
  - `work_id` regex extraction rate: `100.00%` (16,764 unique works).
  - Nulls: `work_description` has 27 missing values; all ID, date, amount, and entity fields are 100% populated.
- **Expenditure Transactions (`up_expenditure.csv`):** 20,226 clean rows (stripped 1 trailing `Grand Total` row `₹6,896,682,480.47`).
  - Computed sum: `₹6,896,682,480.47` (Reconciliation delta: `₹0.0000`).
  - `work_id` extraction rate: `100.00%` (13,859 unique works).
- **Schema & Data Quality Quirks:**
  - Raw CSVs embed non-breaking spaces (`\xa0`) in blank cells and Indian comma grouping (`8,75,40,63,335.45`).
  - `up_sanctioned.csv` shifts the trailing `Grand Total` rupee string into `Work Status`.
  - Out-of-state IDAs exist under UP MPs (e.g., UP MPs funding works implemented by IDAs in other states such as Nagaland/MP — 77 distinct IDA districts across 80 constituencies).

## 2. Referential Integrity & Join Audit (`work_id`)
- **Matched works (`sanctioned ∩ expenditure`):** 13,859 works.
- **Sanctioned-only (`zero expenditure`):** 2,905 works.
  - **Completed / Partially Completed works with ZERO expenditure:** **134** works (high-priority data lag or reporting anomaly signal).
- **Expenditure-only orphans:** 0 works.

## 3. Amount Distributions, Cost Overruns, Threshold Clustering & Duplicates
- **Sanction Amount (`n=16,764`):** Median `₹232,198.00`, Mean `₹522,194.19`, p95 `₹1,697,850.00`, Max `₹49,740,000.00`, Skewness `17.39`.
- **Disbursed Amount (`n=20,226`):** Median `₹169,677.50`, Mean `₹340,981.04`, p95 `₹1,129,439.00`, Max `₹20,786,350.00`, Skewness `9.03`.
- **Cost Overruns (`total_disbursed > sanction_amount`):** 0 works. Median utilization ratio on matched works is `1.0000`, with 9,815 works (70.8%) at 99.9%–100.1% utilization.
- **Threshold Clustering (Sanction Amount):**
  - Near ₹5L (`[4.75L, 5.00L)` vs `exact 5.00L` vs `(5.00L, 5.25L]`): `137.0` / `186.0` / `156.0`
  - Near ₹10L (`[9.50L, 10.00L)` vs `exact 10.00L` vs `(10.00L, 10.50L]`): `460.0` / `106.0` / `103.0`
  - Near ₹25L (`[23.75L, 25.00L)` vs `exact 25.00L` vs `(25.00L, 26.25L]`): `120.0` / `9.0` / `24.0`
- **Duplicate & Batch Payments:**
  - Exact duplicate rows on `(work_id, expenditure_date, vendor_name_norm, disbursed_amount)`: **153** rows across **17** works.
  - Same-day, same-vendor, identical-amount batches (`>= 5` transactions): **575** batches.

## 4. Temporal Latency & Bottlenecks
- **Recommendation → Sanction (`days_to_sanction`):** Median `79.0` days, p90 `191.0` days, Max `673` days, Negative anomalies (`< 0` days): **0**.
- **Sanction → First Disbursement (`days_sanction_to_first_disbursement`):** Median `98.0` days, p90 `257.0` days, Max `722` days, Negative anomalies (`< 0` days): **0**.
- **Slowest IDA (Sanction, `n >= 30`):** `HAMIRPUR(DISTRICT MAGISTRATE HAMIRPUR_2)` (median `239.0` days).
- **Slowest IDA (Disbursement, `n >= 30`):** `RAE BARELI(DISTRICT MAGISTRATE RAE BARELI_IDA)` (median `251.0` days).

## 5. Entity & Network Concentration (`MP -> IDA -> Work -> Vendor`)
- **Cardinality in Expenditure:** 80 MPs → 78 IDAs → 13,859 Works → 1,165 Vendors.
- **High Vendor Concentration (`HHI > 2,500`, `tx >= 10`):** 29 IDAs and 40 Constituencies.
  - Top IDA by HHI: `AMROHA(DISTRICT MAGISTRATE JYOTIBAPHULE NAGAR_IDA)` (`HHI=10,000.0`, Top-1 vendor `SIDDHU ENTERPRISES` = `100.0%` of `₹72,226,672.00`).
  - Top Constituency by HHI: `MAHARAJGANJ_UP` (`HHI=8,768.2`, Top-1 vendor `MS RAMESH CHANDRA PATEL` = `93.6%`).
- **Highest-Value `(MP -> IDA -> Vendor)` Triad:** `RAM PRASAD CHAUDHARY` → `BASTI(DISTRICT MAGISTRATE BASTI_IDA)` → `JAI CONSTRUCTION` (`₹128,483,328.00` across 82 works).

## 6. Generated Artifacts & Figures
- Parquet Datasets: `data/processed/up/up_sanctioned_clean.parquet`, `up_expenditure_clean.parquet`, `up_work_audit.parquet`
- Figures:
  - `docs/figures/up_eda/01_amount_distributions.png`
  - `docs/figures/up_eda/02_threshold_clustering.png`
  - `docs/figures/up_eda/03_temporal_latency_bottlenecks.png`
  - `docs/figures/up_eda/04_vendor_concentration_hhi.png`

## 7. Prioritized Signals for Feature Engineering
1. **Work Splitting / Threshold Bunching:** Flag repeated identical-amount sanctions on the same day/MP/activity (e.g., clustered ₹2.65L / ₹5L / ₹10L / ₹25L works) and near-threshold rounding.
2. **Duplicate & Split Disbursements:** Exact `(work_id, date, vendor, amount)` duplicates and high-frequency same-day/same-vendor identical disbursements across distinct `work_id`s.
3. **Vendor Monopoly & Network Coupling:** Per-IDA and per-constituency vendor HHI, Top-1 share, and repeated `(MP, IDA, Vendor)` triad dominance.
4. **Execution & Reporting Anomalies:** Negative temporal latencies (`< 0` days), extreme p95+ sanction/disbursement delays, and `Work Completed` / `Work partially Completed` rows with zero recorded expenditure.
