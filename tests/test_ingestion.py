import os
import unittest
from unittest.mock import patch

from botocore.exceptions import ClientError
from moto import mock_aws

from src.ingest_day1 import run_day1_ingestion
from src.ingest_incremental import run_incremental_ingestion
from src.metadata_logger import load_ingestion_history
from src.s3_helper import get_s3_client, list_s3_files, load_config


class TestBronzeIngestion(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.bucket = self.cfg["bucket_name"]
        self.region = self.cfg["aws_region"]
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_root = os.path.join(repo_root, "data")

    @mock_aws
    def test_day1_historical_ingestion(self):
        s3 = get_s3_client(self.region)
        manifest = run_day1_ingestion(
            s3,
            self.bucket,
            self.region,
            os.path.join(self.data_root, "day1"),
            self.cfg["day1_files"],
        )

        self.assertEqual(manifest["batch_status"], "SUCCESS")
        self.assertEqual(manifest["uploaded_count"], 7)
        self.assertEqual(manifest["failed_count"], 0)

        keys = [k for k, _ in list_s3_files(s3, self.bucket)]
        for fn in self.cfg["day1_files"]:
            self.assertIn(f"bronze/day1/{fn}", keys)
        self.assertIn("quarantine/.keep", keys)
        self.assertIn("metadata/ingestion_logs/ingestion_log.json", keys)
        self.assertIn(manifest["manifest_s3_key"], keys)

    @mock_aws
    def test_day2_incremental_ingestion(self):
        s3 = get_s3_client(self.region)
        manifest = run_incremental_ingestion(
            s3,
            self.bucket,
            self.region,
            "day2",
            os.path.join(self.data_root, "day2"),
            self.cfg["day2_files"],
        )

        self.assertEqual(manifest["batch_status"], "SUCCESS")
        self.assertEqual(manifest["uploaded_count"], 2)

        by_file = {f["filename"]: f for f in manifest["files"]}
        self.assertEqual(
            by_file["fact_production_day2_incremental.csv"]["cdc_operations"],
            {"INSERT": 2, "UPDATE": 1, "DELETE": 0},
        )
        self.assertEqual(
            by_file["fact_sales_day2_incremental.csv"]["cdc_operations"],
            {"INSERT": 2, "UPDATE": 1, "DELETE": 1},
        )

    @mock_aws
    def test_day3_incremental_ingestion(self):
        s3 = get_s3_client(self.region)
        manifest = run_incremental_ingestion(
            s3,
            self.bucket,
            self.region,
            "day3",
            os.path.join(self.data_root, "day3"),
            self.cfg["day3_files"],
        )

        self.assertEqual(manifest["batch_status"], "SUCCESS")
        self.assertEqual(manifest["uploaded_count"], 2)

        by_file = {f["filename"]: f for f in manifest["files"]}
        self.assertEqual(
            by_file["fact_production_day3_incremental.csv"]["cdc_operations"],
            {"INSERT": 0, "UPDATE": 2, "DELETE": 1},
        )
        self.assertEqual(
            by_file["fact_sales_day3_incremental.csv"]["cdc_operations"],
            {"INSERT": 2, "UPDATE": 1, "DELETE": 1},
        )

    @mock_aws
    def test_missing_input_files(self):
        s3 = get_s3_client(self.region)
        manifest = run_day1_ingestion(
            s3,
            self.bucket,
            self.region,
            os.path.join(self.data_root, "day1"),
            ["dealer_master.csv", "non_existent_file.csv"],
        )

        self.assertEqual(manifest["batch_status"], "COMPLETED_WITH_ERRORS")
        self.assertEqual(manifest["uploaded_count"], 1)
        self.assertEqual(manifest["failed_count"], 1)

        by_file = {f["filename"]: f for f in manifest["files"]}
        self.assertEqual(by_file["dealer_master.csv"]["status"], "SUCCESS")
        self.assertEqual(by_file["non_existent_file.csv"]["status"], "FAILED_MISSING_FILE")

    @mock_aws
    def test_duplicate_file_ingestion_skipped(self):
        s3 = get_s3_client(self.region)
        first = run_incremental_ingestion(
            s3,
            self.bucket,
            self.region,
            "day2",
            os.path.join(self.data_root, "day2"),
            self.cfg["day2_files"],
        )
        second = run_incremental_ingestion(
            s3,
            self.bucket,
            self.region,
            "day2",
            os.path.join(self.data_root, "day2"),
            self.cfg["day2_files"],
        )

        self.assertEqual(first["uploaded_count"], 2)
        self.assertEqual(second["uploaded_count"], 0)
        self.assertEqual(second["skipped_duplicate_count"], 2)
        self.assertNotEqual(first["manifest_s3_key"], second["manifest_s3_key"])

        history = load_ingestion_history(s3, self.bucket)
        self.assertEqual(len(history), 4)

    @mock_aws
    def test_failed_upload_handling(self):
        s3 = get_s3_client(self.region)
        access_denied = ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "Simulated IAM denial"}},
            "PutObject",
        )
        with patch("src.ingestion_core.upload_file_to_s3", side_effect=access_denied):
            manifest = run_incremental_ingestion(
                s3,
                self.bucket,
                self.region,
                "day2",
                os.path.join(self.data_root, "day2"),
                self.cfg["day2_files"],
            )

        self.assertEqual(manifest["batch_status"], "COMPLETED_WITH_ERRORS")
        self.assertEqual(manifest["uploaded_count"], 0)
        self.assertEqual(manifest["failed_count"], 2)
        for rec in manifest["files"]:
            self.assertEqual(rec["status"], "FAILED_UPLOAD")
            self.assertIn("AccessDenied", rec["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
