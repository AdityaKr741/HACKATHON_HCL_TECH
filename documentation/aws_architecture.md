# AWS Architecture — Member 1 (Infrastructure & Bronze Ingestion)

## 1. Scope of Member 1
Member 1 sets up the cloud storage structure, IAM permissions, and the Python + Boto3 ingestion pipeline that lands raw Day 1 historical files and Day 2 / Day 3 incremental CDC files into the **Amazon S3 Bronze Layer**. Silver cleaning and Gold modeling belong to Member 2 and Member 3.

---

## 2. AWS Services Used (Simple & Cost-Effective)

| AWS Service | Role in Member 1 | Why We Chose It |
| :--- | :--- | :--- |
| **Amazon S3** | Stores `bronze/`, `metadata/`, and `quarantine/` folders | Durable, cheap, serverless object storage—no idle compute charges. |
| **AWS IAM** | Restricts access to only the `abc-motors-data-lake` bucket | Follows least-privilege security; prevents accidental deletion or exposure. |
| **Python + Boto3** | Validates CSVs, checks duplicates, uploads to S3, writes logs | Standard AWS SDK; works identically in local `moto` mock testing and live AWS. |

*(Note: AWS Step Functions is intentionally omitted from the Bronze Python script to keep the implementation simple and easy to demonstrate; if needed in production, a Step Functions state machine or EventBridge rule can trigger `ingest_day1.py` / `ingest_incremental.py` on schedule.)*

---

## 3. S3 Data Lake Folder Structure

```text
s3://abc-motors-data-lake/
├── bronze/
│   ├── day1/
│   │   ├── calendar.csv
│   │   ├── dealer_master.csv
│   │   ├── dealer_sales.csv
│   │   ├── model_catalog.csv
│   │   ├── plant_master.csv
│   │   ├── production_orders_cdc.csv
│   │   └── vehicle_master.csv
│   ├── day2/
│   │   ├── fact_production_day2_incremental.csv
│   │   └── fact_sales_day2_incremental.csv
│   └── day3/
│       ├── fact_production_day3_incremental.csv
│       └── fact_sales_day3_incremental.csv
├── metadata/
│   ├── ingestion_logs/
│   │   └── ingestion_log.json
│   └── batch_manifests/
│       ├── DAY1_<timestamp>_<id>_manifest.json
│       ├── DAY2_<timestamp>_<id>_manifest.json
│       └── DAY3_<timestamp>_<id>_manifest.json
└── quarantine/
    └── .keep
```

---

## 4. IAM Least-Privilege Policy
See [config/iam_bronze_ingestion_policy.json](../config/iam_bronze_ingestion_policy.json).

- **Bucket-level permissions:** `s3:ListBucket`, `s3:GetBucketLocation`, `s3:CreateBucket` on `arn:aws:s3:::abc-motors-data-lake`.
- **Object-level permissions:** `s3:PutObject`, `s3:GetObject`, `s3:HeadObject` only inside `bronze/*`, `metadata/*`, and `quarantine/*`.
- **Security rule:** Never put AWS access keys or secret keys inside Python files, `config.json`, or Git commits. Always configure credentials via `aws configure`, environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`), or an attached IAM role.
