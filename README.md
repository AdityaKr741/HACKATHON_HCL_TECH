
# Member 3 – Dashboard Development & AWS Deployment

## Role
Business Intelligence (BI) Dashboard Developer

## Objective
To develop an interactive dashboard for ABC Motors that visualizes manufacturing performance, product quality, sales analytics, and pipeline reconciliation using Gold-layer data.

## Responsibilities

### 1. Interactive Dashboard Development

Developed a web-based dashboard with three major sections.

**Tab 1 – Manufacturing & Quality**
- Total production volume.
- Average manufacturing hours.
- First-Pass Yield (FPY).
- Defects per 100 vehicles.
- Rework hours per vehicle.
- Plant-level data filtering.

**Tab 2 – Sales & Distribution**
- Total vehicles sold.
- Net revenue in INR.
- Average Selling Price (ASP).
- Discount rate.
- Production-to-sale lead time.

**Tab 3 – Pipeline & Reconciliation**
- Bronze, Silver and Gold pipeline overview.
- CDC processing status.
- Active production and sales records.
- Quarantine information.
- Daily data progression.
- Financial reconciliation.

### 2. Gold Layer Data Integration
- Connected the dashboard with Gold-layer datasets.
- Supported local and AWS S3 data sources.
- Integrated KPI summary and reconciliation reports.
- Implemented interactive dashboard filters.
- Displayed production and sales analytics.

### 3. Dashboard Design
- Created a responsive HTML dashboard.
- Used HTML, CSS and JavaScript.
- Implemented interactive charts, KPI cards and filters.
- Designed separate views for manufacturing, sales and pipeline monitoring.

### 4. AWS Dashboard Deployment
- Developed an automated dashboard deployment script.
- Uploaded the dashboard HTML file to Amazon S3.
- Generated a temporary presigned HTTPS URL.
- Kept the S3 bucket private.
- Configured URL expiration for controlled access.

## Important Project Files

- `dashboard/index.html`
- `dashboard/template.html`
- `src/dashboard_builder.py`
- `src/serve_dashboard.py`
- `src/deploy_dashboard.py`
- `tests/test_dashboard.py`

## Execution Commands

**1. Build the dashboard**
```powershell
python -m src.dashboard_builder
```

**2. Run the local dashboard server**
```powershell
python -m src.serve_dashboard
```

**3. Deploy the dashboard to AWS S3**
```powershell
python -m src.deploy_dashboard --source aws --bucket abc-motors-coderiders03 --expires-hours 168
```

## Technologies Used

- HTML
- CSS
- JavaScript
- Python
- Amazon S3
- AWS CLI
- Boto3

## Dashboard Features

| Dashboard Section | Key Features |
|---|---|
| Manufacturing & Quality | Production, FPY, defects and manufacturing hours |
| Sales & Distribution | Revenue, vehicles sold, ASP and discounts |
| Pipeline & Reconciliation | CDC status, data counts and reconciliation |

## Deployment Details

- **AWS Service:** Amazon S3
- **Bucket:** `abc-motors-coderiders03`
- **Region:** `ap-south-1`
- **Dashboard Object:** `gold/dashboard/index.html`
- **Access:** Private S3 bucket with temporary presigned HTTPS URL

## Outcome

Developed an interactive Business Intelligence dashboard to monitor ABC Motors' manufacturing, quality, sales and data pipeline performance.

The dashboard was uploaded to Amazon S3 and made accessible through a temporary presigned HTTPS URL.
