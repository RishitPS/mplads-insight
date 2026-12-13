# MPLADS Insight — Financial Audit & Anomaly Detection Workbench

An end-to-end data engineering, hybrid machine learning, and interactive audit workbench for **India's Members of Parliament Local Area Development Scheme (MPLADS)**, focused on the **Uttar Pradesh (18th Lok Sabha)** dataset (**16,764 sanctioned works** and **20,226 disbursement transactions**).

---

## Architecture

```mermaid
flowchart LR
    A["Raw CSVs (data/raw/up/)"] --> B["Modular ETL (src/data/clean_up.py)"]
    B --> C["Cleaned Parquet (data/processed/up/)"]
    C --> D["Feature Engineering (src/features/build_features.py)"]
    D --> E["Hybrid Scoring & Surrogate SHAP (src/models/anomaly_pipeline.py)"]
    E --> F["Scored Parquet + Model Bundle (models/up_anomaly_bundle.joblib)"]
    F --> G["FastAPI REST API (backend/main.py)"]
    G --> H["React + TypeScript Audit Workbench (frontend/)"]
```

---

## Key Audit Findings (Uttar Pradesh, 18th Lok Sabha)

- **100% Grand Total Reconciliation (`₹0.0000` delta):**
  - **Sanctioned:** `₹8,754,063,335.45` across `16,764` works (`100%` `work_id` regex extraction).
  - **Disbursed:** `₹6,896,682,480.47` across `20,226` transactions (`13,859` matched works, `0` expenditure-only orphans).
- **Zero-Expenditure Completed Works:** `134` works marked `Work Completed` / `Work partially Completed` with `₹0` recorded expenditure.
- **Procurement Threshold Bunching:** `460` sanctioned works cluster in `[₹9.50L, ₹10.00L)` vs only `103` in `(₹10.00L, ₹10.50L]`; `120` cluster in `[₹23.75L, ₹25.00L)` vs `24` in `(₹25.00L, ₹26.25L]`.
- **Duplicate & Batch Payments:** `153` exact duplicate expenditure rows on `(work_id, expenditure_date, vendor_name_norm, disbursed_amount)` across `17` works, plus `575` same-day/same-vendor identical-amount batches (`>= 5` tx).
- **Vendor Concentration (`MP -> IDA -> Vendor`):** `29` IDAs and `40` Constituencies exceed `HHI > 2,500`, topped by `AMROHA(DISTRICT MAGISTRATE JYOTIBAPHULE NAGAR_IDA)` (`HHI = 10,000`, `100%` spend to a single vendor).
- **Hybrid Anomaly Scoring (`n = 16,764`):** `1` Critical, `1,091` High, `8,130` Medium, `7,542` Low (`Surrogate Tree Explainer R² = 0.7557`).

---

## Setup & Run Commands

### 1. Python Environment, ETL & ML Pipeline
```powershell
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# 1) Run modular ETL (raw CSVs -> cleaned Parquet + audit join table)
.\venv\Scripts\python.exe -m src.data.clean_up

# 2) Build work-level feature matrix (63 columns)
.\venv\Scripts\python.exe -m src.features.build_features

# 3) Run hybrid Rule + IsolationForest/LOF + Surrogate TreeSHAP pipeline
.\venv\Scripts\python.exe -m src.models.anomaly_pipeline
```

### 2. Run FastAPI Backend (Port `8000`)
```powershell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
API docs available at `http://127.0.0.1:8000/docs`.

### 3. Run React + TypeScript Frontend (Port `5173`)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

### 4. Run Unit & API Integration Tests
```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Project Structure
```text
mplads-insight/
├── backend/                  # FastAPI REST service (main.py, schemas.py, store.py)
├── frontend/                 # Vite + React + TypeScript + Tailwind audit dashboard
├── src/
│   ├── data/clean_up.py      # Modular ETL & Grand Total reconciliation
│   ├── features/build_features.py  # Financial, duplication, latency & graph features
│   └── models/anomaly_pipeline.py  # Rule sub-scores, IF+LOF ensemble & Saabas attributions
├── notebooks/01_up_eda.ipynb # Executed EDA & signal discovery notebook
├── data/
│   ├── raw/up/               # Raw UP Works Sanctioned & Expenditure CSVs
│   └── processed/up/         # Cleaned, featured & scored Parquet artifacts
├── models/                   # Serialized joblib anomaly bundle
├── docs/                     # EDA & modeling audit summaries + figures
└── tests/                    # Unit & FastAPI integration test suite
```
