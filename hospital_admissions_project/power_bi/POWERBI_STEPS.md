# Power BI steps - Hospital Admissions and Bed Occupancy Dashboard

Save the file as `power_bi/Hospital_Admissions_Bed_Occupancy.pbix`.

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

## 6. Checks before taking screenshots

- With all slicers cleared, Total Admissions, Avg LOS and overall Occupancy % must match `data_quality_report.txt`, the Oracle queries Q2/Q6 and `hospital_daily_occupancy.csv`.
- Selecting one department and one month must change every visual.
