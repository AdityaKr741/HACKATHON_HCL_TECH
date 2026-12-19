# Member 1 – AWS Infrastructure & Bronze Data Ingestion

## Role
AWS Cloud Infrastructure and Data Ingestion Engineer

## Objective
To establish AWS S3 infrastructure and implement the Bronze layer for ingesting ABC Motors' initial and incremental CSV datasets.

## Responsibilities

### 1. AWS S3 Infrastructure
- Configured Amazon S3 bucket: `abc-motors-coderiders03`.
- Organized the data lake into Bronze, Silver, Gold, Quarantine and Metadata folders.
- Configured IAM permissions for controlled S3 access.

### 2. Initial Data Ingestion
- Implemented Day 1 CSV ingestion.
- Uploaded source datasets into the Bronze layer.
- Supported vehicle, dealer, plant, production, sales, model and calendar data.

### 3. Incremental Data Ingestion
- Implemented Day 2 and Day 3 incremental ingestion.
- Supported CDC operations: INSERT, UPDATE and DELETE.
- Maintained batch manifests and ingestion metadata.

### 4. Error Handling and Logging
- Implemented S3 helper utilities.
- Added ingestion logging and metadata tracking.
- Supported quarantine handling for invalid records.

## Important Project Files

- `src/s3_helper.py`
- `metadata_logger.py`
- `ingestion_core.py`
- `ingest_day1.py`
- `ingest_incremental.py`
- `run_demo.py`
- `config/config.json`
- `config/iam_bronze_ingestion_policy.json`

## Execution Commands

**Day 1 ingestion**
```powershell
python -m src.ingest_day1 --mode aws --bucket abc-motors-coderiders03

## 6. Documentation Index
- [Dataset Inventory](documentation/dataset_inventory.md)
- [AWS Architecture](documentation/aws_architecture.md)
- [Ingestion Workflow](documentation/ingestion_workflow.md)
- [Member 1 Handover for Member 2](documentation/member1_handover.md)
