import csv
import hashlib
import uuid
from datetime import datetime, timezone

from src.s3_helper import read_json_from_s3, write_json_to_s3

INGESTION_LOG_KEY = "metadata/ingestion_logs/ingestion_log.json"


def get_utc_timestamp():
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_batch_id(day_label):
    """Create a unique, readable batch ID such as DAY1_20261219T073000Z_4f9a1c."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short_id = uuid.uuid4().hex[:6]
    return f"{day_label.upper()}_{stamp}_{short_id}"


def calculate_sha256(file_path):
    """Compute SHA-256 checksum of a file to detect duplicate uploads reliably."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def inspect_csv_file(file_path):
    """
    Read a CSV file and return:
    - row_count: number of data rows (excluding header)
    - columns: list of column names
    - cdc_summary: dict of INSERT/UPDATE/DELETE counts if 'operation' column exists, else None
    """
    with open(file_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        rows = list(reader)

    cdc_summary = None
    if "operation" in columns:
        cdc_summary = {"INSERT": 0, "UPDATE": 0, "DELETE": 0}
        for row in rows:
            op = (row.get("operation") or "").strip().upper()
            if op in cdc_summary:
                cdc_summary[op] += 1
            elif op:
                cdc_summary[op] = cdc_summary.get(op, 0) + 1

    return {
        "row_count": len(rows),
        "columns": columns,
        "cdc_summary": cdc_summary,
    }


def load_ingestion_history(s3_client, bucket_name, log_key=INGESTION_LOG_KEY):
    """Load the cumulative ingestion log list from S3 (empty list if first run)."""
    history = read_json_from_s3(s3_client, bucket_name, log_key, default=[])
    return history if isinstance(history, list) else []


def save_ingestion_history(s3_client, bucket_name, history, log_key=INGESTION_LOG_KEY):
    """Save the cumulative ingestion log list back to S3."""
    write_json_to_s3(s3_client, bucket_name, log_key, history)


def is_file_already_ingested(history, day_label, filename, sha256_hash):
    """
    Return True if the exact same file (matching day, filename, and SHA-256 hash)
    was already uploaded with status='SUCCESS'.
    """
    for entry in history:
        if (
            entry.get("day") == day_label
            and entry.get("filename") == filename
            and entry.get("sha256") == sha256_hash
            and entry.get("status") == "SUCCESS"
        ):
            return True
    return False


def write_batch_manifest(s3_client, bucket_name, batch_id, manifest_data, manifest_prefix="metadata/batch_manifests"):
    """Write a per-batch JSON manifest into S3 metadata/batch_manifests/."""
    manifest_key = f"{manifest_prefix.rstrip('/')}/{batch_id}_manifest.json"
    write_json_to_s3(s3_client, bucket_name, manifest_key, manifest_data)
    return manifest_key
