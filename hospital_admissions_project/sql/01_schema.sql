-- 01_schema.sql : tables for the Hospital Admissions and Bed Occupancy project (Oracle SQL)
-- Run this first, then 02_load_data.sql, 03_views.sql and 04_analysis_queries.sql

BEGIN EXECUTE IMMEDIATE 'DROP VIEW vw_monthly_summary';   EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP VIEW vw_daily_census';      EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP VIEW vw_valid_admission';   EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE fact_admission PURGE'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE dim_department PURGE'; EXCEPTION WHEN OTHERS THEN NULL; END;
/

CREATE TABLE dim_department (
    dept_id          NUMBER        PRIMARY KEY,
    department_name  VARCHAR2(50)  NOT NULL,
    total_beds       NUMBER        NOT NULL      -- assumed bed capacity
);

CREATE TABLE fact_admission (
    admission_id     VARCHAR2(12)  PRIMARY KEY,
    patient_id       VARCHAR2(12)  NOT NULL,
    age              NUMBER,
    gender           VARCHAR2(10),
    dept_id          NUMBER        NOT NULL REFERENCES dim_department(dept_id),
    diagnosis        VARCHAR2(60),
    admission_type   VARCHAR2(20),
    admit_date       DATE          NOT NULL,
    discharge_date   DATE,                        -- NULL = open stay / invalid
    los_days         NUMBER,                      -- discharge_date - admit_date (NULL if not valid)
    status_flag      VARCHAR2(15)  NOT NULL       -- OK, SAME_DAY, OPEN, OVERLAP, INVALID_DATES
);

CREATE INDEX ix_fact_admit ON fact_admission(admit_date);
CREATE INDEX ix_fact_dept  ON fact_admission(dept_id);
