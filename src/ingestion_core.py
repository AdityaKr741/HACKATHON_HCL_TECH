import os
from botocore.exceptions import BotoCoreError, ClientError

from src.metadata_logger import (
    calculate_sha256,
    generate_batch_id,
    get_utc_timestamp,
    inspect_csv_file,
    is_file_already_ingested,
    load_ingestion_history,
    save_ingestion_history,
    write_batch_manifest,
)
from src.s3_helper import ensure_bucket_and_folders, upload_file_to_s3


def ingest_files_to_bronze(
    s3_client,
    bucket_name,
    region_name,
    day_label,
    source_dir,
    filenames,
    bronze_prefix="bronze",
    manifest_prefix="metadata/batch_manifests",
    quarantine_prefix="quarantine",
    batch_id=None,
):
    """
    Validate local CSV files, skip duplicates already uploaded to S3,
    upload new files to s3://<bucket>/bronze/<day_label>/<filename>,
    and save ingestion logs + a batch manifest in S3 metadata/.
    """
    ensure_bucket_and_folders(
        s3_client,
        bucket_name=bucket_name,
        region_name=region_name,
        quarantine_prefix=quarantine_prefix,
    )

    batch_id = batch_id or generate_batch_id(day_label)
    history = load_ingestion_history(s3_client, bucket_name)
    batch_records = []

    print(f"\n--- Starting {day_label.upper()} Ingestion (batch_id={batch_id}) ---")

    for filename in filenames:
        local_path = os.path.join(source_dir, filename)
        s3_key = f"{bronze_prefix.rstrip('/')}/{day_label}/{filename}"
        upload_time = get_utc_timestamp()

        # Step 1: Validate that the local file exists and can be read
        if not os.path.isfile(local_path):
            record = {
                "batch_id": batch_id,
                "day": day_label,
                "filename": filename,
                "s3_key": s3_key,
                "upload_time_utc": upload_time,
                "status": "FAILED_MISSING_FILE",
                "error": f"Source file not found: {local_path}",
            }
            print(f"  [ERROR] {filename}: file not found at {local_path}")
            batch_records.append(record)
            history.append(record)
            continue

        try:
            csv_info = inspect_csv_file(local_path)
            sha256_hash = calculate_sha256(local_path)
        except OSError as exc:
            record = {
                "batch_id": batch_id,
                "day": day_label,
                "filename": filename,
                "s3_key": s3_key,
                "upload_time_utc": upload_time,
                "status": "FAILED_READ_ERROR",
                "error": str(exc),
            }
            print(f"  [ERROR] {filename}: could not read file ({exc})")
            batch_records.append(record)
            history.append(record)
            continue

        # Step 2: Prevent uploading the exact same file repeatedly on reruns
        if is_file_already_ingested(history, day_label, filename, sha256_hash):
            record = {
                "batch_id": batch_id,
                "day": day_label,
                "filename": filename,
                "s3_key": s3_key,
                "row_count": csv_info["row_count"],
                "cdc_operations": csv_info["cdc_summary"],
                "sha256": sha256_hash,
                "upload_time_utc": upload_time,
                "status": "SKIPPED_DUPLICATE",
            }
            print(f"  [SKIP]  {filename} already ingested with matching checksum -> skipped")
            batch_records.append(record)
            history.append(record)
            continue

        # Step 3: Upload file to S3 Bronze layer
        try:
            upload_file_to_s3(s3_client, local_path, bucket_name, s3_key)
            record = {
                "batch_id": batch_id,
                "day": day_label,
                "filename": filename,
                "s3_key": s3_key,
                "row_count": csv_info["row_count"],
                "columns": csv_info["columns"],
                "cdc_operations": csv_info["cdc_summary"],
                "sha256": sha256_hash,
                "upload_time_utc": upload_time,
                "status": "SUCCESS",
            }
            cdc_note = ""
            if csv_info["cdc_summary"]:
                cdc_note = f" | CDC={csv_info['cdc_summary']}"
            print(f"  [OK]    {filename} ({csv_info['row_count']} rows{cdc_note}) -> s3://{bucket_name}/{s3_key}")
        except (ClientError, BotoCoreError) as exc:
            record = {
                "batch_id": batch_id,
                "day": day_label,
                "filename": filename,
                "s3_key": s3_key,
                "row_count": csv_info["row_count"],
                "sha256": sha256_hash,
                "upload_time_utc": upload_time,
                "status": "FAILED_UPLOAD",
                "error": str(exc),
            }
            print(f"  [ERROR] {filename}: S3 upload failed ({exc})")

        batch_records.append(record)
        history.append(record)

    # Step 4: Save cumulative ingestion log & per-batch manifest to S3 metadata/
    save_ingestion_history(s3_client, bucket_name, history)

    has_failures = any(r["status"].startswith("FAILED") for r in batch_records)
    manifest = {
        "batch_id": batch_id,
        "day": day_label,
        "bucket_name": bucket_name,
        "created_at_utc": get_utc_timestamp(),
        "batch_status": "COMPLETED_WITH_ERRORS" if has_failures else "SUCCESS",
        "total_files_checked": len(batch_records),
        "uploaded_count": sum(1 for r in batch_records if r["status"] == "SUCCESS"),
        "skipped_duplicate_count": sum(1 for r in batch_records if r["status"] == "SKIPPED_DUPLICATE"),
        "failed_count": sum(1 for r in batch_records if r["status"].startswith("FAILED")),
        "files": batch_records,
    }
    manifest_key = write_batch_manifest(
        s3_client, bucket_name, batch_id, manifest, manifest_prefix=manifest_prefix
    )
    manifest["manifest_s3_key"] = manifest_key
    print(f"  [META]  Saved manifest -> s3://{bucket_name}/{manifest_key}")
    return manifest
