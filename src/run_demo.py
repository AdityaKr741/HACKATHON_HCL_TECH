import argparse
import json
import os
import sys
from botocore.exceptions import NoCredentialsError
from moto import mock_aws

from src.ingest_day1 import run_day1_ingestion
from src.ingest_incremental import run_incremental_ingestion
from src.metadata_logger import load_ingestion_history
from src.s3_helper import get_s3_client, list_s3_files, load_config, read_json_from_s3


def execute_full_demo(s3_client, cfg, bucket_name, region_name, repo_root):
    """Run Day 1, Day 2, Day 3, a duplicate rerun check, and display S3 contents."""
    data_root = os.path.join(repo_root, "data")

    print("=================================================================")
    print(f"ABC MOTORS - MEMBER 1 BRONZE INGESTION DEMO (bucket={bucket_name})")
    print("=================================================================")

    # 1. Historical Day 1 Load
    m1 = run_day1_ingestion(
        s3_client, bucket_name, region_name, os.path.join(data_root, "day1"), cfg["day1_files"]
    )

    # 2. Incremental Day 2 Load
    m2 = run_incremental_ingestion(
        s3_client, bucket_name, region_name, "day2", os.path.join(data_root, "day2"), cfg["day2_files"]
    )

    # 3. Incremental Day 3 Load
    m3 = run_incremental_ingestion(
        s3_client, bucket_name, region_name, "day3", os.path.join(data_root, "day3"), cfg["day3_files"]
    )

    # 4. Rerun Day 2 to demonstrate duplicate protection
    print("\n--- Re-running DAY2 Ingestion to Verify Duplicate Protection ---")
    m2_rerun = run_incremental_ingestion(
        s3_client, bucket_name, region_name, "day2", os.path.join(data_root, "day2"), cfg["day2_files"]
    )

    # 5. Show resulting S3 folder structure
    print(f"\n--- S3 Bucket Structure: s3://{bucket_name}/ ---")
    for key, size in list_s3_files(s3_client, bucket_name):
        print(f"  s3://{bucket_name}/{key}  ({size} bytes)")

    # 6. Show sample batch manifest and ingestion log summary
    print("\n--- Sample Batch Manifest (Day 2) ---")
    sample_manifest = read_json_from_s3(s3_client, bucket_name, m2["manifest_s3_key"])
    print(json.dumps(sample_manifest, indent=2))

    history = load_ingestion_history(s3_client, bucket_name)
    print(f"\n--- Ingestion Log Summary (Total Events Recorded: {len(history)}) ---")
    print(
        f"  Day1 uploaded={m1['uploaded_count']} | "
        f"Day2 uploaded={m2['uploaded_count']} | "
        f"Day3 uploaded={m3['uploaded_count']} | "
        f"Day2 Rerun skipped={m2_rerun['skipped_duplicate_count']}"
    )


def main():
    parser = argparse.ArgumentParser(description="ABC Motors End-to-End Member 1 Ingestion Demo")
    parser.add_argument(
        "--mode",
        choices=["mock", "aws"],
        default="mock",
        help="Use 'mock' for local moto S3 simulation or 'aws' for real AWS S3",
    )
    parser.add_argument("--bucket", default=None, help="Override S3 bucket name from config/config.json")
    parser.add_argument("--region", default=None, help="Override AWS region (e.g. ap-south-1 or us-east-1)")
    args = parser.parse_args()

    cfg = load_config()
    bucket_name = args.bucket or cfg["bucket_name"]
    region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    if args.mode == "mock":
        print("[MODE] Running in LOCAL MOCK AWS (moto) mode - no AWS charges or account required.")
        with mock_aws():
            s3_client = get_s3_client(region_name=region_name)
            execute_full_demo(s3_client, cfg, bucket_name, region_name, repo_root)
    else:
        print(f"[MODE] Running against REAL AWS S3 (region={region_name}) using configured AWS credentials.")
        try:
            s3_client = get_s3_client(region_name=region_name)
            execute_full_demo(s3_client, cfg, bucket_name, region_name, repo_root)
        except NoCredentialsError:
            print("\n[ERROR] AWS credentials were not found.")
            print("Set your IAM Access Key and Secret Key in PowerShell first, then re-run:")
            print('  $env:AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY_ID"')
            print('  $env:AWS_SECRET_ACCESS_KEY="YOUR_SECRET_ACCESS_KEY"')
            print(f'  $env:AWS_DEFAULT_REGION="{region_name}"')
            print("Or run `aws configure` if the AWS CLI is installed.")
            sys.exit(1)


if __name__ == "__main__":
    main()
