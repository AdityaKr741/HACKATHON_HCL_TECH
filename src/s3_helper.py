import json
import os
import boto3
from botocore.exceptions import ClientError


def load_config(config_path=None):
    """Load bucket, region, and dataset filenames from config/config.json."""
    if config_path is None:
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        config_path = os.path.join(repo_root, "config", "config.json")
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_s3_client(region_name="ap-south-1"):
    """
    Create a Boto3 S3 client using standard AWS credentials
    (from `aws configure`, environment variables, or an IAM role).
    """
    return boto3.client("s3", region_name=region_name)


def ensure_bucket_and_folders(s3_client, bucket_name, region_name="ap-south-1", quarantine_prefix="quarantine"):
    """
    Create the S3 bucket if it does not already exist, and create a
    placeholder object inside quarantine/ so the folder structure is ready.
    """
    try:
        s3_client.head_bucket(Bucket=bucket_name)
    except ClientError as exc:
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        if error_code in ("404", "NoSuchBucket"):
            if region_name == "us-east-1":
                s3_client.create_bucket(Bucket=bucket_name)
            else:
                s3_client.create_bucket(
                    Bucket=bucket_name,
                    CreateBucketConfiguration={"LocationConstraint": region_name},
                )
        else:
            raise

    # Create a tiny .keep marker so the quarantine/ prefix is visible in S3
    keep_key = f"{quarantine_prefix.rstrip('/')}/.keep"
    if not file_exists_in_s3(s3_client, bucket_name, keep_key):
        s3_client.put_object(
            Bucket=bucket_name,
            Key=keep_key,
            Body=b"Reserved for Member 2 data quality quarantine files.\n",
        )


def file_exists_in_s3(s3_client, bucket_name, s3_key):
    """Return True if an object already exists at s3_key, else False."""
    try:
        s3_client.head_object(Bucket=bucket_name, Key=s3_key)
        return True
    except ClientError as exc:
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        if error_code in ("404", "NoSuchKey"):
            return False
        raise


def upload_file_to_s3(s3_client, local_path, bucket_name, s3_key):
    """Upload a local file to S3 and return True, or raise ClientError on failure."""
    s3_client.upload_file(local_path, bucket_name, s3_key)
    return True


def read_json_from_s3(s3_client, bucket_name, s3_key, default=None):
    """Read and parse a JSON object from S3, returning default if not found."""
    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=s3_key)
        content = response["Body"].read().decode("utf-8")
        return json.loads(content)
    except ClientError as exc:
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        if error_code in ("404", "NoSuchKey"):
            return default
        raise


def write_json_to_s3(s3_client, bucket_name, s3_key, data):
    """Serialize a Python dict/list to formatted JSON and store it in S3."""
    body = json.dumps(data, indent=2).encode("utf-8")
    s3_client.put_object(
        Bucket=bucket_name,
        Key=s3_key,
        Body=body,
        ContentType="application/json",
    )


def list_s3_files(s3_client, bucket_name, prefix=""):
    """List all objects under an S3 prefix as a list of (key, size_bytes) tuples."""
    results = []
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
        for obj in page.get("Contents", []):
            results.append((obj["Key"], obj["Size"]))
    return sorted(results)
