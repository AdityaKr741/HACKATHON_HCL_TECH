# Member 1 Handover Document — For Member 2 (Silver & Gold ETL)

This handover summarizes everything Member 1 landed in the AWS S3 Bronze layer so Member 2 can start Silver transformations and data quality checks directly.

---

## 1. S3 Bucket & Folder Locations

- **Bucket Name:** `abc-motors-data-lake` *(configurable in `config/config.json`)*
- **AWS Region:** `ap-south-1`
- **Prefixes:**
  - `s3://abc-motors-data-lake/bronze/day1/` — Initial historical CSVs (7 files)
  - `s3://abc-motors-data-lake/bronze/day2/` — Day 2 CDC incremental CSVs (2 files)
  - `s3://abc-motors-data-lake/bronze/day3/` — Day 3 CDC incremental CSVs (2 files)
  - `s3://abc-motors-data-lake/metadata/ingestion_logs/ingestion_log.json` — Cumulative file upload audit log
  - `s3://abc-motors-data-lake/metadata/batch_manifests/<batch_id>_manifest.json` — Per-batch JSON manifest
  - `s3://abc-motors-data-lake/quarantine/` — Reserved prefix (`.keep` placeholder created) for Member 2 DQ-rejected rows

---

## 2. Bronze File Inventory & Schemas (Zero Transformations Applied)

| S3 Key | Rows | Key / Merge Columns | Notes for Member 2 |
| :--- | ---: | :--- | :--- |
| `bronze/day1/calendar.csv` | 75 | `date_key` (`YYYYMMDD`) | Covers `2026-10-01` to `2026-12-14` (`Dim_Date`). |
| `bronze/day1/dealer_master.csv` | 3 | `dealer_code` (`DL01`–`DL03`) | Maps to `Dim_Dealer`. |
| `bronze/day1/model_catalog.csv` | 4 | `model_code` (`SED01`, `SUV02`, `EV003`, `SUV04`) | Join with `vehicle_master.csv` for `model_name` & `body_type` in `Dim_Vehicle`. |
| `bronze/day1/plant_master.csv` | 2 | `plant_code` (`PL01`, `PL02`) | Has `daily_capacity_units` (`250`, `220`) -> `Dim_Plant`. |
| `bronze/day1/vehicle_master.csv` | 20 | `vin` (`SYNTHCAR000000001`–`020`) | 17-char VINs -> `Dim_Vehicle`. |
| `bronze/day1/production_orders_cdc.csv` | 20 | `production_order_id`, `vin` | **18 `Completed`, 2 `In Progress`** (`PO00019`, `PO00020` have null `actual_completion` and `actual_hours`). Filter to `Completed` for Day 1 Gold. |
| `bronze/day1/dealer_sales.csv` | 13 | `invoice_id`, `invoice_line_no` | Uses `quantity` and `gross_sales_amount`; currency = `INR`. |
| `bronze/day2/fact_production_day2_incremental.csv` | 3 | `production_order_id`, `vin` | `DAY2` (`2026-12-16`): 2 `INSERT`, 1 `UPDATE`, 0 `DELETE`. Adds `rework_hours`, `defect_count`, `primary_defect_code` (`NONE`/`PAINT`), `first_pass_flag`. |
| `bronze/day2/fact_sales_day2_incremental.csv` | 4 | `invoice_id`, `invoice_line_no` | `DAY2` (`2026-12-16`): 2 `INSERT`, 1 `UPDATE`, 1 `DELETE` (`INV00008`). Uses `units_sold` and `gross_amount`. |
| `bronze/day3/fact_production_day3_incremental.csv` | 3 | `production_order_id`, `vin` | `DAY3` (`2026-12-17`): 0 `INSERT`, 2 `UPDATE`, 1 `DELETE` (`PO00018`). |
| `bronze/day3/fact_sales_day3_incremental.csv` | 4 | `invoice_id`, `invoice_line_no` | `DAY3` (`2026-12-17`): 2 `INSERT`, 1 `UPDATE`, 1 `DELETE` (`INV00010`). |

---

## 3. Important Handover Notes for Member 2
1. **Batch IDs & Metadata:** Read `metadata/batch_manifests/<batch_id>_manifest.json` to see which files landed in a batch, their SHA-256 checksums, row counts, and CDC operation counts.
2. **CDC Handling:**
   - Sort incremental rows by `change_timestamp DESC` per merge key (`(production_order_id, vin)` and `(invoice_id, invoice_line_no)`) before applying Silver/Gold `MERGE`.
   - `operation = 'DELETE'` rows contain prior values for audit—remove or soft-delete the matching Gold fact row.
   - Map `primary_defect_code = 'NONE'` to the `'No Defect'` member in `Dim_Defect`.
3. **Column Alignment:** Normalize Day 1 `dealer_sales.csv` (`quantity` -> `units_sold`, `gross_sales_amount` -> `gross_amount`) to match Day 2/3 sales files in Silver.
4. **No Separate Quality JSON / Defect Master:** All defect attributes present in the dataset come from `fact_production_day2/3_incremental.csv` (`NONE`, `PAINT`).
