import argparse
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone

import pandas as pd
from botocore.exceptions import ClientError, NoCredentialsError

from src.s3_helper import get_s3_client, load_config

GOLD_FILES = [
    "Dim_Date.parquet",
    "Dim_Vehicle.parquet",
    "Dim_Plant.parquet",
    "Dim_Dealer.parquet",
    "Dim_Defect.parquet",
    "Fact_Production.parquet",
    "Fact_Sales.parquet",
    "kpi_summary.json",
    "reconciliation_report.json",
]


def download_gold_from_s3(bucket_name, region_name, target_dir):
    """Download Gold layer artifacts (and optional quarantine/logs) from AWS S3."""
    s3 = get_s3_client(region_name)
    gold_dir = os.path.join(target_dir, "gold")
    quarantine_dir = os.path.join(target_dir, "quarantine")
    os.makedirs(gold_dir, exist_ok=True)
    os.makedirs(quarantine_dir, exist_ok=True)

    for fn in GOLD_FILES:
        s3.download_file(bucket_name, f"gold/{fn}", os.path.join(gold_dir, fn))

    try:
        s3.download_file(
            bucket_name,
            "quarantine/quarantine_records.csv",
            os.path.join(quarantine_dir, "quarantine_records.csv"),
        )
    except ClientError:
        pass

    return gold_dir, quarantine_dir


def build_dashboard_payload(gold_dir, quarantine_dir=None, data_source_label="Local Gold (data/gold)"):
    """Load the 5 Dimensions + 2 Facts + recon/KPI JSONs and build a denormalized JS payload."""
    dim_date = pd.read_parquet(os.path.join(gold_dir, "Dim_Date.parquet"))
    dim_vehicle = pd.read_parquet(os.path.join(gold_dir, "Dim_Vehicle.parquet"))
    dim_plant = pd.read_parquet(os.path.join(gold_dir, "Dim_Plant.parquet"))
    dim_dealer = pd.read_parquet(os.path.join(gold_dir, "Dim_Dealer.parquet"))
    dim_defect = pd.read_parquet(os.path.join(gold_dir, "Dim_Defect.parquet"))
    fact_prod = pd.read_parquet(os.path.join(gold_dir, "Fact_Production.parquet"))
    fact_sales = pd.read_parquet(os.path.join(gold_dir, "Fact_Sales.parquet"))

    with open(os.path.join(gold_dir, "kpi_summary.json"), "r", encoding="utf-8") as f:
        kpi_summary = json.load(f)
    with open(os.path.join(gold_dir, "reconciliation_report.json"), "r", encoding="utf-8") as f:
        recon_report = json.load(f)

    # Enrich Fact_Production for interactive filtering in browser
    prod_df = (
        fact_prod.merge(dim_date[["date_key", "full_date"]], on="date_key", how="left")
        .merge(
            dim_vehicle[["vehicle_key", "model_code", "model_name", "body_type", "variant", "fuel_type", "model_year"]],
            on="vehicle_key",
            how="left",
        )
        .merge(
            dim_plant[["plant_key", "plant_code", "plant_name", "city", "daily_capacity_units"]],
            on="plant_key",
            how="left",
        )
        .merge(
            dim_defect[["defect_key", "defect_code", "defect_category", "severity"]],
            on="defect_key",
            how="left",
        )
    )
    prod_df = prod_df.sort_values(by=["production_order_id"]).reset_index(drop=True)

    # Map production completion date per vehicle_key for lead time calculation
    comp_date_map = {}
    for _, r in prod_df.iterrows():
        vk = int(r["vehicle_key"])
        dt_str = str(r["full_date"])
        if vk not in comp_date_map or dt_str < comp_date_map[vk]:
            comp_date_map[vk] = dt_str

    # Enrich Fact_Sales for interactive filtering in browser
    sales_df = (
        fact_sales.merge(dim_date[["date_key", "full_date"]], on="date_key", how="left")
        .merge(
            dim_vehicle[["vehicle_key", "model_code", "model_name", "body_type", "variant", "fuel_type", "model_year"]],
            on="vehicle_key",
            how="left",
        )
        .merge(
            dim_dealer[["dealer_key", "dealer_code", "dealer_name", "region", "city"]],
            on="dealer_key",
            how="left",
        )
    )
    sales_df = sales_df.sort_values(by=["invoice_id", "invoice_line_no"]).reset_index(drop=True)

    # Compute per-row lead_days (and mark first positive sale per VIN to avoid double-counting resold VINs)
    seen_vins = set()
    lead_days_list = []
    comp_dates_list = []
    is_first_sale_list = []
    for _, r in sales_df.iterrows():
        vk = int(r["vehicle_key"])
        inv_date = str(r["full_date"])
        comp_date = comp_date_map.get(vk)
        comp_dates_list.append(comp_date or "")
        if comp_date and int(r["units_sold"]) > 0:
            delta = (pd.to_datetime(inv_date) - pd.to_datetime(comp_date)).days
            lead_days_list.append(int(delta))
            is_first = vk not in seen_vins
            is_first_sale_list.append(bool(is_first))
            seen_vins.add(vk)
        else:
            lead_days_list.append(None)
            is_first_sale_list.append(False)

    sales_df["completion_date"] = comp_dates_list
    sales_df["lead_time_days"] = lead_days_list
    sales_df["is_first_positive_sale"] = is_first_sale_list

    # Quarantine count & preview
    quarantine_count = 0
    quarantine_sample = []
    if quarantine_dir:
        q_csv = os.path.join(quarantine_dir, "quarantine_records.csv")
        if os.path.isfile(q_csv):
            q_df = pd.read_csv(q_csv)
            quarantine_count = int(len(q_df))
            quarantine_sample = q_df.head(10).to_dict(orient="records")

    # Gold table catalog metadata (strictly 5 dims + 2 facts)
    table_catalog = [
        {"name": "Dim_Date", "type": "Dimension", "rows": int(len(dim_date)), "key": "date_key (PK)", "note": "75 calendar days (Oct 1 – Dec 14, 2026) + -1 Unknown"},
        {"name": "Dim_Vehicle", "type": "Dimension", "rows": int(len(dim_vehicle)), "key": "vehicle_key (PK) / vin (BK)", "note": "20 SYNTHCAR VINs enriched with model_catalog + -1 Unknown"},
        {"name": "Dim_Plant", "type": "Dimension", "rows": int(len(dim_plant)), "key": "plant_key (PK) / plant_code", "note": "PL01 Chennai (250/day), PL02 Pune (220/day) + -1 Unknown"},
        {"name": "Dim_Dealer", "type": "Dimension", "rows": int(len(dim_dealer)), "key": "dealer_key (PK) / dealer_code", "note": "DL01 South, DL02 West, DL03 North + -1 Unknown"},
        {"name": "Dim_Defect", "type": "Dimension", "rows": int(len(dim_defect)), "key": "defect_key (PK) / defect_code", "note": "0 = NONE ('No Defect'), 1 = PAINT, -1 = UNKNOWN"},
        {"name": "Fact_Production", "type": "Fact", "rows": int(len(fact_prod)), "key": "(production_order_id, vin)", "note": "Day 1: 18 -> Day 2: 20 -> Day 3: 19 completed orders"},
        {"name": "Fact_Sales", "type": "Fact", "rows": int(len(fact_sales)), "key": "(invoice_id, invoice_line_no)", "note": "Day 1: 13 -> Day 2: 14 -> Day 3: 15 active INR invoices"},
    ]

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "data_source": data_source_label,
        "kpi_summary": kpi_summary,
        "reconciliation": recon_report,
        "table_catalog": table_catalog,
        "quarantine_count": quarantine_count,
        "quarantine_sample": quarantine_sample,
        "production": prod_df.to_dict(orient="records"),
        "sales": sales_df.to_dict(orient="records"),
    }


def render_dashboard_html(payload, template_path):
    """Inject the live JSON payload safely into dashboard/template.html."""
    with open(template_path, "r", encoding="utf-8") as f:
        html = f.read()
    safe_json = json.dumps(payload, indent=2).replace("</script>", "<\\/script>")
    if "__DASHBOARD_DATA__" not in html:
        raise ValueError("Template is missing __DASHBOARD_DATA__ placeholder.")
    return html.replace("__DASHBOARD_DATA__", safe_json)


def build_dashboard(mode="local", bucket_name=None, region_name=None, output_path=None):
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = load_config()
    bucket_name = bucket_name or cfg["bucket_name"]
    region_name = region_name or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
    template_path = os.path.join(repo_root, "dashboard", "template.html")
    output_path = output_path or os.path.join(repo_root, "dashboard", "index.html")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    tmp_dir = None
    try:
        if mode == "aws":
            tmp_dir = tempfile.mkdtemp()
            print(f"[AWS] Downloading Gold layer tables from s3://{bucket_name}/gold/ ...")
            gold_dir, quarantine_dir = download_gold_from_s3(bucket_name, region_name, tmp_dir)
            label = f"AWS S3 Live (s3://{bucket_name}/gold/)"
        else:
            gold_dir = os.path.join(repo_root, "data", "gold")
            quarantine_dir = os.path.join(repo_root, "data", "quarantine")
            label = "Local Gold Layer (data/gold/)"

        payload = build_dashboard_payload(gold_dir, quarantine_dir, data_source_label=label)
        html = render_dashboard_html(payload, template_path)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[OK] Built interactive dashboard -> {output_path} ({len(html):,} bytes)")
        print(f"     Source: {label}")
        print(f"     Production rows: {len(payload['production'])} | Sales rows: {len(payload['sales'])} | Quarantine: {payload['quarantine_count']}")
        return output_path, payload
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Build ABC Motors Interactive BI Dashboard")
    parser.add_argument("--mode", choices=["local", "aws"], default="local", help="Load Gold data from local data/gold/ or live AWS S3")
    parser.add_argument("--bucket", default=None, help="S3 bucket name (for --mode aws)")
    parser.add_argument("--region", default=None, help="AWS region")
    args = parser.parse_args()

    try:
        build_dashboard(mode=args.mode, bucket_name=args.bucket, region_name=args.region)
    except NoCredentialsError:
        print("[ERROR] AWS credentials not found. Set AWS_ACCESS_KEY_ID/SECRET_ACCESS_KEY or run with --mode local.")
        raise SystemExit(1)
    except ClientError as exc:
        print(f"[ERROR] Failed to read Gold layer from S3: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
