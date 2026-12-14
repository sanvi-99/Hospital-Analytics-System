-- 03_views.sql : reusable views used by the queries and by Power BI

-- Only rows that are valid for LOS / occupancy KPIs
CREATE OR REPLACE VIEW vw_valid_admission AS
SELECT f.admission_id, f.patient_id, f.dept_id, d.department_name,
       f.admit_date, f.discharge_date, f.los_days, f.status_flag
FROM   fact_admission f
JOIN   dim_department d ON d.dept_id = f.dept_id
WHERE  f.status_flag IN ('OK', 'SAME_DAY');

-- Daily census: occupied beds and occupancy % for every date and department
-- A bed is occupied on date D if admit_date <= D < discharge_date,
-- or if the stay started and ended on D (same-day stay).
CREATE OR REPLACE VIEW vw_daily_census AS
WITH calendar AS (
    SELECT DATE '2024-01-01' + LEVEL - 1 AS census_date
    FROM   dual
    CONNECT BY LEVEL <= 366                       -- 2024 is a leap year
)
SELECT c.census_date,
       d.dept_id,
       d.department_name,
       d.total_beds,
       COUNT(v.admission_id)                                   AS occupied_beds,
       ROUND(COUNT(v.admission_id) / d.total_beds * 100, 2)    AS occupancy_pct
FROM   calendar c
CROSS  JOIN dim_department d
LEFT   JOIN vw_valid_admission v
       ON  v.dept_id = d.dept_id
       AND v.admit_date <= c.census_date
       AND ( c.census_date < v.discharge_date
             OR (v.admit_date = v.discharge_date AND v.admit_date = c.census_date) )
GROUP  BY c.census_date, d.dept_id, d.department_name, d.total_beds;

-- Monthly summary per department
CREATE OR REPLACE VIEW vw_monthly_summary AS
SELECT TRUNC(census_date, 'MM')                          AS month_start,
       department_name,
       SUM(occupied_beds)                                AS bed_days_used,
       SUM(total_beds)                                   AS bed_days_available,
       ROUND(SUM(occupied_beds) / SUM(total_beds) * 100, 2) AS avg_occupancy_pct
FROM   vw_daily_census
GROUP  BY TRUNC(census_date, 'MM'), department_name;
