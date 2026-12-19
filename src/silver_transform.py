import argparse
import os
import re
from datetime import datetime, timezone

import pandas as pd
from botocore.exceptions import ClientError, NoCredentialsError

from src.s3_helper import get_s3_client, load_config, upload_file_to_s3

VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_vin(val):
    if pd.isna(val):
        return ""
    return str(val).strip().upper()


def is_valid_vin(vin):
    return bool(VIN_PATTERN.match(vin))


def add_quarantine(quarantine_list, batch_id, source_file, reason, row_dict):
    quarantine_list.append(
        {
            "batch_id": batch_id,
            "source_file": source_file,
            "error_reason": reason,
            "quarantine_ts": now_utc(),
            "raw_record": str(row_dict),
        }
    )


def deduplicate_cdc(df, key_cols, quarantine_list, batch_id, source_file):
    """Keep latest row per business key by change_timestamp DESC; log superseded duplicates."""
    if df.empty:
        return df
    df = df.copy()
    df["_ts_sort"] = pd.to_datetime(df["change_timestamp"], errors="coerce")
    df = df.sort_values(by=["_ts_sort"], ascending=[False])
    dup_mask = df.duplicated(subset=key_cols, keep="first")
    for _, row in df[dup_mask].iterrows():
        add_quarantine(quarantine_list, batch_id, source_file, "SUPERSEDED_CDC_DUPLICATE", row.to_dict())
    return df[~dup_mask].drop(columns=["_ts_sort"]).reset_index(drop=True)


def run_silver_layer(bronze_root, silver_dir, quarantine_dir):
    """
    Transform Day 1, Day 2, and Day 3 Bronze CSVs into clean Silver Parquet tables.
    Invalid or duplicate records are routed to Quarantine.
    """
    os.makedirs(silver_dir, exist_ok=True)
    os.makedirs(quarantine_dir, exist_ok=True)
    quarantine_rows = []

    print("\n=== RUNNING SILVER LAYER TRANSFORMATIONS ===")

    # 1. Reference & Master Dimensions
    cal = pd.read_csv(os.path.join(bronze_root, "day1", "calendar.csv"))
    cal["full_date"] = pd.to_datetime(cal["full_date"]).dt.strftime("%Y-%m-%d")
    cal.to_parquet(os.path.join(silver_dir, "calendar.parquet"), index=False)

    plants = pd.read_csv(os.path.join(bronze_root, "day1", "plant_master.csv"))
    plants["plant_code"] = plants["plant_code"].astype(str).str.strip().str.upper()
    plants.to_parquet(os.path.join(silver_dir, "plant_master.parquet"), index=False)

    dealers = pd.read_csv(os.path.join(bronze_root, "day1", "dealer_master.csv"))
    dealers["dealer_code"] = dealers["dealer_code"].astype(str).str.strip().str.upper()
    dealers.to_parquet(os.path.join(silver_dir, "dealer_master.parquet"), index=False)

    models = pd.read_csv(os.path.join(bronze_root, "day1", "model_catalog.csv"))
    models["model_code"] = models["model_code"].astype(str).str.strip().str.upper()

    vehicles = pd.read_csv(os.path.join(bronze_root, "day1", "vehicle_master.csv"))
    vehicles["vin"] = vehicles["vin"].apply(clean_vin)
    vehicles["model_code"] = vehicles["model_code"].astype(str).str.strip().str.upper()

    valid_v_mask = vehicles["vin"].apply(is_valid_vin)
    for _, row in vehicles[~valid_v_mask].iterrows():
        add_quarantine(quarantine_rows, "DAY1", "vehicle_master.csv", "INVALID_VIN", row.to_dict())

    vehicles_clean = vehicles[valid_v_mask].drop_duplicates(subset=["vin"], keep="first")
    vehicles_enriched = vehicles_clean.merge(
        models[["model_code", "model_name", "body_type"]], on="model_code", how="left"
    )
    vehicles_enriched.to_parquet(os.path.join(silver_dir, "vehicle_master.parquet"), index=False)
    print(f"  [OK] Reference & Vehicle Masters -> {len(vehicles_enriched)} vehicles, {len(plants)} plants, {len(dealers)} dealers, {len(cal)} dates")

    # 2. Day 1 Production Orders
    po1 = pd.read_csv(os.path.join(bronze_root, "day1", "production_orders_cdc.csv"))
    po1["vin"] = po1["vin"].apply(clean_vin)
    po1["plant_code"] = po1["plant_code"].astype(str).str.strip().str.upper()
    po1["production_order_id"] = po1["production_order_id"].astype(str).str.strip().str.upper()

    valid_po1 = []
    for _, row in po1.iterrows():
        if not is_valid_vin(row["vin"]) or not row["production_order_id"]:
            add_quarantine(quarantine_rows, "DAY1", "production_orders_cdc.csv", "INVALID_VIN_OR_ORDER_ID", row.to_dict())
            continue
        if float(row["units_produced"]) < 0:
            add_quarantine(quarantine_rows, "DAY1", "production_orders_cdc.csv", "NEGATIVE_UNITS", row.to_dict())
            continue
        valid_po1.append(row)

    po1_df = pd.DataFrame(valid_po1).drop_duplicates(subset=["production_order_id", "vin"], keep="first")
    po1_completed = po1_df[po1_df["status"] == "Completed"].copy()
    po1_wip = po1_df[po1_df["status"] != "Completed"].copy()

    start_ts = pd.to_datetime(po1_completed["actual_start"])
    end_ts = pd.to_datetime(po1_completed["actual_completion"])
    po1_completed["cycle_time_hours"] = ((end_ts - start_ts).dt.total_seconds() / 3600.0).round(2)
    po1_completed["completion_date"] = end_ts.dt.strftime("%Y-%m-%d")
    po1_completed["rework_hours"] = 0.0
    po1_completed["defect_count"] = 0
    po1_completed["primary_defect_code"] = "NONE"
    po1_completed["first_pass_flag"] = 1

    po1_completed.to_parquet(os.path.join(silver_dir, "production_orders_day1_completed.parquet"), index=False)
    po1_wip.to_parquet(os.path.join(silver_dir, "production_orders_day1_wip.parquet"), index=False)
    print(f"  [OK] Day 1 Production -> {len(po1_completed)} Completed, {len(po1_wip)} In Progress (held in Silver)")

    # 3. Day 1 Dealer Sales (align schema to Day 2/3)
    s1 = pd.read_csv(os.path.join(bronze_root, "day1", "dealer_sales.csv"))
    s1 = s1.rename(columns={"quantity": "units_sold", "gross_sales_amount": "gross_amount"})
    s1["vin"] = s1["vin"].apply(clean_vin)
    s1["dealer_code"] = s1["dealer_code"].astype(str).str.strip().str.upper()
    s1["currency"] = s1["currency"].astype(str).str.strip().str.upper()

    valid_s1 = []
    for _, row in s1.iterrows():
        if not is_valid_vin(row["vin"]):
            add_quarantine(quarantine_rows, "DAY1", "dealer_sales.csv", "INVALID_VIN", row.to_dict())
            continue
        if abs(float(row["net_sales_amount"]) - (float(row["gross_amount"]) - float(row["discount_amount"]))) > 0.01:
            add_quarantine(quarantine_rows, "DAY1", "dealer_sales.csv", "NET_AMOUNT_MISMATCH", row.to_dict())
            continue
        valid_s1.append(row)

    s1_df = pd.DataFrame(valid_s1).drop_duplicates(subset=["invoice_id", "invoice_line_no"], keep="first")
    s1_df.to_parquet(os.path.join(silver_dir, "dealer_sales_day1.parquet"), index=False)
    print(f"  [OK] Day 1 Sales -> {len(s1_df)} valid rows (INR)")

    # 4. Day 2 & Day 3 Incremental CDC Production + Sales
    for day_lbl in ("day2", "day3"):
        p_fn = f"fact_production_{day_lbl}_incremental.csv"
        p_df = pd.read_csv(os.path.join(bronze_root, day_lbl, p_fn))
        p_df["vin"] = p_df["vin"].apply(clean_vin)
        p_df["plant_code"] = p_df["plant_code"].astype(str).str.strip().str.upper()
        p_df["primary_defect_code"] = p_df["primary_defect_code"].astype(str).str.strip().str.upper()
        p_df["operation"] = p_df["operation"].astype(str).str.strip().str.upper()
        p_df = deduplicate_cdc(p_df, ["production_order_id", "vin"], quarantine_rows, day_lbl.upper(), p_fn)
        p_df.to_parquet(os.path.join(silver_dir, f"production_cdc_{day_lbl}.parquet"), index=False)

        s_fn = f"fact_sales_{day_lbl}_incremental.csv"
        s_df = pd.read_csv(os.path.join(bronze_root, day_lbl, s_fn))
        s_df["vin"] = s_df["vin"].apply(clean_vin)
        s_df["dealer_code"] = s_df["dealer_code"].astype(str).str.strip().str.upper()
        s_df["currency"] = s_df["currency"].astype(str).str.strip().str.upper()
        s_df["operation"] = s_df["operation"].astype(str).str.strip().str.upper()
        s_df = deduplicate_cdc(s_df, ["invoice_id", "invoice_line_no"], quarantine_rows, day_lbl.upper(), s_fn)
        s_df.to_parquet(os.path.join(silver_dir, f"sales_cdc_{day_lbl}.parquet"), index=False)

        print(f"  [OK] {day_lbl.upper()} CDC -> Prod={len(p_df)} ops, Sales={len(s_df)} ops")

    # 5. Save Quarantine (even if empty, write schema cleanly)
    q_cols = ["batch_id", "source_file", "error_reason", "quarantine_ts", "raw_record"]
    q_df = pd.DataFrame(quarantine_rows, columns=q_cols)
    q_df.to_parquet(os.path.join(quarantine_dir, "quarantine_records.parquet"), index=False)
    q_df.to_csv(os.path.join(quarantine_dir, "quarantine_records.csv"), index=False)
    print(f"  [DQ] Quarantine records written: {len(q_df)}")
    return len(q_df)


def upload_folder_to_s3(s3_client, local_dir, bucket_name, s3_prefix):
    uploaded = 0
    for fn in sorted(os.listdir(local_dir)):
        full_path = os.path.join(local_dir, fn)
        if os.path.isfile(full_path):
            s3_key = f"{s3_prefix.rstrip('/')}/{fn}"
            upload_file_to_s3(s3_client, full_path, bucket_name, s3_key)
            print(f"  [S3] Uploaded -> s3://{bucket_name}/{s3_key}")
            uploaded += 1
    return uploaded


def main():
    parser = argparse.ArgumentParser(description="ABC Motors Silver Layer Transformation")
    parser.add_argument("--mode", choices=["local", "aws"], default="local", help="Save locally or also upload Silver/Quarantine to AWS S3")
    parser.add_argument("--bucket", default=None, help="S3 bucket name (for --mode aws)")
    parser.add_argument("--region", default=None, help="AWS region")
    args = parser.parse_args()

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bronze_dl = os.path.join(repo_root, "data", "bronze_download")
    bronze_root = bronze_dl if os.path.isdir(os.path.join(bronze_dl, "day1")) else os.path.join(repo_root, "data")
    silver_dir = os.path.join(repo_root, "data", "silver")
    quarantine_dir = os.path.join(repo_root, "data", "quarantine")

    run_silver_layer(bronze_root, silver_dir, quarantine_dir)

    if args.mode == "aws":
        cfg = load_config()
        bucket_name = args.bucket or cfg["bucket_name"]
        region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
        try:
            s3 = get_s3_client(region_name)
            upload_folder_to_s3(s3, silver_dir, bucket_name, "silver")
            upload_folder_to_s3(s3, quarantine_dir, bucket_name, "quarantine")
        except NoCredentialsError:
            print("\n[ERROR] AWS credentials not found. Silver files were saved locally in data/silver/.")
        except ClientError as exc:
            print(f"\n[WARN] Could not upload Silver to S3 ({exc}). Update IAM policy using config/iam_full_lakehouse_policy.json.")


if __name__ == "__main__":
    main()
