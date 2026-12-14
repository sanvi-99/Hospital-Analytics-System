# Power BI steps - Hospital Admissions and Bed Occupancy Dashboard

> **Implementation Status — COMPLETED:** The completed Power BI dashboard is saved as
> [`power_bi/Hospital_Admissions_Bed_Occupancy.pbix`](Hospital_Admissions_Bed_Occupancy.pbix)
> (screenshot at [`reports/screenshots/powerbi_dashboard.png`](../reports/screenshots/powerbi_dashboard.png))
> and documented in full in [`power_bi/POWERBI_DOCUMENTATION.md`](POWERBI_DOCUMENTATION.md).
>
> **Note on Actual vs. Reference Layout:** While the step-by-step instructions below describe an expanded
> multi-page design with custom DAX measures, the actual completed PBIX implements a streamlined
> **single-page dashboard** (`Hospital Bed Occupancy Dashboard`) with **4 KPI cards** and **6 charts**
> bound directly to `admissions_clean`, `dept_summary`, `monthly_summary`, `hospital_daily_occupancy`,
> and `peak_load_days` using Power BI's built-in aggregations and visual-level filters.

File path: `power_bi/Hospital_Admissions_Bed_Occupancy.pbix`.

## 1. Import data (Home > Get data > Text/CSV)

| File | Table name | Notes |
|---|---|---|
| `data/processed/admissions_clean.csv` | `admissions` | Set `admit_date`, `discharge_date` to Date; `los_days` to Whole number |
| `data/processed/dept_beds.csv` | `dept_beds` | |
| `data/processed/daily_census.csv` | `daily_census` | Set `census_date` to Date |
| `data/processed/peak_load_days.csv` | `peak_days` | Optional (Oracle/Python reference list) |

(Alternative: connect to the Oracle tables/views `fact_admission`, `vw_daily_census` instead of the CSVs.)

## 2. Date table (Modeling > New table)

```
Calendar = ADDCOLUMNS( CALENDAR(DATE(2023,12,1), DATE(2024,12,31)),
                       "MonthYear", FORMAT([Date], "YYYY-MM"),
                       "MonthNo", YEAR([Date])*100 + MONTH([Date]) )
```
Sort `MonthYear` by `MonthNo`.

## 3. Relationships (Model view)

| From (one) | To (many) |
|---|---|
| `dept_beds[dept_id]` | `daily_census[dept_id]` |
| `dept_beds[department]` | `admissions[department]` |
| `Calendar[Date]` | `daily_census[census_date]` |
| `Calendar[Date]` | `admissions[admit_date]` |

## 4. DAX measures

```
Total Admissions = CALCULATE(COUNTROWS(admissions), admissions[valid_for_kpi] = TRUE())

Avg LOS (days) = CALCULATE(AVERAGE(admissions[los_days]), admissions[valid_for_kpi] = TRUE())

Same-Day Stays = CALCULATE(COUNTROWS(admissions), admissions[status_flag] = "SAME_DAY")

Open Stays (no discharge) = CALCULATE(COUNTROWS(admissions), admissions[status_flag] = "OPEN")

Occupied Bed-Days = SUM(daily_census[occupied_beds])

Available Bed-Days = SUM(daily_census[total_beds])

Occupancy % = DIVIDE([Occupied Bed-Days], [Available Bed-Days])

Peak Occupancy % = MAXX(VALUES(Calendar[Date]), [Occupancy %])

Peak-Load Days = COUNTROWS(FILTER(VALUES(Calendar[Date]), [Occupancy %] >= 0.9))
```
Format `Occupancy %` and `Peak Occupancy %` as Percentage (1 decimal), `Avg LOS (days)` as Decimal (2).

## 5. Report pages and visuals

**Page 1 - Overview**
- Cards: Total Admissions, Avg LOS (days), Occupancy %, Peak Occupancy %, Peak-Load Days (5 KPIs)
- Slicers: `dept_beds[department]` (dropdown) and `Calendar[MonthYear]` (dropdown)
- Line chart: `Calendar[Date]` x `Occupancy %` with a constant line at 90%

**Page 2 - Length of Stay**
- Clustered bar: department x Avg LOS (days)
- Column chart: `Calendar[MonthYear]` x Avg LOS (days)
- Card: Same-Day Stays; table of the 20 verification patients (from `admissions`, filter `admission_id`)

**Page 3 - Bed Occupancy**
- Bar: department x Occupancy %
- Matrix (heat map): rows = department, columns = `Calendar[MonthYear]`, values = Occupancy % (conditional formatting)
- Drill-down: Year > Month > Date on the occupancy line chart

**Page 4 - Peak-Load Days**
- Table: `Calendar[Date]`, Occupancy % filtered to Top N = 10 by Occupancy % (Filters pane > Top N)
- Card: Peak-Load Days; line chart with days >= 90% highlighted

**Page 5 - Data Quality**
- Bar/table: count of `admissions[status_flag]` (OK, SAME_DAY, OPEN, OVERLAP, INVALID_DATES)

## 6. Verification against Python and Oracle SQL

- The completed dashboard KPI cards (`8.488K` / `8,488` Valid Admissions, `4.27` Average LOS, `76.56` Average Occupancy %, and `95.00` Peak Occupancy %) match `data_quality_report.txt`, Oracle SQL queries (`Q1`–`Q8`), and `hospital_daily_occupancy.csv`.
- See [`POWERBI_DOCUMENTATION.md`](POWERBI_DOCUMENTATION.md) for the exact field bindings of all 4 KPI cards and 6 charts in the completed `.pbix`.
