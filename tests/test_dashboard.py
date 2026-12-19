import os
import shutil
import tempfile
import unittest

from moto import mock_aws

from src.dashboard_builder import build_dashboard, build_dashboard_payload, render_dashboard_html
from src.gold_merge import run_gold_layer
from src.s3_helper import ensure_bucket_and_folders, get_s3_client
from src.silver_transform import run_silver_layer, upload_folder_to_s3


class TestDashboard(unittest.TestCase):
    def setUp(self):
        self.repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.template_path = os.path.join(self.repo_root, "dashboard", "template.html")
        self.tmp_dir = tempfile.mkdtemp()
        self.silver_dir = os.path.join(self.tmp_dir, "silver")
        self.quarantine_dir = os.path.join(self.tmp_dir, "quarantine")
        self.gold_dir = os.path.join(self.tmp_dir, "gold")

        run_silver_layer(os.path.join(self.repo_root, "data"), self.silver_dir, self.quarantine_dir)
        run_gold_layer(self.silver_dir, self.gold_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_payload_and_html_rendering(self):
        payload = build_dashboard_payload(self.gold_dir, self.quarantine_dir)
        self.assertEqual(len(payload["table_catalog"]), 7)
        self.assertEqual(len(payload["production"]), 19)
        self.assertEqual(len(payload["sales"]), 15)
        self.assertEqual(payload["quarantine_count"], 0)

        # Verify lead time avg matches KPI summary
        lead_vals = [r["lead_time_days"] for r in payload["sales"] if r["is_first_positive_sale"]]
        self.assertEqual(len(lead_vals), 15)
        self.assertAlmostEqual(sum(lead_vals) / len(lead_vals), 9.7, places=1)

        html = render_dashboard_html(payload, self.template_path)
        self.assertNotIn("__DASHBOARD_DATA__", html)
        self.assertIn("PL01", html)
        self.assertIn("DL01", html)
        self.assertIn("22059000", html)

    @mock_aws
    def test_build_dashboard_from_mock_s3(self):
        s3 = get_s3_client("ap-south-1")
        ensure_bucket_and_folders(s3, "abc-motors-coderiders03", "ap-south-1")
        upload_folder_to_s3(s3, self.gold_dir, "abc-motors-coderiders03", "gold")
        upload_folder_to_s3(s3, self.quarantine_dir, "abc-motors-coderiders03", "quarantine")

        out_html = os.path.join(self.tmp_dir, "index.html")
        path, payload = build_dashboard(
            mode="aws",
            bucket_name="abc-motors-coderiders03",
            region_name="ap-south-1",
            output_path=out_html,
        )
        self.assertTrue(os.path.isfile(path))
        self.assertIn("AWS S3 Live", payload["data_source"])
        self.assertEqual(len(payload["production"]), 19)
        self.assertEqual(len(payload["sales"]), 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
