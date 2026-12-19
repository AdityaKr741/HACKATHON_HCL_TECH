import argparse
import os
import sys
from botocore.exceptions import NoCredentialsError
from moto import mock_aws

from src.ingestion_core import ingest_files_to_bronze
from src.s3_helper import get_s3_client, load_config


def run_day1_ingestion(s3_client, bucket_name, region_name, source_dir, filenames, batch_id=None):
    """Run Day 1 historical CSV ingestion into s3://<bucket>/bronze/day1/."""
    return ingest_files_to_bronze(
        s3_client=s3_client,
        bucket_name=bucket_name,
        region_name=region_name,
        day_label="day1",
        source_dir=source_dir,
        filenames=filenames,
        batch_id=batch_id,
    )


def main():
    parser = argparse.ArgumentParser(description="ABC Motors Day 1 Historical S3 Bronze Ingestion")
    parser.add_argument("--mode", choices=["mock", "aws"], default="mock", help="Run against local moto mock S3 or real AWS S3")
    parser.add_argument("--bucket", default=None, help="Override S3 bucket name from config/config.json")
    parser.add_argument("--region", default=None, help="Override AWS region (e.g. ap-south-1 or us-east-1)")
    parser.add_argument("--source-dir", default=None, help="Override path to Day 1 CSV folder")
    args = parser.parse_args()

    cfg = load_config()
    bucket_name = args.bucket or cfg["bucket_name"]
    region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    source_dir = args.source_dir or os.path.join(repo_root, "data", "day1")

    if args.mode == "mock":
        with mock_aws():
            s3_client = get_s3_client(region_name=region_name)
            run_day1_ingestion(s3_client, bucket_name, region_name, source_dir, cfg["day1_files"])
    else:
        try:
            s3_client = get_s3_client(region_name=region_name)
            run_day1_ingestion(s3_client, bucket_name, region_name, source_dir, cfg["day1_files"])
        except NoCredentialsError:
            print("\n[ERROR] AWS credentials were not found.")
            print("Set AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_DEFAULT_REGION in PowerShell, or run `aws configure`.")
            sys.exit(1)


if __name__ == "__main__":
    main()
