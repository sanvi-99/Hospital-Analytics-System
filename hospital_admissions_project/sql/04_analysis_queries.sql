-- 04_analysis_queries.sql : analysis queries (take a screenshot of each result grid for the report)

-- Q1. Data-quality: records by status flag
SELECT status_flag, COUNT(*) AS records
FROM   fact_admission
GROUP  BY status_flag
ORDER  BY records DESC;

-- Q2. Overall KPIs: total valid admissions, average and median length of stay
SELECT COUNT(*)                          AS total_valid_admissions,
       ROUND(AVG(los_days), 2)           AS avg_los_days,
       MEDIAN(los_days)                  AS median_los_days
FROM   vw_valid_admission;

-- Q3. Average length of stay by department
SELECT department_name,
       COUNT(*)                AS admissions,
       ROUND(AVG(los_days), 2) AS avg_los_days,
       SUM(CASE WHEN status_flag = 'SAME_DAY' THEN 1 ELSE 0 END) AS same_day_stays
FROM   vw_valid_admission
GROUP  BY department_name
ORDER  BY avg_los_days DESC;

-- Q4. Average length of stay by admission month (2024)
SELECT TO_CHAR(TRUNC(admit_date, 'MM'), 'YYYY-MM') AS admit_month,
       COUNT(*)                                    AS admissions,
       ROUND(AVG(los_days), 2)                     AS avg_los_days
FROM   vw_valid_admission
WHERE  admit_date >= DATE '2024-01-01'
GROUP  BY TRUNC(admit_date, 'MM')
ORDER  BY TRUNC(admit_date, 'MM');

-- Q5. Average bed occupancy % by department (2024)
SELECT department_name,
       total_beds,
       ROUND(AVG(occupancy_pct), 2) AS avg_occupancy_pct,
       MAX(occupancy_pct)           AS peak_occupancy_pct
FROM   vw_daily_census
GROUP  BY department_name, total_beds
ORDER  BY avg_occupancy_pct DESC;

-- Q6. Monthly hospital occupancy %
SELECT TO_CHAR(month_start, 'YYYY-MM')                          AS month,
       SUM(bed_days_used)                                       AS bed_days_used,
       SUM(bed_days_available)                                  AS bed_days_available,
       ROUND(SUM(bed_days_used) / SUM(bed_days_available) * 100, 2) AS avg_occupancy_pct
FROM   vw_monthly_summary
GROUP  BY month_start
ORDER  BY month_start;

-- Q7. Peak-load days: top 10 days by hospital occupancy %
SELECT census_date,
       TO_CHAR(census_date, 'Day')   AS weekday,
       SUM(occupied_beds)            AS occupied_beds,
       SUM(total_beds)               AS total_beds,
       ROUND(SUM(occupied_beds) / SUM(total_beds) * 100, 2) AS occupancy_pct
FROM   vw_daily_census
GROUP  BY census_date
ORDER  BY occupancy_pct DESC, census_date
FETCH FIRST 10 ROWS ONLY;

-- Q8. Days at or above the 90% peak threshold
SELECT COUNT(*) AS peak_load_days
FROM  (SELECT census_date
       FROM   vw_daily_census
       GROUP  BY census_date
       HAVING SUM(occupied_beds) / SUM(total_beds) * 100 >= 90);

-- Q9. Edge cases: same-day discharges, open stays, overlapping stays, invalid dates by department
SELECT d.department_name,
       SUM(CASE WHEN f.status_flag = 'SAME_DAY'      THEN 1 ELSE 0 END) AS same_day,
       SUM(CASE WHEN f.status_flag = 'OPEN'          THEN 1 ELSE 0 END) AS open_stays,
       SUM(CASE WHEN f.status_flag = 'OVERLAP'       THEN 1 ELSE 0 END) AS overlapping,
       SUM(CASE WHEN f.status_flag = 'INVALID_DATES' THEN 1 ELSE 0 END) AS invalid_dates
FROM   fact_admission f
JOIN   dim_department d ON d.dept_id = f.dept_id
GROUP  BY d.department_name
ORDER  BY d.department_name;

-- Q10. Manual LOS verification for 20 patients -> see 05_los_verification.sql
