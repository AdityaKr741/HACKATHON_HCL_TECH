# ABC Motors — AWS Bronze Data Ingestion (Member 1)

**Role:** Member 1 — AWS Cloud Infrastructure & Data Ingestion Engineer  
**Branch:** `SanjayKumar-aws-ingestion`

This repository contains a simple, beginner-friendly Python + Boto3 implementation for landing **Day 1 historical CSVs** and **Day 2 / Day 3 incremental CDC CSVs** into the **AWS S3 Bronze Layer**, complete with checksum-based duplicate prevention, batch manifests, ingestion logging, and automated `moto` mock S3 tests.

*(Note: Silver cleaning and Gold 5-dimension / 2-fact transformations belong to Member 2 and Member 3 and are intentionally kept out of this module.)*

---

## 1. Repository Structure

```text
HACKATHON_HCL_TECH/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   ├── config.json                        # S3 bucket, region, and Day 1-3 filenames (no keys!)
│   └── iam_bronze_ingestion_policy.json   # Least-privilege IAM policy for S3 Bronze & Metadata
├── data/                                  # Original datasets preserved untouched
│   ├── Car_Manufacturing_Data_Engineering_Usecase_V2.docx
│   ├── day1/                              # 7 historical CSVs
│   ├── day2/                              # 2 incremental CDC CSVs + README_Day2.txt
│   └── day3/                              # 2 incremental CDC CSVs + README_Day3.txt
├── documentation/
│   ├── dataset_inventory.md               # Inspected files, columns, types, row counts & DQ notes
│   ├── aws_architecture.md                # S3 + IAM architecture & folder layout
│   ├── ingestion_workflow.md              # Step-by-step Day 1 / Day 2 / Day 3 + duplicate check flow
│   └── member1_handover.md                # Handover guide for Member 2
├── src/
│   ├── s3_helper.py                       # Boto3 S3 connection, bucket creation, upload & JSON helpers
│   ├── metadata_logger.py                 # SHA-256 checksum, CSV/CDC inspection, logs & manifests
│   ├── ingestion_core.py                  # Shared Bronze ingestion & duplicate-skip logic
│   ├── ingest_day1.py                     # Day 1 historical ingestion CLI
│   ├── ingest_incremental.py              # Day 2 / Day 3 incremental CDC ingestion CLI
│   └── run_demo.py                        # End-to-end demo runner (Day 1 -> 2 -> 3 -> Rerun check)
└── tests/
    └── test_ingestion.py                  # 6 unit tests using moto mock S3
```

---

## 2. Setup Instructions

```bash
# 1. Clone and switch to Member 1 branch
git clone https://github.com/AdityaKr741/HACKATHON_HCL_TECH.git
cd HACKATHON_HCL_TECH
git checkout SanjayKumar-aws-ingestion

# 2. Install dependencies
pip install -r requirements.txt
```

---

## 3. Running Locally (Mock AWS S3 via `moto`)

Mock mode uses `moto` so the exact same `boto3` code runs offline without an AWS account or any AWS charges:

```bash
# Full end-to-end demonstration (Day 1 -> Day 2 -> Day 3 -> Rerun duplicate check -> S3 listing)
python -m src.run_demo --mode mock

# Or run each step individually:
python -m src.ingest_day1 --mode mock
python -m src.ingest_incremental --day day2 --mode mock
python -m src.ingest_incremental --day day3 --mode mock

# Run all 6 automated unit tests
python -m unittest discover -s tests -v
```

### Actual Sample Terminal Output (`python -m src.run_demo --mode mock`)

```text
[MODE] Running in LOCAL MOCK AWS (moto) mode - no AWS charges or account required.
=================================================================
ABC MOTORS - MEMBER 1 BRONZE INGESTION DEMO (bucket=abc-motors-data-lake)
=================================================================

--- Starting DAY1 Ingestion (batch_id=DAY1_20261219T074134Z_4bd371) ---
  [OK]    calendar.csv (75 rows) -> s3://abc-motors-data-lake/bronze/day1/calendar.csv
  [OK]    dealer_master.csv (3 rows) -> s3://abc-motors-data-lake/bronze/day1/dealer_master.csv
  [OK]    dealer_sales.csv (13 rows) -> s3://abc-motors-data-lake/bronze/day1/dealer_sales.csv
  [OK]    model_catalog.csv (4 rows) -> s3://abc-motors-data-lake/bronze/day1/model_catalog.csv
  [OK]    plant_master.csv (2 rows) -> s3://abc-motors-data-lake/bronze/day1/plant_master.csv
  [OK]    production_orders_cdc.csv (20 rows) -> s3://abc-motors-data-lake/bronze/day1/production_orders_cdc.csv
  [OK]    vehicle_master.csv (20 rows) -> s3://abc-motors-data-lake/bronze/day1/vehicle_master.csv
  [META]  Saved manifest -> s3://abc-motors-data-lake/metadata/batch_manifests/DAY1_20261219T074134Z_4bd371_manifest.json

--- Starting DAY2 Ingestion (batch_id=DAY2_20261219T074134Z_bcaaeb) ---
  [OK]    fact_production_day2_incremental.csv (3 rows | CDC={'INSERT': 2, 'UPDATE': 1, 'DELETE': 0}) -> s3://abc-motors-data-lake/bronze/day2/fact_production_day2_incremental.csv
  [OK]    fact_sales_day2_incremental.csv (4 rows | CDC={'INSERT': 2, 'UPDATE': 1, 'DELETE': 1}) -> s3://abc-motors-data-lake/bronze/day2/fact_sales_day2_incremental.csv
  [META]  Saved manifest -> s3://abc-motors-data-lake/metadata/batch_manifests/DAY2_20261219T074134Z_bcaaeb_manifest.json

--- Starting DAY3 Ingestion (batch_id=DAY3_20261219T074134Z_e806a1) ---
  [OK]    fact_production_day3_incremental.csv (3 rows | CDC={'INSERT': 0, 'UPDATE': 2, 'DELETE': 1}) -> s3://abc-motors-data-lake/bronze/day3/fact_production_day3_incremental.csv
  [OK]    fact_sales_day3_incremental.csv (4 rows | CDC={'INSERT': 2, 'UPDATE': 1, 'DELETE': 1}) -> s3://abc-motors-data-lake/bronze/day3/fact_sales_day3_incremental.csv
  [META]  Saved manifest -> s3://abc-motors-data-lake/metadata/batch_manifests/DAY3_20261219T074134Z_e806a1_manifest.json

--- Re-running DAY2 Ingestion to Verify Duplicate Protection ---

--- Starting DAY2 Ingestion (batch_id=DAY2_20261219T074134Z_ac3420) ---
  [SKIP]  fact_production_day2_incremental.csv already ingested with matching checksum -> skipped
  [SKIP]  fact_sales_day2_incremental.csv already ingested with matching checksum -> skipped
  [META]  Saved manifest -> s3://abc-motors-data-lake/metadata/batch_manifests/DAY2_20261219T074134Z_ac3420_manifest.json
```

---

## 4. Running Against Real AWS S3 (`--mode aws`)

**Important:** Never store AWS access keys in code or push them to GitHub.

1. Create an IAM user or role with the least-privilege policy in [config/iam_bronze_ingestion_policy.json](config/iam_bronze_ingestion_policy.json).
2. Configure credentials locally using **one** of these standard methods:
   - **AWS CLI:**
     ```bash
     aws configure
     # Enter your AWS Access Key ID, Secret Access Key, and Region (e.g., ap-south-1)
     ```
   - **OR Environment Variables (PowerShell):**
     ```powershell
     $env:AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY"
     $env:AWS_SECRET_ACCESS_KEY="YOUR_SECRET_KEY"
     $env:AWS_DEFAULT_REGION="ap-south-1"
     ```
3. Because S3 bucket names are globally unique across AWS, pick a unique bucket name (for example `abc-motors-data-lake-<your-initials>`) and run:
   ```bash
   python -m src.run_demo --mode aws --bucket abc-motors-data-lake-sanjay
   ```
   *(Or run Step-by-Step: `ingest_day1 --mode aws`, then `ingest_incremental --day day2 --mode aws`, then `--day day3 --mode aws`.)*

---

## 5. Live Hackathon Demonstration Walkthrough
1. Show [documentation/dataset_inventory.md](documentation/dataset_inventory.md) to confirm all Day 1–3 files and columns were inspected without modification.
2. Run `python -m src.run_demo --mode mock` (or `--mode aws` if live credentials are configured).
3. Walk the panel through the printed output:
   - Day 1 historical upload of 7 CSVs to `bronze/day1/`
   - Day 2 & Day 3 CDC counts (`INSERT` / `UPDATE` / `DELETE`) logged automatically
   - Day 2 rerun showing `SKIPPED_DUPLICATE` (no redundant uploads)
   - Final S3 tree (`bronze/`, `metadata/batch_manifests/`, `metadata/ingestion_logs/`, `quarantine/.keep`)
4. Run `python -m unittest discover -s tests -v` to show all 6 automated tests passing.

---

## 6. Documentation Index
- [Dataset Inventory](documentation/dataset_inventory.md)
- [AWS Architecture](documentation/aws_architecture.md)
- [Ingestion Workflow](documentation/ingestion_workflow.md)
- [Member 1 Handover for Member 2](documentation/member1_handover.md)
