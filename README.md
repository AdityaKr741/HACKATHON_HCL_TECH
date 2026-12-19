### 2. `README_MEMBER_2.md`

```markdown
# Member 2 – Silver and Gold Data Transformation

## Role
Data Engineering and ETL Developer

## Objective
To transform raw Bronze data into clean Silver datasets and structured Gold warehouse tables for business reporting and analytics.

## Responsibilities

### 1. Silver Layer Transformation
- Read raw datasets from the Bronze layer.
- Performed data cleaning and validation.
- Implemented VIN validation.
- Handled duplicate records.
- Processed CDC INSERT, UPDATE and DELETE operations.
- Separated invalid records into the Quarantine layer.
- Generated clean Parquet outputs.

### 2. Gold Layer Development

Designed a warehouse data model containing five dimension tables and two fact tables.

**Dimension Tables**
1. Dim_Date
2. Dim_Vehicle
3. Dim_Plant
4. Dim_Dealer
5. Dim_Defect

**Fact Tables**
1. Fact_Production
2. Fact_Sales

### 3. CDC Merge Processing
- Applied incremental data changes.
- Used business keys for production and sales records.
- Applied latest-timestamp deduplication.
- Handled DELETE operations.
- Maintained current data consistency.

### 4. KPI and Reconciliation

Implemented ten business KPI calculations:

1. Production Volume
2. Average Manufacturing Hours
3. First-Pass Yield
4. Defects per 100 Vehicles
5. Rework Hours per Vehicle
6. Vehicles Sold
7. Net Revenue
8. Average Selling Price
9. Discount Rate
10. Production-to-Sale Lead Time

Also generated reconciliation reports to validate production and sales records across daily batches.

## Important Project Files

- `src/silver_transform.py`
- `src/gold_merge.py`
- `sql/redshift_gold_schema.sql`
- Silver and Gold transformation-related files under `src/`
- Relevant tests under `tests/`

## Execution Commands

**Silver transformation**
```powershell
python -m src.silver_transform --mode aws --bucket abc-motors-coderiders03
