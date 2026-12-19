-- ============================================================================
-- ABC Motors — Amazon Redshift Gold Layer Schema (Strictly 5 Dims + 2 Facts)
-- Loads directly from s3://abc-motors-coderiders03/gold/*.csv
-- Replace <REDSHIFT_IAM_ROLE_ARN> with your Redshift S3-read IAM Role ARN.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS gold;

-- 1. Conformed Dimension: Dim_Date
CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key   INT         NOT NULL PRIMARY KEY,
    full_date  DATE        NOT NULL,
    day        SMALLINT,
    month      SMALLINT,
    quarter    SMALLINT,
    year       SMALLINT,
    week       SMALLINT,
    day_name   VARCHAR(20)
)
DISTSTYLE ALL
SORTKEY (date_key);

-- 2. Conformed Dimension: Dim_Vehicle
CREATE TABLE IF NOT EXISTS gold.dim_vehicle (
    vehicle_key  BIGINT      NOT NULL PRIMARY KEY,
    vin          VARCHAR(17) NOT NULL,
    model_code   VARCHAR(20),
    model_name   VARCHAR(50),
    body_type    VARCHAR(30),
    variant      VARCHAR(30),
    engine_type  VARCHAR(40),
    fuel_type    VARCHAR(30),
    model_year   INT
)
DISTSTYLE ALL
SORTKEY (vehicle_key);

-- 3. Conformed Dimension: Dim_Plant
CREATE TABLE IF NOT EXISTS gold.dim_plant (
    plant_key             BIGINT       NOT NULL PRIMARY KEY,
    plant_code            VARCHAR(20)  NOT NULL,
    plant_name            VARCHAR(100),
    city                  VARCHAR(60),
    state                 VARCHAR(60),
    country               VARCHAR(50),
    daily_capacity_units  INT
)
DISTSTYLE ALL;

-- 4. Conformed Dimension: Dim_Dealer
CREATE TABLE IF NOT EXISTS gold.dim_dealer (
    dealer_key   BIGINT       NOT NULL PRIMARY KEY,
    dealer_code  VARCHAR(20)  NOT NULL,
    dealer_name  VARCHAR(120),
    region       VARCHAR(50),
    city         VARCHAR(60),
    state        VARCHAR(60)
)
DISTSTYLE ALL;

-- 5. Conformed Dimension: Dim_Defect
CREATE TABLE IF NOT EXISTS gold.dim_defect (
    defect_key          BIGINT       NOT NULL PRIMARY KEY,
    defect_code         VARCHAR(20)  NOT NULL,
    defect_category     VARCHAR(50),
    severity            VARCHAR(20),
    defect_description  VARCHAR(200)
)
DISTSTYLE ALL;

-- 6. Fact Table: Fact_Production (Grain: 1 row per production_order_id per vin)
CREATE TABLE IF NOT EXISTS gold.fact_production (
    production_order_id  VARCHAR(40)    NOT NULL,
    vin                  VARCHAR(17)    NOT NULL,
    date_key             INT            NOT NULL REFERENCES gold.dim_date(date_key),
    vehicle_key          BIGINT         NOT NULL REFERENCES gold.dim_vehicle(vehicle_key),
    plant_key            BIGINT         NOT NULL REFERENCES gold.dim_plant(plant_key),
    defect_key           BIGINT         NOT NULL REFERENCES gold.dim_defect(defect_key),
    units_produced       INT            NOT NULL,
    actual_hours         DECIMAL(10, 2),
    rework_hours         DECIMAL(10, 2),
    defect_count         INT            NOT NULL,
    first_pass_flag      SMALLINT       NOT NULL,
    PRIMARY KEY (production_order_id, vin)
)
DISTSTYLE KEY
DISTKEY (vehicle_key)
COMPOUND SORTKEY (date_key, plant_key);

-- 7. Fact Table: Fact_Sales (Grain: 1 row per invoice_id per invoice_line_no)
CREATE TABLE IF NOT EXISTS gold.fact_sales (
    invoice_id        VARCHAR(40)    NOT NULL,
    invoice_line_no   INT            NOT NULL,
    vin               VARCHAR(17)    NOT NULL,
    date_key          INT            NOT NULL REFERENCES gold.dim_date(date_key),
    vehicle_key       BIGINT         NOT NULL REFERENCES gold.dim_vehicle(vehicle_key),
    dealer_key        BIGINT         NOT NULL REFERENCES gold.dim_dealer(dealer_key),
    units_sold        INT            NOT NULL,
    gross_amount      DECIMAL(14, 2) NOT NULL,
    discount_amount   DECIMAL(14, 2) NOT NULL,
    net_sales_amount  DECIMAL(14, 2) NOT NULL,
    currency          VARCHAR(10)    NOT NULL,
    PRIMARY KEY (invoice_id, invoice_line_no)
)
DISTSTYLE KEY
DISTKEY (vehicle_key)
COMPOUND SORTKEY (date_key, dealer_key);

-- ============================================================================
-- COPY Gold CSVs from S3 (s3://abc-motors-coderiders03/gold/)
-- ============================================================================
COPY gold.dim_date        FROM 's3://abc-motors-coderiders03/gold/Dim_Date.csv'        IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.dim_vehicle     FROM 's3://abc-motors-coderiders03/gold/Dim_Vehicle.csv'     IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.dim_plant       FROM 's3://abc-motors-coderiders03/gold/Dim_Plant.csv'       IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.dim_dealer      FROM 's3://abc-motors-coderiders03/gold/Dim_Dealer.csv'      IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.dim_defect      FROM 's3://abc-motors-coderiders03/gold/Dim_Defect.csv'      IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.fact_production FROM 's3://abc-motors-coderiders03/gold/Fact_Production.csv' IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';
COPY gold.fact_sales      FROM 's3://abc-motors-coderiders03/gold/Fact_Sales.csv'      IAM_ROLE '<REDSHIFT_IAM_ROLE_ARN>' FORMAT AS CSV IGNOREHEADER 1 REGION 'ap-south-1';

-- ============================================================================
-- Core KPI Views (5 Manufacturing + 5 Sales)
-- ============================================================================
SELECT
    SUM(units_produced) AS production_volume,
    ROUND(SUM(CASE WHEN units_produced > 0 THEN actual_hours ELSE 0 END) / NULLIF(SUM(CASE WHEN units_produced > 0 THEN units_produced ELSE 0 END), 0), 2) AS avg_mfg_hours,
    ROUND(100.0 * SUM(first_pass_flag) / NULLIF(COUNT(*), 0), 1) AS first_pass_yield_pct,
    ROUND(100.0 * SUM(defect_count) / NULLIF(SUM(units_produced), 0), 1) AS defects_per_100_vehicles,
    ROUND(SUM(rework_hours) / NULLIF(SUM(units_produced), 0), 2) AS rework_hours_per_vehicle
FROM gold.fact_production;

SELECT
    SUM(units_sold) AS total_vehicles_sold,
    SUM(net_sales_amount) AS net_revenue_inr,
    ROUND(SUM(CASE WHEN units_sold > 0 THEN net_sales_amount ELSE 0 END) / NULLIF(SUM(CASE WHEN units_sold > 0 THEN units_sold ELSE 0 END), 0), 2) AS avg_selling_price_inr,
    ROUND(100.0 * SUM(discount_amount) / NULLIF(SUM(gross_amount), 0), 2) AS discount_rate_pct
FROM gold.fact_sales;

-- Production-to-Sale Lead Time (distinct first positive sale per VIN)
WITH first_sale AS (
    SELECT fs.vehicle_key, MIN(dd.full_date) AS first_invoice_date
    FROM gold.fact_sales fs
    JOIN gold.dim_date dd ON fs.date_key = dd.date_key
    WHERE fs.units_sold > 0
    GROUP BY fs.vehicle_key
),
prod_done AS (
    SELECT fp.vehicle_key, MIN(dd.full_date) AS completion_date
    FROM gold.fact_production fp
    JOIN gold.dim_date dd ON fp.date_key = dd.date_key
    GROUP BY fp.vehicle_key
)
SELECT ROUND(AVG(DATEDIFF(day, p.completion_date, s.first_invoice_date)::DECIMAL), 1) AS avg_prod_to_sale_lead_time_days
FROM first_sale s
JOIN prod_done p ON s.vehicle_key = p.vehicle_key;
