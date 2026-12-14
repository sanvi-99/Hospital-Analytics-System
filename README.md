# Hospital-Analytics-System

**Hospital Admissions and Bed Occupancy Analytics System** — an end-to-end healthcare operations analytics project built with **Python**, **Oracle SQL**, and **Microsoft Power BI**.

> **Simulated Dataset Note:** The project analyzes a **simulated/sample dataset** (`hospital_admissions_project/data/raw/hospital_admissions_raw.csv`, `8,776` raw rows from Dec 2023 – Dec 2024 across `8` departments) with an assumed hospital capacity of `120` beds. It is not real clinical or patient data.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Verified Results](#key-verified-results)
- [Power BI Dashboard](#power-bi-dashboard)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [Documentation Links](#documentation-links)

---

## Project Overview

1. **Python (`hospital_admissions_project/python/`):** Generates simulated raw admission records with realistic data anomalies, cleans and validates dates/departments, removes duplicates, calculates Length of Stay (LOS) and daily bed occupancy, exports 10 processed files and 4 analytical charts, and generates Oracle SQL `INSERT` statements.
2. **Oracle SQL (`hospital_admissions_project/sql/`):** Implements `DIM_DEPARTMENT` and `FACT_ADMISSION`, three analytical views (`VW_VALID_ADMISSION`, `VW_DAILY_CENSUS`, `VW_MONTHLY_SUMMARY`), nine analytical queries (`Q1`–`Q9`), and a 20-record LOS verification query (`Q10`), verified with 8 Oracle execution screenshots.
3. **Power BI (`hospital_admissions_project/power_bi/`):** Completed single-page dashboard (`Hospital_Admissions_Bed_Occupancy.pbix`) presenting 4 KPI cards and 6 interactive visuals.

---

## Key Verified Results

| Metric | Value |
|---|---|
| Raw records loaded | `8,776` |
| Exact duplicate rows removed | `43` |
| Processed records (`admissions_clean.csv` / `FACT_ADMISSION`) | `8,733` |
| Valid records (`OK` / `SAME_DAY`) | `8,206` `OK` + `282` `SAME_DAY` = **`8,488` valid** |
| Excluded anomaly records | `172` `OPEN`, `41` `OVERLAP`, `32` `INVALID_DATES` |
| Average / Median Length of Stay | **`4.27` days** / **`3` days** |
| Average Hospital Bed Occupancy (2024) | **`76.56%`** (`120` assumed beds) |
| Peak Hospital Bed Occupancy (2024) | **`95.00%`** (`114/120` beds on `2024-11-08`) |
| Peak-Load Days (`>= 90%` occupancy) | **`10` days** |

---

## Power BI Dashboard

![Completed Power BI Dashboard](hospital_admissions_project/reports/screenshots/powerbi_dashboard.png)

---

## Repository Layout

- `hospital_admissions_project/README.md` — Main project overview and run guide
- `hospital_admissions_project/PROJECT_DOCUMENTATION.md` — Full Python + SQL + Power BI documentation
- `hospital_admissions_project/python/` — `generate_sample_data.py` and `clean_admissions.py`
- `hospital_admissions_project/data/` — `raw/` and `processed/` CSV datasets & quality report
- `hospital_admissions_project/sql/` — `01_schema.sql` through `05_los_verification.sql` & `ORACLE_SQL_DOCUMENTATION.md`
- `hospital_admissions_project/power_bi/` — `Hospital_Admissions_Bed_Occupancy.pbix`, `POWERBI_DOCUMENTATION.md`, `POWERBI_STEPS.md`
- `hospital_admissions_project/reports/` — `figures/` (4 Python PNGs), `screenshots/` (8 Oracle + 1 Power BI PNG), and `Hospital_Analytics_Final_Report.docx`

---

## Quick Start

```bash
git clone https://github.com/sanvi-99/Hospital-Analytics-System.git
cd Hospital-Analytics-System/hospital_admissions_project
pip install -r requirements.txt
python python/clean_admissions.py
```

---

## Documentation Links

- [Project README](hospital_admissions_project/README.md)
- [Comprehensive Project Documentation](hospital_admissions_project/PROJECT_DOCUMENTATION.md)
- [Oracle SQL Documentation](hospital_admissions_project/sql/ORACLE_SQL_DOCUMENTATION.md)
- [Power BI Documentation](hospital_admissions_project/power_bi/POWERBI_DOCUMENTATION.md)
