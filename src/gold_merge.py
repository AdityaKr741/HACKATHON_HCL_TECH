import argparse
import json
import os

import pandas as pd
from botocore.exceptions import ClientError, NoCredentialsError

from src.s3_helper import get_s3_client, load_config
from src.silver_transform import upload_folder_to_s3


def build_dimensions(silver_dir):
    """Build strictly 5 conformed dimensions with -1 Unknown surrogate keys."""
    # 1. Dim_Date
    cal = pd.read_parquet(os.path.join(silver_dir, "calendar.parquet"))
    unknown_date = pd.DataFrame(
        [{"date_key": -1, "full_date": "1900-01-01", "day": 1, "month": 1, "quarter": 1, "year": 1900, "week": 1, "day_name": "Unknown"}]
    )
    dim_date = pd.concat([unknown_date, cal], ignore_index=True)

    # 2. Dim_Vehicle
    veh = pd.read_parquet(os.path.join(silver_dir, "vehicle_master.parquet")).reset_index(drop=True)
    veh["vehicle_key"] = veh.index + 1
    unknown_veh = pd.DataFrame(
        [{"vehicle_key": -1, "vin": "UNKNOWN", "model_code": "UNK", "model_name": "Unknown", "body_type": "Unknown", "variant": "Unknown", "engine_type": "Unknown", "fuel_type": "Unknown", "model_year": 0}]
    )
    dim_vehicle = pd.concat(
        [unknown_veh, veh[["vehicle_key", "vin", "model_code", "model_name", "body_type", "variant", "engine_type", "fuel_type", "model_year"]]],
        ignore_index=True,
    )

    # 3. Dim_Plant
    plt_df = pd.read_parquet(os.path.join(silver_dir, "plant_master.parquet")).reset_index(drop=True)
    plt_df["plant_key"] = plt_df.index + 1
    unknown_plt = pd.DataFrame(
        [{"plant_key": -1, "plant_code": "UNK", "plant_name": "Unknown Plant", "city": "Unknown", "state": "Unknown", "country": "Unknown", "daily_capacity_units": 0}]
    )
    dim_plant = pd.concat(
        [unknown_plt, plt_df[["plant_key", "plant_code", "plant_name", "city", "state", "country", "daily_capacity_units"]]],
        ignore_index=True,
    )

    # 4. Dim_Dealer
    dlr = pd.read_parquet(os.path.join(silver_dir, "dealer_master.parquet")).reset_index(drop=True)
    dlr["dealer_key"] = dlr.index + 1
    unknown_dlr = pd.DataFrame(
        [{"dealer_key": -1, "dealer_code": "UNK", "dealer_name": "Unknown Dealer", "region": "Unknown", "city": "Unknown", "state": "Unknown"}]
    )
    dim_dealer = pd.concat(
        [unknown_dlr, dlr[["dealer_key", "dealer_code", "dealer_name", "region", "city", "state"]]],
        ignore_index=True,
    )

    # 5. Dim_Defect (includes 'NONE' -> 'No Defect' and 'PAINT')
    dim_defect = pd.DataFrame(
        [
            {"defect_key": -1, "defect_code": "UNKNOWN", "defect_category": "Unknown", "severity": "Unknown", "defect_description": "Late-arriving or unmapped defect"},
            {"defect_key": 0, "defect_code": "NONE", "defect_category": "No Defect", "severity": "None", "defect_description": "Inspected vehicle with zero defects"},
            {"defect_key": 1, "defect_code": "PAINT", "defect_category": "Paint & Finish", "severity": "Medium", "defect_description": "Paint surface or finish defect"},
        ]
    )

    return {
        "Dim_Date": dim_date,
        "Dim_Vehicle": dim_vehicle,
        "Dim_Plant": dim_plant,
        "Dim_Dealer": dim_dealer,
        "Dim_Defect": dim_defect,
    }


def merge_fact_production(silver_dir, dims):
    """Apply Day 1 load + Day 2 & Day 3 CDC MERGE into Fact_Production."""
    date_map = dict(zip(dims["Dim_Date"]["full_date"], dims["Dim_Date"]["date_key"]))
    veh_map = dict(zip(dims["Dim_Vehicle"]["vin"], dims["Dim_Vehicle"]["vehicle_key"]))
    plt_map = dict(zip(dims["Dim_Plant"]["plant_code"], dims["Dim_Plant"]["plant_key"]))
    def_map = dict(zip(dims["Dim_Defect"]["defect_code"], dims["Dim_Defect"]["defect_key"]))

    def to_fact_row(r):
        return {
            "production_order_id": r["production_order_id"],
            "vin": r["vin"],
            "date_key": int(date_map.get(str(r["completion_date"])[:10], -1)),
            "vehicle_key": int(veh_map.get(r["vin"], -1)),
            "plant_key": int(plt_map.get(r["plant_code"], -1)),
            "defect_key": int(def_map.get(r["primary_defect_code"], -1)),
            "units_produced": int(r["units_produced"]),
            "actual_hours": float(r["actual_hours"]),
            "rework_hours": float(r["rework_hours"]),
            "defect_count": int(r["defect_count"]),
            "first_pass_flag": int(r["first_pass_flag"]),
        }

    # Day 1 Completed Orders
    p1 = pd.read_parquet(os.path.join(silver_dir, "production_orders_day1_completed.parquet"))
    state = {}
    for _, r in p1.iterrows():
        key = (r["production_order_id"], r["vin"])
        state[key] = to_fact_row(r)
    recon = {"day1_rows": len(state)}

    # Day 2 & Day 3 Incremental MERGE
    for day_lbl in ("day2", "day3"):
        cdc = pd.read_parquet(os.path.join(silver_dir, f"production_cdc_{day_lbl}.parquet"))
        counts = {"INSERT": 0, "UPDATE": 0, "DELETE": 0}
        for _, r in cdc.iterrows():
            op = r["operation"]
            key = (r["production_order_id"], r["vin"])
            if op in ("INSERT", "UPDATE"):
                state[key] = to_fact_row(r)
                counts[op] += 1
            elif op == "DELETE":
                state.pop(key, None)
                counts["DELETE"] += 1
        recon[f"{day_lbl}_ops"] = counts
        recon[f"{day_lbl}_rows_after"] = len(state)

    fact_prod = pd.DataFrame(list(state.values()))
    return fact_prod, recon


def merge_fact_sales(silver_dir, dims):
    """Apply Day 1 load + Day 2 & Day 3 CDC MERGE into Fact_Sales."""
    date_map = dict(zip(dims["Dim_Date"]["full_date"], dims["Dim_Date"]["date_key"]))
    veh_map = dict(zip(dims["Dim_Vehicle"]["vin"], dims["Dim_Vehicle"]["vehicle_key"]))
    dlr_map = dict(zip(dims["Dim_Dealer"]["dealer_code"], dims["Dim_Dealer"]["dealer_key"]))

    def to_fact_row(r):
        return {
            "invoice_id": r["invoice_id"],
            "invoice_line_no": int(r["invoice_line_no"]),
            "vin": r["vin"],
            "date_key": int(date_map.get(str(r["invoice_date"])[:10], -1)),
            "vehicle_key": int(veh_map.get(r["vin"], -1)),
            "dealer_key": int(dlr_map.get(r["dealer_code"], -1)),
            "units_sold": int(r["units_sold"]),
            "gross_amount": float(r["gross_amount"]),
            "discount_amount": float(r["discount_amount"]),
            "net_sales_amount": float(r["net_sales_amount"]),
            "currency": r["currency"],
        }

    s1 = pd.read_parquet(os.path.join(silver_dir, "dealer_sales_day1.parquet"))
    state = {}
    for _, r in s1.iterrows():
        key = (r["invoice_id"], int(r["invoice_line_no"]))
        state[key] = to_fact_row(r)
    recon = {"day1_rows": len(state)}

    for day_lbl in ("day2", "day3"):
        cdc = pd.read_parquet(os.path.join(silver_dir, f"sales_cdc_{day_lbl}.parquet"))
        counts = {"INSERT": 0, "UPDATE": 0, "DELETE": 0}
        for _, r in cdc.iterrows():
            op = r["operation"]
            key = (r["invoice_id"], int(r["invoice_line_no"]))
            if op in ("INSERT", "UPDATE"):
                state[key] = to_fact_row(r)
                counts[op] += 1
            elif op == "DELETE":
                state.pop(key, None)
                counts["DELETE"] += 1
        recon[f"{day_lbl}_ops"] = counts
        recon[f"{day_lbl}_rows_after"] = len(state)

    fact_sales = pd.DataFrame(list(state.values()))
    return fact_sales, recon


def compute_kpis(fact_prod, fact_sales, dims):
    """Compute all 5 Manufacturing KPIs and 5 Sales KPIs."""
    # Manufacturing
    non_zero = fact_prod[fact_prod["units_produced"] > 0]
    total_units = int(fact_prod["units_produced"].sum())
    avg_mfg_hrs = round(float(non_zero["actual_hours"].sum() / non_zero["units_produced"].sum()), 2)
    fpy_pct = round(float(100.0 * fact_prod["first_pass_flag"].sum() / len(fact_prod)), 1)
    defects_per_100 = round(float(100.0 * fact_prod["defect_count"].sum() / total_units), 1)
    rework_per_veh = round(float(fact_prod["rework_hours"].sum() / total_units), 2)

    # Sales
    pos_sales = fact_sales[fact_sales["units_sold"] > 0]
    total_sold = int(fact_sales["units_sold"].sum())
    net_rev = round(float(fact_sales["net_sales_amount"].sum()), 2)
    asp = round(float(pos_sales["net_sales_amount"].sum() / pos_sales["units_sold"].sum()), 2)
    disc_rate = round(float(100.0 * fact_sales["discount_amount"].sum() / fact_sales["gross_amount"].sum()), 2)

    # Production-to-Sale Lead Time (distinct VIN, avoiding resold double-counting)
    dim_date_map = dict(zip(dims["Dim_Date"]["date_key"], dims["Dim_Date"]["full_date"]))
    prod_dates = fact_prod[["vehicle_key", "date_key"]].copy()
    prod_dates["comp_date"] = pd.to_datetime(prod_dates["date_key"].map(dim_date_map))

    first_sales = (
        pos_sales.assign(inv_date=pd.to_datetime(pos_sales["date_key"].map(dim_date_map)))
        .groupby("vehicle_key", as_index=False)["inv_date"]
        .min()
    )
    joined = first_sales.merge(prod_dates[["vehicle_key", "comp_date"]], on="vehicle_key", how="inner")
    joined["lead_days"] = (joined["inv_date"] - joined["comp_date"]).dt.days
    avg_lead_days = round(float(joined["lead_days"].mean()), 1)

    return {
        "manufacturing_kpis": {
            "production_volume_units": total_units,
            "avg_manufacturing_hours": avg_mfg_hrs,
            "first_pass_yield_pct": fpy_pct,
            "defects_per_100_vehicles": defects_per_100,
            "rework_hours_per_vehicle": rework_per_veh,
        },
        "sales_kpis_inr": {
            "total_vehicles_sold": total_sold,
            "net_revenue_inr": net_rev,
            "average_selling_price_inr": asp,
            "discount_rate_pct": disc_rate,
            "avg_prod_to_sale_lead_time_days": avg_lead_days,
        },
    }


def run_gold_layer(silver_dir, gold_dir):
    os.makedirs(gold_dir, exist_ok=True)
    print("\n=== RUNNING GOLD LAYER (5 DIMENSIONS + 2 FACTS + RECON + KPIS) ===")

    dims = build_dimensions(silver_dir)
    fact_prod, prod_recon = merge_fact_production(silver_dir, dims)
    fact_sales, sales_recon = merge_fact_sales(silver_dir, dims)
    kpis = compute_kpis(fact_prod, fact_sales, dims)

    # Save 5 Dimensions + 2 Facts (Parquet + CSV)
    tables = {**dims, "Fact_Production": fact_prod, "Fact_Sales": fact_sales}
    for name, df in tables.items():
        df.to_parquet(os.path.join(gold_dir, f"{name}.parquet"), index=False)
        df.to_csv(os.path.join(gold_dir, f"{name}.csv"), index=False)
        print(f"  [OK] {name}: {len(df)} rows")

    recon_report = {
        "production_reconciliation": prod_recon,
        "sales_reconciliation": {
            **sales_recon,
            "final_gross_amount_inr": float(fact_sales["gross_amount"].sum()),
            "final_discount_amount_inr": float(fact_sales["discount_amount"].sum()),
            "final_net_sales_amount_inr": float(fact_sales["net_sales_amount"].sum()),
        },
    }
    with open(os.path.join(gold_dir, "reconciliation_report.json"), "w", encoding="utf-8") as f:
        json.dump(recon_report, f, indent=2)
    with open(os.path.join(gold_dir, "kpi_summary.json"), "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)

    print("\n--- RECONCILIATION SUMMARY ---")
    print(f"  Fact_Production: Day1={prod_recon['day1_rows']} -> Day2={prod_recon['day2_rows_after']} -> Day3={prod_recon['day3_rows_after']}")
    print(f"  Fact_Sales:      Day1={sales_recon['day1_rows']} -> Day2={sales_recon['day2_rows_after']} -> Day3={sales_recon['day3_rows_after']}")
    print("\n--- CORE KPI SUMMARY ---")
    print(json.dumps(kpis, indent=2))
    return tables, recon_report, kpis


def main():
    parser = argparse.ArgumentParser(description="ABC Motors Gold Layer Star Schema & KPI Pipeline")
    parser.add_argument("--mode", choices=["local", "aws"], default="local", help="Save locally or also upload Gold tables to AWS S3")
    parser.add_argument("--bucket", default=None, help="S3 bucket name (for --mode aws)")
    parser.add_argument("--region", default=None, help="AWS region")
    args = parser.parse_args()

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    silver_dir = os.path.join(repo_root, "data", "silver")
    gold_dir = os.path.join(repo_root, "data", "gold")

    run_gold_layer(silver_dir, gold_dir)

    if args.mode == "aws":
        cfg = load_config()
        bucket_name = args.bucket or cfg["bucket_name"]
        region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
        try:
            s3 = get_s3_client(region_name)
            upload_folder_to_s3(s3, gold_dir, bucket_name, "gold")
        except NoCredentialsError:
            print("\n[ERROR] AWS credentials not found. Gold files were saved locally in data/gold/.")
        except ClientError as exc:
            print(f"\n[WARN] Could not upload Gold to S3 ({exc}). Update IAM policy using config/iam_full_lakehouse_policy.json.")


if __name__ == "__main__":
    main()
