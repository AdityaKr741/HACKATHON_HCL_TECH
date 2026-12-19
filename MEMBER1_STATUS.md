# Member 1 – AWS Cloud Infrastructure & Data Ingestion

**Status: COMPLETED**

## Work Completed
- Configured AWS S3 Bronze data lake.
- Implemented Day 1 historical data ingestion (7 CSV files).
- Implemented Day 2 incremental CDC ingestion (2 CSV files).
- Implemented Day 3 incremental CDC ingestion (2 CSV files).
- Added ingestion logs and batch manifests.
- Implemented SHA-256 checksum-based duplicate detection.
- Added failed-upload and missing-file handling.
- Successfully uploaded all 11 CSV files to AWS S3.
- Passed all 6 unit tests.

## AWS Configuration
- Bucket: `abc-motors-coderiders03`
- Region: `ap-south-1`
- Bronze: `s3://abc-motors-coderiders03/bronze/`
- Metadata: `s3://abc-motors-coderiders03/metadata/`

## Handover
Bronze data and ingestion metadata are available for Member 2 to begin Silver-layer transformations.
