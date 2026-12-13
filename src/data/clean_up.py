"""Modular ETL and data normalization pipeline for Uttar Pradesh MPLADS datasets."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

WORK_ID_REGEX = re.compile(r"^(WS/[A-Za-z0-9]+/\d{4}-\d{4}/\d+)")
WORK_WITH_ACTIVITY_REGEX = re.compile(r"^(WS/[A-Za-z0-9]+/\d{4}-\d{4}/\d+)-(.*)$")
WORK_ID_PARTS_REGEX = re.compile(r"^WS/([A-Za-z0-9]+)/(\d{4}-\d{4})/(\d+)$")
ACTIVITY_CODE_REGEX = re.compile(r"^(\d+(?:\.\d+)?)\s+(.*)$")
IDA_DISTRICT_REGEX = re.compile(r"^([^(]+)\((.*)\)$")

SANCTIONED_REQUIRED_COLUMNS: set[str] = {
    "Sr. No.",
    "Work category",
    "Work",
    "State",
    "IDA",
    "Hon'ble Members of Parliament",
    "Constituency",
    "Work description",
    "Recommended date",
    "Sanction Date",
    "Sanction Amount ( ₹ )",
    "Work Status",
}

EXPENDITURE_REQUIRED_COLUMNS: set[str] = {
    "Sr. No.",
    "State",
    "Work",
    "Work ID",
    "IDA",
    "Hon'ble Members of Parliament",
    "Constituency",
    "Expenditure Date",
    "Vendor Name",
    "Payment Status",
    "Fund Disbursed Amount ( ₹ )",
}


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Replace non-breaking spaces and strip surrounding whitespace."""
    cleaned = series.astype("string").str.replace("\xa0", " ", regex=False).str.strip()
    return cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})


def parse_indian_currency(series: pd.Series) -> pd.Series:
    """Parse Indian-formatted currency strings (e.g., '8,75,40,63,335.45') into float64."""
    cleaned = (
        series.astype("string")
        .str.replace("\xa0", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    cleaned = cleaned.replace({"": np.nan, "NA": np.nan, "N/A": np.nan, "-": np.nan, "nan": np.nan})
    return pd.to_numeric(cleaned, errors="coerce").astype("float64")


def parse_mplads_date(series: pd.Series) -> pd.Series:
    """Parse MPLADS date strings formatted as '%d-%b-%Y' into datetime64[ns]."""
    cleaned = _clean_text_series(series).replace({"NA": pd.NA, "N/A": pd.NA, "-": pd.NA})
    return pd.to_datetime(cleaned, format="%d-%b-%Y", errors="coerce")


def extract_work_id(series: pd.Series) -> pd.Series:
    """Extract canonical Work ID ('WS/<MP>/<FY>/<SEQ>') from a string series."""
    cleaned = _clean_text_series(series).fillna("")
    extracted = cleaned.str.extract(WORK_ID_REGEX, expand=False)
    return extracted.astype("string")


def split_activity_column(series: pd.Series) -> pd.DataFrame:
    """Split an activity string (e.g., '9.6 Providing drains...') into code and name."""
    cleaned = _clean_text_series(series).fillna("")
    parts = cleaned.str.extract(ACTIVITY_CODE_REGEX)
    activity_code = parts[0].astype("string")
    activity_name = parts[1].where(parts[1].notna(), cleaned.replace("", pd.NA)).astype("string")
    return pd.DataFrame(
        {
            "activity_code": activity_code,
            "activity_name": _clean_text_series(activity_name),
        },
        index=series.index,
    )


def split_sanctioned_work(series: pd.Series) -> pd.DataFrame:
    """Split sanctioned 'Work' strings into work_id, activity_raw, activity_code, activity_name."""
    cleaned = _clean_text_series(series).fillna("")
    matched = cleaned.str.extract(WORK_WITH_ACTIVITY_REGEX)
    work_id = matched[0].where(matched[0].notna(), extract_work_id(cleaned)).astype("string")
    activity_raw = _clean_text_series(matched[1]).astype("string")
    activity_parts = split_activity_column(activity_raw)
    return pd.DataFrame(
        {
            "work_id": work_id,
            "activity_raw": activity_raw,
            "activity_code": activity_parts["activity_code"],
            "activity_name": activity_parts["activity_name"],
        },
        index=series.index,
    )


def extract_work_id_parts(series: pd.Series) -> pd.DataFrame:
    """Parse work_id into mp_code, financial_year, and numeric work_seq_id."""
    cleaned = _clean_text_series(series).fillna("")
    parts = cleaned.str.extract(WORK_ID_PARTS_REGEX)
    return pd.DataFrame(
        {
            "mp_code": parts[0].astype("string"),
            "financial_year": parts[1].astype("string"),
            "work_seq_id": pd.to_numeric(parts[2], errors="coerce").astype("Int64"),
        },
        index=series.index,
    )


def extract_ida_parts(series: pd.Series) -> pd.DataFrame:
    """Parse IDA string 'DISTRICT(AUTHORITY_IDA)' into district and ida_authority."""
    cleaned = _clean_text_series(series).fillna("")
    parts = cleaned.str.extract(IDA_DISTRICT_REGEX)
    district = parts[0].where(parts[0].notna(), cleaned.replace("", pd.NA))
    district_norm = _clean_text_series(district).str.upper().astype("string")
    ida_authority = _clean_text_series(parts[1]).astype("string")
    return pd.DataFrame(
        {
            "district": district_norm,
            "ida_authority": ida_authority,
        },
        index=series.index,
    )


def normalize_entity_name(series: pd.Series) -> pd.Series:
    """Normalize entity names (MP, constituency, vendor) by collapsing whitespace and uppercasing."""
    cleaned = _clean_text_series(series)
    collapsed = cleaned.str.replace(r"\s+", " ", regex=True).str.upper()
    return collapsed.astype("string")


def strip_grand_total_row(
    df: pd.DataFrame,
    amount_col: str,
    fallback_cols: tuple[str, ...] = (),
) -> tuple[pd.DataFrame, float | None]:
    """Remove trailing 'Grand Total' or non-numeric Sr. No. summary rows and extract reported total."""
    sr_clean = _clean_text_series(df["Sr. No."])
    is_grand_total = sr_clean.str.casefold() == "grand total"
    is_non_numeric_sr = pd.to_numeric(sr_clean, errors="coerce").isna()
    summary_mask = (is_grand_total | is_non_numeric_sr).fillna(True)

    reported_total: float | None = None
    if summary_mask.any():
        candidate_cols = [amount_col, *[c for c in fallback_cols if c in df.columns]]
        summary_rows = df.loc[summary_mask]
        for col in candidate_cols:
            parsed = parse_indian_currency(summary_rows[col]).dropna()
            if not parsed.empty:
                reported_total = float(parsed.iloc[0])
                break

    filtered = df.loc[~summary_mask].copy().reset_index(drop=True)
    return filtered, reported_total


def validate_schema(df: pd.DataFrame, required_columns: set[str], dataset_name: str) -> None:
    """Validate that required columns exist and the DataFrame is non-empty."""
    missing = sorted(required_columns - set(df.columns))
    if missing:
        raise ValueError(f"{dataset_name} is missing required columns: {missing}")
    if df.empty:
        raise ValueError(f"{dataset_name} DataFrame is empty.")


def clean_sanctioned(raw_path: Path | str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Ingest, validate, and normalize the UP Works Sanctioned CSV."""
    path = Path(raw_path)
    raw_df = pd.read_csv(path, dtype=str, keep_default_na=True)
    validate_schema(raw_df, SANCTIONED_REQUIRED_COLUMNS, "up_sanctioned")

    df, reported_total = strip_grand_total_row(
        raw_df,
        amount_col="Sanction Amount ( ₹ )",
        fallback_cols=("Work Status",),
    )

    work_parts = split_sanctioned_work(df["Work"])
    id_parts = extract_work_id_parts(work_parts["work_id"])
    ida_parts = extract_ida_parts(df["IDA"])

    recommended_date = parse_mplads_date(df["Recommended date"])
    sanction_date = parse_mplads_date(df["Sanction Date"])
    sanction_amount = parse_indian_currency(df["Sanction Amount ( ₹ )"])

    clean_df = pd.DataFrame(
        {
            "sr_no": pd.to_numeric(_clean_text_series(df["Sr. No."]), errors="coerce").astype("Int64"),
            "work_category": _clean_text_series(df["Work category"]).astype("string"),
            "work_id": work_parts["work_id"],
            "mp_code": id_parts["mp_code"],
            "financial_year": id_parts["financial_year"],
            "work_seq_id": id_parts["work_seq_id"],
            "activity_code": work_parts["activity_code"],
            "activity_name": work_parts["activity_name"],
            "state": _clean_text_series(df["State"]).astype("string"),
            "ida": _clean_text_series(df["IDA"]).astype("string"),
            "district": ida_parts["district"],
            "ida_authority": ida_parts["ida_authority"],
            "mp_name": _clean_text_series(df["Hon'ble Members of Parliament"]).astype("string"),
            "mp_name_norm": normalize_entity_name(df["Hon'ble Members of Parliament"]),
            "constituency": _clean_text_series(df["Constituency"]).astype("string"),
            "constituency_norm": normalize_entity_name(df["Constituency"]),
            "work_description": _clean_text_series(df["Work description"]).astype("string"),
            "recommended_date": recommended_date,
            "sanction_date": sanction_date,
            "sanction_amount": sanction_amount,
            "work_status": _clean_text_series(df["Work Status"]).astype("string"),
            "days_to_sanction": (sanction_date - recommended_date).dt.days.astype("Int64"),
        }
    )

    computed_total = float(clean_df["sanction_amount"].sum(skipna=True))
    delta = (computed_total - reported_total) if reported_total is not None else None
    audit_meta: dict[str, Any] = {
        "source_path": str(path),
        "raw_rows": int(len(raw_df)),
        "clean_rows": int(len(clean_df)),
        "unique_work_ids": int(clean_df["work_id"].nunique(dropna=True)),
        "work_id_match_rate": float(clean_df["work_id"].notna().mean()),
        "reported_grand_total": reported_total,
        "computed_total": round(computed_total, 2),
        "reconciliation_delta": round(delta, 4) if delta is not None else None,
        "null_counts": {col: int(cnt) for col, cnt in clean_df.isna().sum().items() if cnt > 0},
    }
    return clean_df, audit_meta


def clean_expenditure(raw_path: Path | str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Ingest, validate, and normalize the UP Expenditure CSV."""
    path = Path(raw_path)
    raw_df = pd.read_csv(path, dtype=str, keep_default_na=True)
    validate_schema(raw_df, EXPENDITURE_REQUIRED_COLUMNS, "up_expenditure")

    df, reported_total = strip_grand_total_row(
        raw_df,
        amount_col="Fund Disbursed Amount ( ₹ )",
    )

    work_id = extract_work_id(df["Work ID"])
    id_parts = extract_work_id_parts(work_id)
    activity_parts = split_activity_column(df["Work"])
    ida_parts = extract_ida_parts(df["IDA"])

    clean_df = pd.DataFrame(
        {
            "sr_no": pd.to_numeric(_clean_text_series(df["Sr. No."]), errors="coerce").astype("Int64"),
            "state": _clean_text_series(df["State"]).astype("string"),
            "work_id": work_id,
            "mp_code": id_parts["mp_code"],
            "financial_year": id_parts["financial_year"],
            "work_seq_id": id_parts["work_seq_id"],
            "activity_code": activity_parts["activity_code"],
            "activity_name": activity_parts["activity_name"],
            "ida": _clean_text_series(df["IDA"]).astype("string"),
            "district": ida_parts["district"],
            "ida_authority": ida_parts["ida_authority"],
            "mp_name": _clean_text_series(df["Hon'ble Members of Parliament"]).astype("string"),
            "mp_name_norm": normalize_entity_name(df["Hon'ble Members of Parliament"]),
            "constituency": _clean_text_series(df["Constituency"]).astype("string"),
            "constituency_norm": normalize_entity_name(df["Constituency"]),
            "expenditure_date": parse_mplads_date(df["Expenditure Date"]),
            "vendor_name": _clean_text_series(df["Vendor Name"]).astype("string"),
            "vendor_name_norm": normalize_entity_name(df["Vendor Name"]),
            "payment_status": _clean_text_series(df["Payment Status"]).astype("string"),
            "disbursed_amount": parse_indian_currency(df["Fund Disbursed Amount ( ₹ )"]),
        }
    )

    computed_total = float(clean_df["disbursed_amount"].sum(skipna=True))
    delta = (computed_total - reported_total) if reported_total is not None else None
    audit_meta: dict[str, Any] = {
        "source_path": str(path),
        "raw_rows": int(len(raw_df)),
        "clean_rows": int(len(clean_df)),
        "unique_work_ids": int(clean_df["work_id"].nunique(dropna=True)),
        "work_id_match_rate": float(clean_df["work_id"].notna().mean()),
        "reported_grand_total": reported_total,
        "computed_total": round(computed_total, 2),
        "reconciliation_delta": round(delta, 4) if delta is not None else None,
        "null_counts": {col: int(cnt) for col, cnt in clean_df.isna().sum().items() if cnt > 0},
    }
    return clean_df, audit_meta


def build_work_audit_table(
    sanctioned_df: pd.DataFrame,
    expenditure_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate expenditure to work_id level and outer-join onto sanctioned works."""
    exp_work = expenditure_df.assign(
        disbursed_success=np.where(
            expenditure_df["payment_status"] == "Payment Success",
            expenditure_df["disbursed_amount"],
            0.0,
        ),
        disbursed_in_progress=np.where(
            expenditure_df["payment_status"] == "Payment In-Progress",
            expenditure_df["disbursed_amount"],
            0.0,
        ),
    )

    vendor_totals = (
        exp_work.groupby(["work_id", "vendor_name_norm"], dropna=False)["disbursed_amount"]
        .sum()
        .reset_index()
        .sort_values(["work_id", "disbursed_amount"], ascending=[True, False])
        .drop_duplicates(subset=["work_id"], keep="first")
        .rename(columns={"vendor_name_norm": "primary_vendor"})[["work_id", "primary_vendor"]]
    )

    exp_agg = (
        exp_work.groupby("work_id", as_index=False)
        .agg(
            total_disbursed=("disbursed_amount", "sum"),
            disbursed_success=("disbursed_success", "sum"),
            disbursed_in_progress=("disbursed_in_progress", "sum"),
            payment_count=("sr_no", "count"),
            unique_vendor_count=("vendor_name_norm", "nunique"),
            first_expenditure_date=("expenditure_date", "min"),
            last_expenditure_date=("expenditure_date", "max"),
            exp_ida=("ida", "first"),
            exp_district=("district", "first"),
            exp_mp_name_norm=("mp_name_norm", "first"),
            exp_constituency_norm=("constituency_norm", "first"),
            exp_activity_name=("activity_name", "first"),
        )
        .merge(vendor_totals, on="work_id", how="left")
    )

    audit_df = sanctioned_df.merge(exp_agg, on="work_id", how="outer", indicator="_merge")
    audit_df["join_status"] = (
        audit_df["_merge"]
        .map(
            {
                "both": "matched",
                "left_only": "sanctioned_only",
                "right_only": "expenditure_only",
            }
        )
        .astype("string")
    )
    audit_df = audit_df.drop(columns=["_merge"])

    for col in ("total_disbursed", "disbursed_success", "disbursed_in_progress"):
        audit_df[col] = audit_df[col].fillna(0.0).astype("float64")
    for col in ("payment_count", "unique_vendor_count"):
        audit_df[col] = audit_df[col].fillna(0).astype("Int64")

    # Backfill entity fields for expenditure-only orphan works
    audit_df["ida"] = audit_df["ida"].fillna(audit_df["exp_ida"])
    audit_df["district"] = audit_df["district"].fillna(audit_df["exp_district"])
    audit_df["mp_name_norm"] = audit_df["mp_name_norm"].fillna(audit_df["exp_mp_name_norm"])
    audit_df["constituency_norm"] = audit_df["constituency_norm"].fillna(audit_df["exp_constituency_norm"])
    audit_df["activity_name"] = audit_df["activity_name"].fillna(audit_df["exp_activity_name"])
    audit_df = audit_df.drop(
        columns=["exp_ida", "exp_district", "exp_mp_name_norm", "exp_constituency_norm", "exp_activity_name"]
    )

    valid_sanction = audit_df["sanction_amount"].notna() & (audit_df["sanction_amount"] > 0)
    audit_df["utilization_ratio"] = np.where(
        valid_sanction,
        audit_df["total_disbursed"] / audit_df["sanction_amount"],
        np.nan,
    )
    audit_df["cost_overrun_amount"] = audit_df["total_disbursed"] - audit_df["sanction_amount"]
    audit_df["is_cost_overrun"] = (
        audit_df["sanction_amount"].notna()
        & (audit_df["total_disbursed"] > (audit_df["sanction_amount"] + 1e-2))
    )
    audit_df["days_sanction_to_first_disbursement"] = (
        audit_df["first_expenditure_date"] - audit_df["sanction_date"]
    ).dt.days.astype("Int64")
    audit_df["days_sanction_to_last_disbursement"] = (
        audit_df["last_expenditure_date"] - audit_df["sanction_date"]
    ).dt.days.astype("Int64")
    return audit_df


def run_etl(
    raw_dir: Path | str = Path("data/raw/up"),
    processed_dir: Path | str = Path("data/processed/up"),
) -> dict[str, Any]:
    """Execute end-to-end UP ETL pipeline and persist cleaned Parquet artifacts."""
    raw_path = Path(raw_dir)
    out_path = Path(processed_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    sanctioned_df, sanctioned_meta = clean_sanctioned(raw_path / "up_sanctioned.csv")
    expenditure_df, expenditure_meta = clean_expenditure(raw_path / "up_expenditure.csv")
    work_audit_df = build_work_audit_table(sanctioned_df, expenditure_df)

    sanctioned_out = out_path / "up_sanctioned_clean.parquet"
    expenditure_out = out_path / "up_expenditure_clean.parquet"
    audit_out = out_path / "up_work_audit.parquet"
    summary_out = out_path / "etl_audit_summary.json"

    sanctioned_df.to_parquet(sanctioned_out, index=False)
    expenditure_df.to_parquet(expenditure_out, index=False)
    work_audit_df.to_parquet(audit_out, index=False)

    join_counts = {str(k): int(v) for k, v in work_audit_df["join_status"].value_counts().items()}
    summary: dict[str, Any] = {
        "sanctioned": sanctioned_meta,
        "expenditure": expenditure_meta,
        "work_audit": {
            "total_rows": int(len(work_audit_df)),
            "join_counts": join_counts,
            "cost_overrun_count": int(work_audit_df["is_cost_overrun"].sum()),
        },
        "artifacts": {
            "sanctioned_parquet": str(sanctioned_out),
            "expenditure_parquet": str(expenditure_out),
            "work_audit_parquet": str(audit_out),
        },
    }
    summary_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    """CLI entrypoint for running the UP MPLADS ETL pipeline."""
    parser = argparse.ArgumentParser(description="Clean and normalize UP MPLADS CSV datasets.")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/up"), help="Directory containing raw CSVs.")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=Path("data/processed/up"),
        help="Directory for cleaned Parquet outputs.",
    )
    args = parser.parse_args()
    summary = run_etl(raw_dir=args.raw_dir, processed_dir=args.processed_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
