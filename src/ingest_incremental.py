import argparse
import os
import sys
from botocore.exceptions import NoCredentialsError
from moto import mock_aws

from src.ingestion_core import ingest_files_to_bronze
from src.s3_helper import get_s3_client, load_config


def run_incremental_ingestion(s3_client, bucket_name, region_name, day_label, source_dir, filenames, batch_id=None):
    """Run Day 2 or Day 3 incremental CDC CSV ingestion into s3://<bucket>/bronze/<day_label>/."""
    if day_label not in ("day2", "day3"):
        raise ValueError(f"Unsupported incremental day '{day_label}'. Expected 'day2' or 'day3'.")

    return ingest_files_to_bronze(
        s3_client=s3_client,
        bucket_name=bucket_name,
        region_name=region_name,
        day_label=day_label,
        source_dir=source_dir,
        filenames=filenames,
        batch_id=batch_id,
    )


def main():
    parser = argparse.ArgumentParser(description="ABC Motors Day 2 / Day 3 Incremental CDC S3 Ingestion")
    parser.add_argument("--day", choices=["day2", "day3"], required=True, help="Incremental batch day to ingest")
    parser.add_argument("--mode", choices=["mock", "aws"], default="mock", help="Run against local moto mock S3 or real AWS S3")
    parser.add_argument("--bucket", default=None, help="Override S3 bucket name from config/config.json")
    parser.add_argument("--region", default=None, help="Override AWS region (e.g. ap-south-1 or us-east-1)")
    parser.add_argument("--source-dir", default=None, help="Override path to incremental CSV folder")
    args = parser.parse_args()

    cfg = load_config()
    bucket_name = args.bucket or cfg["bucket_name"]
    region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    source_dir = args.source_dir or os.path.join(repo_root, "data", args.day)
    filenames = cfg[f"{args.day}_files"]

    if args.mode == "mock":
        with mock_aws():
            s3_client = get_s3_client(region_name=region_name)
            run_incremental_ingestion(s3_client, bucket_name, region_name, args.day, source_dir, filenames)
    else:
        try:
            s3_client = get_s3_client(region_name=region_name)
            run_incremental_ingestion(s3_client, bucket_name, region_name, args.day, source_dir, filenames)
        except NoCredentialsError:
            print("\n[ERROR] AWS credentials were not found.")
            print("Set AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_DEFAULT_REGION in PowerShell, or run `aws configure`.")
            sys.exit(1)


if __name__ == "__main__":
    main()
