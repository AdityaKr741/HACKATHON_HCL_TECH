import argparse
import os
import sys

from botocore.exceptions import ClientError, NoCredentialsError

from src.dashboard_builder import build_dashboard
from src.s3_helper import get_s3_client, load_config


def deploy_to_private_s3(s3_client, html_path, bucket_name, s3_key, expires_hours=24):
    """Upload dashboard HTML privately to S3 and return a shareable HTTPS presigned URL."""
    s3_client.upload_file(
        html_path,
        bucket_name,
        s3_key,
        ExtraArgs={"ContentType": "text/html; charset=utf-8"},
    )
    url = s3_client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket_name, "Key": s3_key},
        ExpiresIn=int(expires_hours * 3600),
    )
    return f"s3://{bucket_name}/{s3_key}", url


def main():
    parser = argparse.ArgumentParser(description="Deploy ABC Motors BI Dashboard to Amazon S3")
    parser.add_argument(
        "--source",
        choices=["local", "aws"],
        default="aws",
        help="Build dashboard from live AWS S3 Gold data ('aws') or local data/gold/ ('local')",
    )
    parser.add_argument("--bucket", default=None, help="Target S3 bucket (default: config/config.json)")
    parser.add_argument("--region", default=None, help="AWS region (default: AWS_DEFAULT_REGION or config)")
    parser.add_argument(
        "--key",
        default="gold/dashboard/index.html",
        help="S3 object key (default: gold/dashboard/index.html to match existing IAM gold/* policy)",
    )
    parser.add_argument(
        "--expires-hours",
        type=float,
        default=24.0,
        help="Presigned HTTPS link lifetime in hours (max 168 / 7 days, default: 24)",
    )
    args = parser.parse_args()

    if args.expires_hours <= 0 or args.expires_hours > 168:
        print("[ERROR] --expires-hours must be between 0 and 168 (7 days).")
        sys.exit(1)

    cfg = load_config()
    bucket_name = args.bucket or cfg["bucket_name"]
    region_name = args.region or os.environ.get("AWS_DEFAULT_REGION") or cfg["aws_region"]

    try:
        html_path, _ = build_dashboard(mode=args.source, bucket_name=bucket_name, region_name=region_name)
        s3_client = get_s3_client(region_name)
        s3_uri, presigned_url = deploy_to_private_s3(
            s3_client, html_path, bucket_name, args.key, expires_hours=args.expires_hours
        )
        print("\n[DEPLOYED] Dashboard uploaded successfully!")
        print(f"  S3 Location : {s3_uri}")
        print(f"  Valid For   : {args.expires_hours:g} hours (private bucket stays secure)")
        print(f"\n  Shareable Live URL (open in any browser):\n  {presigned_url}\n")
    except NoCredentialsError:
        print("\n[ERROR] AWS credentials not found.")
        print("Set your IAM Access Key and Secret Key in PowerShell first:")
        print('  $env:AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY_ID"')
        print('  $env:AWS_SECRET_ACCESS_KEY="YOUR_SECRET_ACCESS_KEY"')
        print(f'  $env:AWS_DEFAULT_REGION="{region_name}"')
        sys.exit(1)
    except ClientError as exc:
        print(f"\n[ERROR] AWS S3 deployment failed: {exc}")
        print("Verify your IAM user allows s3:PutObject and s3:GetObject on the target key.")
        sys.exit(1)


if __name__ == "__main__":
    main()
