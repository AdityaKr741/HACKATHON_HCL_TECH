import os
import shutil
import tempfile
import unittest

import pandas as pd
from moto import mock_aws

from src.gold_merge import run_gold_layer
from src.s3_helper import ensure_bucket_and_folders, get_s3_client, list_s3_files
from src.silver_transform import run_silver_layer, upload_folder_to_s3


class TestSilverAndGold(unittest.TestCase):
    def setUp(self):
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.bronze_src = os.path.join(repo_root, "data")
        self.tmp_dir = tempfile.mkdtemp()
        self.silver_dir = os.path.join(self.tmp_dir, "silver")
        self.quarantine_dir = os.path.join(self.tmp_dir, "quarantine")
        self.gold_dir = os.path.join(self.tmp_dir, "gold")

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_silver_and_gold_end_to_end(self):
        q_count = run_silver_layer(self.bronze_src, self.silver_dir, self.quarantine_dir)
        self.assertEqual(q_count, 0)

        tables, recon, kpis = run_gold_layer(self.silver_dir, self.gold_dir)

        # Strictly 5 Dimensions + 2 Facts
        self.assertEqual(
            set(tables.keys()),
            {"Dim_Date", "Dim_Vehicle", "Dim_Plant", "Dim_Dealer", "Dim_Defect", "Fact_Production", "Fact_Sales"},
        )

        # Exact Day 1 -> Day 2 -> Day 3 row reconciliation
        self.assertEqual(recon["production_reconciliation"]["day1_rows"], 18)
        self.assertEqual(recon["production_reconciliation"]["day2_rows_after"], 20)
        self.assertEqual(recon["production_reconciliation"]["day3_rows_after"], 19)

        self.assertEqual(recon["sales_reconciliation"]["day1_rows"], 13)
        self.assertEqual(recon["sales_reconciliation"]["day2_rows_after"], 14)
        self.assertEqual(recon["sales_reconciliation"]["day3_rows_after"], 15)

        # Exact Day 3 KPIs
        mfg = kpis["manufacturing_kpis"]
        self.assertEqual(mfg["production_volume_units"], 19)
        self.assertEqual(mfg["avg_manufacturing_hours"], 17.13)
        self.assertEqual(mfg["first_pass_yield_pct"], 84.2)
        self.assertEqual(mfg["defects_per_100_vehicles"], 26.3)
        self.assertEqual(mfg["rework_hours_per_vehicle"], 0.39)

        sales = kpis["sales_kpis_inr"]
        self.assertEqual(sales["total_vehicles_sold"], 15)
        self.assertEqual(sales["net_revenue_inr"], 22059000.0)
        self.assertEqual(sales["average_selling_price_inr"], 1470600.0)
        self.assertEqual(sales["discount_rate_pct"], 3.04)
        self.assertEqual(sales["avg_prod_to_sale_lead_time_days"], 9.7)

    def test_quarantine_catches_bad_vin_and_bad_sales_math(self):
        bad_bronze = os.path.join(self.tmp_dir, "bronze_bad")
        for d in ("day1", "day2", "day3"):
            shutil.copytree(os.path.join(self.bronze_src, d), os.path.join(bad_bronze, d))

        # Inject 1 bad VIN in vehicle_master.csv
        vm_path = os.path.join(bad_bronze, "day1", "vehicle_master.csv")
        with open(vm_path, "a", encoding="utf-8") as f:
            f.write("BAD_VIN_123,SED01,Plus,1.5L I4,Petrol,2026\n")

        # Inject 1 net mismatch in dealer_sales.csv
        ds_path = os.path.join(bad_bronze, "day1", "dealer_sales.csv")
        with open(ds_path, "a", encoding="utf-8") as f:
            f.write("INV99999,1,SYNTHCAR000000001,DL01,2026-10-15,1,1000000,50000,999999,INR\n")

        q_count = run_silver_layer(bad_bronze, self.silver_dir, self.quarantine_dir)
        self.assertEqual(q_count, 2)

        q_df = pd.read_csv(os.path.join(self.quarantine_dir, "quarantine_records.csv"))
        self.assertEqual(set(q_df["error_reason"]), {"INVALID_VIN", "NET_AMOUNT_MISMATCH"})

    @mock_aws
    def test_upload_silver_and_gold_to_s3(self):
        run_silver_layer(self.bronze_src, self.silver_dir, self.quarantine_dir)
        run_gold_layer(self.silver_dir, self.gold_dir)

        s3 = get_s3_client("ap-south-1")
        ensure_bucket_and_folders(s3, "abc-motors-coderiders03", "ap-south-1")
        upload_folder_to_s3(s3, self.silver_dir, "abc-motors-coderiders03", "silver")
        upload_folder_to_s3(s3, self.gold_dir, "abc-motors-coderiders03", "gold")

        keys = [k for k, _ in list_s3_files(s3, "abc-motors-coderiders03")]
        self.assertIn("silver/vehicle_master.parquet", keys)
        self.assertIn("gold/Fact_Production.parquet", keys)
        self.assertIn("gold/Fact_Sales.parquet", keys)
        self.assertIn("gold/Dim_Defect.parquet", keys)
        self.assertIn("gold/kpi_summary.json", keys)


if __name__ == "__main__":
    unittest.main(verbosity=2)
