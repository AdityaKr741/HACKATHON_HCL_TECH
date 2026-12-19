# Bronze Ingestion Workflow — Step-by-Step

## 1. How the Python Ingestion Pipeline Works
Both **Day 1 Historical Load** (`src/ingest_day1.py`) and **Day 2 / Day 3 Incremental Loads** (`src/ingest_incremental.py`) call the shared `ingest_files_to_bronze()` function in `src/ingestion_core.py`:

```text
Local CSV Files (data/day1, day2, day3)
   │
   ▼
[1] Validate File Exists & Read CSV
   ├── Missing / Unreadable ──▶ Log FAILED_MISSING_FILE / FAILED_READ_ERROR
   │
   ▼
[2] Compute SHA-256 Checksum & Check S3 Ingestion History
   ├── Already Uploaded (same day + filename + sha256) ──▶ Log SKIPPED_DUPLICATE (Do not re-upload)
   │
   ▼
[3] Upload Untouched File to S3 Bronze (bronze/day1/, day2/, day3/)
   ├── S3 ClientError / Permission Error ──▶ Log FAILED_UPLOAD
   │
   ▼
[4] Save Metadata in S3
   ├── Update metadata/ingestion_logs/ingestion_log.json
   └── Write metadata/batch_manifests/<batch_id>_manifest.json
```

---

## 2. Day 1 — Historical Load
- Reads all **7 CSV files** from `data/day1/`.
- Uploads each file untouched to `s3://<bucket>/bronze/day1/<filename>`.
- Records filename, S3 key, row count, column list, SHA-256 checksum, UTC timestamp, `batch_id`, and `status`.

## 3. Day 2 & Day 3 — Incremental / CDC Load
- Reads the incremental CSV files from `data/day2/` (`DAY2`) and `data/day3/` (`DAY3`).
- Inspects the `operation` column to log exact CDC counts:
  - **Day 2 Production (`fact_production_day2_incremental.csv`):** `INSERT=2, UPDATE=1, DELETE=0`
  - **Day 2 Sales (`fact_sales_day2_incremental.csv`):** `INSERT=2, UPDATE=1, DELETE=1`
  - **Day 3 Production (`fact_production_day3_incremental.csv`):** `INSERT=0, UPDATE=2, DELETE=1`
  - **Day 3 Sales (`fact_sales_day3_incremental.csv`):** `INSERT=2, UPDATE=1, DELETE=1`
- Uploads each day into its own partition folder (`bronze/day2/` and `bronze/day3/`) without modifying raw data.

## 4. Duplicate Prevention (Safe Re-Runs)
- Every successful upload records `(day, filename, sha256, status="SUCCESS")` in `s3://<bucket>/metadata/ingestion_logs/ingestion_log.json`.
- If the script is run again for the same day with unchanged files, `is_file_already_ingested()` detects the matching record and logs `SKIPPED_DUPLICATE` instead of uploading the file again.
- Each run generates a unique `batch_id` (`DAY2_YYYYMMDDTHHMMSSZ_<6-hex>`) so prior batch manifests are never overwritten.
