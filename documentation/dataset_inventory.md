# Dataset Inventory — ABC Motors Cloud Data Engineering

This document records the **exact filenames, schemas, record counts, CDC operations, and data quality observations** found by inspecting the original source files in `data/day1/`, `data/day2/`, and `data/day3/`. All original files are preserved untouched.

---

## 1. Folder & File Summary

| Batch | Folder Path | Filename | Size (Bytes) | Data Rows (Excl. Header) | Format |
| :--- | :--- | :--- | ---: | ---: | :--- |
| Day 1 | `data/day1/` | `calendar.csv` | 3,414 | 75 | CSV |
| Day 1 | `data/day1/` | `dealer_master.csv` | 188 | 3 | CSV |
| Day 1 | `data/day1/` | `dealer_sales.csv` | 1,141 | 13 | CSV |
| Day 1 | `data/day1/` | `model_catalog.csv` | 202 | 4 | CSV |
| Day 1 | `data/day1/` | `plant_master.csv` | 162 | 2 | CSV |
| Day 1 | `data/day1/` | `production_orders_cdc.csv` | 2,748 | 20 | CSV |
| Day 1 | `data/day1/` | `vehicle_master.csv` | 1,143 | 20 | CSV |
| Day 2 | `data/day2/` | `fact_production_day2_incremental.csv` | 463 | 3 | CSV (CDC) |
| Day 2 | `data/day2/` | `fact_sales_day2_incremental.csv` | 601 | 4 | CSV (CDC) |
| Day 2 | `data/day2/` | `README_Day2.txt` | 1,285 | — | Text notes |
| Day 3 | `data/day3/` | `fact_production_day3_incremental.csv` | 463 | 3 | CSV (CDC) |
| Day 3 | `data/day3/` | `fact_sales_day3_incremental.csv` | 595 | 4 | CSV (CDC) |
| Day 3 | `data/day3/` | `README_Day3.txt` | 1,336 | — | Text notes |

*(Also included in `data/`: `Car_Manufacturing_Data_Engineering_Usecase_V2.docx`, the official use case specification.)*

---

## 2. Day 1 — Historical / Initial Load Files (`data/day1/`)

### 2.1 `calendar.csv` (75 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `date_key` | integer (`YYYYMMDD`) | 0 | `20261001` |
| `full_date` | date (`YYYY-MM-DD`) | 0 | `2026-10-01` |
| `day` | integer | 0 | `1` |
| `month` | integer | 0 | `10` |
| `quarter` | integer | 0 | `4` |
| `year` | integer | 0 | `2026` |
| `week` | integer | 0 | `40` |
| `day_name` | string | 0 | `Thursday` |

- **Date Range:** `2026-10-01` through `2026-12-14` (75 consecutive days).

### 2.2 `dealer_master.csv` (3 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `dealer_code` | string | 0 | `DL01` |
| `dealer_name` | string | 0 | `Metro Auto Chennai` |
| `region` | string | 0 | `South` |
| `city` | string | 0 | `Chennai` |
| `state` | string | 0 | `Tamil Nadu` |

- **Values:** `DL01` (South / Chennai), `DL02` (West / Pune), `DL03` (North / New Delhi).

### 2.3 `model_catalog.csv` (4 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `model_code` | string | 0 | `SED01` |
| `model_name` | string | 0 | `Aster` |
| `body_type` | string | 0 | `Sedan` |
| `engine_type` | string | 0 | `1.5L I4` |
| `fuel_type` | string | 0 | `Petrol` |

- **Values:** `SED01` (`Aster`), `SUV02` (`Terra`), `EV003` (`Volt`), `SUV04` (`Nova`).

### 2.4 `plant_master.csv` (2 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `plant_code` | string | 0 | `PL01` |
| `plant_name` | string | 0 | `Chennai Assembly` |
| `city` | string | 0 | `Chennai` |
| `state` | string | 0 | `Tamil Nadu` |
| `country` | string | 0 | `India` |
| `daily_capacity_units` | integer | 0 | `250` |

- **Values:** `PL01` (Chennai Assembly, capacity 250) and `PL02` (Pune Assembly, capacity 220).

### 2.5 `vehicle_master.csv` (20 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `vin` | string (17 chars) | 0 | `SYNTHCAR000000001` |
| `model_code` | string | 0 | `SED01` |
| `variant` | string | 0 | `Plus` |
| `engine_type` | string | 0 | `1.5L I4` |
| `fuel_type` | string | 0 | `Petrol` |
| `model_year` | integer | 0 | `2026` |

- **VINs:** `SYNTHCAR000000001` through `SYNTHCAR000000020` (all 17 characters).

### 2.6 `production_orders_cdc.csv` (20 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `production_order_id` | string | 0 | `PO00001` |
| `vin` | string (17 chars) | 0 | `SYNTHCAR000000001` |
| `plant_code` | string | 0 | `PL02` |
| `planned_start` | timestamp (ISO-8601) | 0 | `2026-10-01T08:00:00` |
| `planned_completion` | timestamp (ISO-8601) | 0 | `2026-10-03T17:00:00` |
| `actual_start` | timestamp (ISO-8601) | 0 | `2026-10-01T09:00:00` |
| `actual_completion` | timestamp (ISO-8601) | **2** | `2026-10-03T16:00:00` |
| `status` | string | 0 | `Completed` |
| `units_produced` | integer | 0 | `1` |
| `standard_hours` | integer | 0 | `16` |
| `actual_hours` | float | **2** | `15.3` |

- **Important Observation:** 18 rows have `status = Completed` (`units_produced = 1`), and 2 rows (`PO00019`, `PO00020`) have `status = In Progress` (`units_produced = 0`, blank `actual_completion` and `actual_hours`). Note that despite `_cdc` in the filename, this file has **no `operation`, `batch_id`, or `change_timestamp` column**.

### 2.7 `dealer_sales.csv` (13 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `invoice_id` | string | 0 | `INV00001` |
| `invoice_line_no` | integer | 0 | `1` |
| `vin` | string (17 chars) | 0 | `SYNTHCAR000000001` |
| `dealer_code` | string | 0 | `DL02` |
| `invoice_date` | date (`YYYY-MM-DD`) | 0 | `2026-10-09` |
| `quantity` | integer | 0 | `1` |
| `gross_sales_amount` | integer/float | 0 | `1350000` |
| `discount_amount` | float | 0 | `40500.0` |
| `net_sales_amount` | float | 0 | `1309500.0` |
| `currency` | string | 0 | `INR` |

---

## 3. Day 2 & Day 3 — Incremental / CDC Files (`data/day2/`, `data/day3/`)

Both Day 2 (processing date `2026-12-16`) and Day 3 (processing date `2026-12-17`) use explicit CDC metadata columns:
- `batch_id`: `'DAY2'` or `'DAY3'`
- `change_timestamp`: ISO-8601 timestamp
- `operation`: `'INSERT'`, `'UPDATE'`, or `'DELETE'`

### 3.1 `fact_production_day2_incremental.csv` (3 rows) & `fact_production_day3_incremental.csv` (3 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `batch_id` | string | 0 | `DAY2` / `DAY3` |
| `change_timestamp` | timestamp (ISO-8601) | 0 | `2026-12-16T09:00:00` |
| `operation` | string (`INSERT`/`UPDATE`/`DELETE`) | 0 | `INSERT` |
| `production_order_id` | string | 0 | `PO00019` |
| `vin` | string (17 chars) | 0 | `SYNTHCAR000000019` |
| `plant_code` | string | 0 | `PL02` |
| `completion_date` | date (`YYYY-MM-DD`) | 0 | `2026-10-22` |
| `units_produced` | integer | 0 | `1` |
| `actual_hours` | float | 0 | `18.2` |
| `rework_hours` | float | 0 | `0` |
| `defect_count` | integer | 0 | `0` |
| `primary_defect_code` | string (`NONE`, `PAINT`) | 0 | `NONE` |
| `first_pass_flag` | integer (`0` or `1`) | 0 | `1` |

- **Day 2 CDC Counts:** `INSERT = 2` (`PO00019`, `PO00020`), `UPDATE = 1` (`PO00006`), `DELETE = 0`.
- **Day 3 CDC Counts:** `INSERT = 0`, `UPDATE = 2` (`PO00020`, `PO00012`), `DELETE = 1` (`PO00018`).

### 3.2 `fact_sales_day2_incremental.csv` (4 rows) & `fact_sales_day3_incremental.csv` (4 rows)
| Column | Observed Type | Nulls | Sample Value |
| :--- | :--- | ---: | :--- |
| `batch_id` | string | 0 | `DAY2` / `DAY3` |
| `change_timestamp` | timestamp (ISO-8601) | 0 | `2026-12-16T09:05:00` |
| `operation` | string (`INSERT`/`UPDATE`/`DELETE`) | 0 | `INSERT` |
| `invoice_id` | string | 0 | `INV00014` |
| `invoice_line_no` | integer | 0 | `1` |
| `vin` | string (17 chars) | 0 | `SYNTHCAR000000014` |
| `dealer_code` | string | 0 | `DL01` |
| `invoice_date` | date (`YYYY-MM-DD`) | 0 | `2026-11-01` |
| `units_sold` | integer | 0 | `1` |
| `gross_amount` | float/integer | 0 | `1400000` |
| `discount_amount` | float | 0 | `42000.0` |
| `net_sales_amount` | float | 0 | `1358000.0` |
| `currency` | string | 0 | `INR` |

- **Day 2 CDC Counts:** `INSERT = 2` (`INV00014`, `INV00015`), `UPDATE = 1` (`INV00005`), `DELETE = 1` (`INV00008`).
- **Day 3 CDC Counts:** `INSERT = 2` (`INV00016`, `INV00017`), `UPDATE = 1` (`INV00014`), `DELETE = 1` (`INV00010`).

---

## 4. Data Quality & Schema Observations (Important for Silver/Gold)

1. **No Quality Inspection JSON or Defect Master CSV in Provided Folders:** Although `Car_Manufacturing_Data_Engineering_Usecase_V2.docx` mentions a Quality Inspection JSON feed, the actual provided `data/day1/`, `data/day2/`, and `data/day3/` folders contain only CSV and README `.txt` files. Defect fields (`rework_hours`, `defect_count`, `primary_defect_code`, `first_pass_flag`) appear directly in Day 2 and Day 3 incremental production CSVs with values `'NONE'` and `'PAINT'`.
2. **Column Name Differences Between Day 1 and Day 2/3:**
   - Day 1 `dealer_sales.csv` uses `quantity` and `gross_sales_amount`, whereas Day 2/3 sales files use `units_sold` and `gross_amount`.
   - Day 1 `production_orders_cdc.csv` has `actual_completion` (timestamp) and `status`, whereas Day 2/3 production files have `completion_date` (date) and CDC columns (`batch_id`, `change_timestamp`, `operation`).
3. **In-Progress Nulls in Day 1 Production:** `PO00019` and `PO00020` have null `actual_completion` and `actual_hours` on Day 1 because `status = 'In Progress'` (`units_produced = 0`). They complete on Day 2 (`INSERT`).
4. **Mixed Numeric Formatting in Sales Files:** `gross_amount` / `gross_sales_amount` and `discount_amount` / `net_sales_amount` mix integer strings (`1400000`) and decimal strings (`1350000.0`, `52000`, `40500.0`).
5. **Calendar Range vs. CDC Processing Timestamp:** `calendar.csv` covers `2026-10-01` to `2026-12-14`. All transaction dates (`completion_date`, `invoice_date`) fall within this range, while `change_timestamp` values in Day 2 (`2026-12-16`) and Day 3 (`2026-12-17`) are batch processing timestamps after `2026-12-14`.
6. **Day 3 README Sales Count Note:** `README_Day3.txt` states *"after Day 3 it has 19 production and 14 sales"*, whereas applying Day 3's actual rows (`2 INSERT`, `1 UPDATE`, `1 DELETE`) on top of Day 2 (`14` sales) yields `14 + 2 - 1 = 15` active sales rows.
7. **VIN & Financial Integrity Checks Passed on Provided Sample:** All `vin` values across Day 1–3 are 17 characters (`SYNTHCAR000000001`–`020`), there is no leading/trailing whitespace, and `net_sales_amount == gross - discount` holds on all sales rows.
