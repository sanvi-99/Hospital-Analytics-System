"""
clean_admissions.py
-------------------
Cleaning + analysis pipeline for the Hospital Admissions and Bed Occupancy Dashboard.

Reads  : data/raw/hospital_admissions_raw.csv
Writes : data/processed/*.csv, data/processed/data_quality_report.txt,
         sql/02_load_data.sql, reports/figures/*.png

Run:  python python/clean_admissions.py

Rules used everywhere (Python, Oracle SQL and Power BI use the same rules):
  * LOS (days)      = discharge_date - admit_date           (same-day stay -> 0)
  * Bed is occupied on date D  if  admit_date <= D < discharge_date,
                                or  admit_date = discharge_date = D  (same-day stay)
  * Occupancy %     = occupied beds / total beds * 100
  * Only rows with status OK or SAME_DAY are used for LOS and occupancy KPIs.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ----------------------------------------------------------------------------
# CONFIG  (change this block if you use a real dataset)
# ----------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "hospital_admissions_raw.csv"
OUT_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "reports" / "figures"
SQL_DIR = ROOT / "sql"

# map YOUR column names -> the names used in this project
COLUMN_MAP = {
    "admission_id": "admission_id",
    "patient_id": "patient_id",
    "age": "age",
    "gender": "gender",
    "department": "department",
    "diagnosis": "diagnosis",
    "admission_type": "admission_type",
    "admit_date": "admit_date",
    "discharge_date": "discharge_date",
}

# Bed capacity per department. Most public datasets do not contain bed counts,
# so capacity is an ASSUMPTION and must be stated in the report.
DEPT_BEDS = {
    "General Medicine": 24, "Emergency": 16, "Cardiology": 14, "Orthopedics": 14,
    "Neurology": 12, "Pediatrics": 14, "Oncology": 12, "Obstetrics": 14,
}

CENSUS_START = "2024-01-01"      # occupancy is calculated for this period
CENSUS_END = "2024-12-31"
PEAK_THRESHOLD = 90.0            # hospital occupancy % at/above which a day is "peak-load"
TOP_N_PEAK = 10
VERIFY_SAMPLE = 20
SEED = 42
VALID_STATUS = ["OK", "SAME_DAY"]
# ----------------------------------------------------------------------------


def parse_dates(series: pd.Series) -> pd.Series:
    """Parse text dates in ISO (YYYY-MM-DD) or DD/MM/YYYY format. Unreadable -> NaT."""
    s = series.astype("string").str.strip()
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    SQL_DIR.mkdir(parents=True, exist_ok=True)
    dq = {}  # data-quality metrics for the report

    # ---------------------------------------------------------------- load
    raw = pd.read_csv(RAW_FILE, dtype=str, keep_default_na=False)
    raw = raw.rename(columns={v: k for k, v in COLUMN_MAP.items()})
    dq["Rows loaded"] = len(raw)

    # ------------------------------------------------------------ duplicates
    before = len(raw)
    df = raw.drop_duplicates().copy()
    dq["Exact duplicate rows removed"] = before - len(df)
    dq["Rows after duplicate removal"] = len(df)

    # ----------------------------------------------------- text standardising
    df["department"] = df["department"].str.strip().str.title()
    df["department"] = df["department"].replace({"General Medicine": "General Medicine"})
    unknown = sorted(set(df["department"]) - set(DEPT_BEDS))
    if unknown:
        raise SystemExit(f"Departments missing from DEPT_BEDS: {unknown}")
    df["age"] = pd.to_numeric(df["age"], errors="coerce")

    # --------------------------------------------------------- date handling
    admit_text = df["admit_date"].str.strip()
    disch_text = df["discharge_date"].str.strip()
    df["admit_date"] = parse_dates(admit_text)
    df["discharge_date"] = parse_dates(disch_text)

    dq["Rows with DD/MM/YYYY dates (standardised)"] = int(
        admit_text.str.contains("/", regex=False).sum()
    )
    bad_admit = df["admit_date"].isna()
    dq["Unreadable admit dates (rejected)"] = int(bad_admit.sum())
    rejected = df[bad_admit]
    rejected.to_csv(OUT_DIR / "admissions_rejected.csv", index=False)
    df = df[~bad_admit].copy()

    blank_disch = disch_text.loc[df.index].eq("")
    unreadable_disch = df["discharge_date"].isna() & ~blank_disch
    dq["Unreadable discharge dates"] = int(unreadable_disch.sum())
    dq["Missing discharge dates"] = int(blank_disch.sum())

    # ------------------------------------------------------------- LOS + flags
    df["los_days"] = (df["discharge_date"] - df["admit_date"]).dt.days
    df["status_flag"] = "OK"
    df.loc[df["los_days"] == 0, "status_flag"] = "SAME_DAY"

    # overlapping stays: new admission starts before the same patient's earlier discharge
    tmp = df[df["los_days"].notna() & (df["los_days"] >= 0)].sort_values(["patient_id", "admit_date", "admission_id"])
    prev_max_discharge = tmp.groupby("patient_id")["discharge_date"].transform(lambda s: s.cummax().shift())
    overlap_idx = tmp.index[tmp["admit_date"] < prev_max_discharge]
    df.loc[overlap_idx, "status_flag"] = "OVERLAP"

    df.loc[df["los_days"] < 0, "status_flag"] = "INVALID_DATES"
    df.loc[unreadable_disch, "status_flag"] = "INVALID_DATES"
    df.loc[blank_disch, "status_flag"] = "OPEN"
    df.loc[df["status_flag"].isin(["OPEN", "INVALID_DATES"]), "los_days"] = np.nan

    dq["Discharge before admission (INVALID_DATES)"] = int((df["status_flag"] == "INVALID_DATES").sum() - unreadable_disch.sum())
    dq["Same-day discharges (SAME_DAY)"] = int((df["status_flag"] == "SAME_DAY").sum())
    dq["Overlapping stays (OVERLAP)"] = int((df["status_flag"] == "OVERLAP").sum())
    dq["Open stays - no discharge date (OPEN)"] = int((df["status_flag"] == "OPEN").sum())
    df["valid_for_kpi"] = df["status_flag"].isin(VALID_STATUS)
    dq["Valid rows used for KPIs (OK + SAME_DAY)"] = int(df["valid_for_kpi"].sum())

    df = df.sort_values("admission_id").reset_index(drop=True)
    df["admit_month"] = df["admit_date"].dt.to_period("M").astype(str)
    clean = df[["admission_id", "patient_id", "age", "gender", "department", "diagnosis",
                "admission_type", "admit_date", "discharge_date", "los_days",
                "status_flag", "valid_for_kpi", "admit_month"]]
    clean = clean.assign(los_days=clean["los_days"].astype("Int64"))
    clean.to_csv(OUT_DIR / "admissions_clean.csv", index=False, date_format="%Y-%m-%d")

    # ------------------------------------------------------------ bed table
    beds = pd.DataFrame({"department": list(DEPT_BEDS), "total_beds": list(DEPT_BEDS.values())})
    beds.insert(0, "dept_id", range(1, len(beds) + 1))
    beds.to_csv(OUT_DIR / "dept_beds.csv", index=False)
    dept_id = dict(zip(beds["department"], beds["dept_id"]))

    # ------------------------------------------------------- daily census
    cal = pd.date_range(CENSUS_START, CENSUS_END, freq="D")
    valid = clean[clean["valid_for_kpi"]]
    records = []
    for r in valid.itertuples(index=False):
        if r.admit_date == r.discharge_date:
            days = [r.admit_date]
        else:
            days = pd.date_range(r.admit_date, r.discharge_date - pd.Timedelta(days=1), freq="D")
        for d in days:
            if cal[0] <= d <= cal[-1]:
                records.append((d, r.department))
    occ = pd.DataFrame(records, columns=["census_date", "department"])
    occ = occ.groupby(["census_date", "department"]).size().rename("occupied_beds").reset_index()
    grid = pd.MultiIndex.from_product([cal, list(DEPT_BEDS)], names=["census_date", "department"]).to_frame(index=False)
    census = grid.merge(occ, how="left", on=["census_date", "department"]).fillna({"occupied_beds": 0})
    census["occupied_beds"] = census["occupied_beds"].astype(int)
    census["total_beds"] = census["department"].map(DEPT_BEDS)
    census["occupancy_pct"] = (census["occupied_beds"] / census["total_beds"] * 100).round(2)
    census.insert(1, "dept_id", census["department"].map(dept_id))
    census.to_csv(OUT_DIR / "daily_census.csv", index=False, date_format="%Y-%m-%d")
    dq["Days with occupancy above 100% (should be 0)"] = int((census["occupancy_pct"] > 100).sum())

    hosp = census.groupby("census_date").agg(occupied_beds=("occupied_beds", "sum"),
                                              total_beds=("total_beds", "sum")).reset_index()
    hosp["occupancy_pct"] = (hosp["occupied_beds"] / hosp["total_beds"] * 100).round(2)
    hosp["is_peak_day"] = hosp["occupancy_pct"] >= PEAK_THRESHOLD
    hosp.to_csv(OUT_DIR / "hospital_daily_occupancy.csv", index=False, date_format="%Y-%m-%d")

    peak = hosp.sort_values(["occupancy_pct", "census_date"], ascending=[False, True]).head(TOP_N_PEAK).copy()
    peak["rank"] = range(1, len(peak) + 1)
    peak["weekday"] = peak["census_date"].dt.day_name()
    peak[["rank", "census_date", "weekday", "occupied_beds", "total_beds", "occupancy_pct"]].to_csv(
        OUT_DIR / "peak_load_days.csv", index=False, date_format="%Y-%m-%d")
    dq[f"Peak-load days (hospital occupancy >= {PEAK_THRESHOLD:.0f}%)"] = int(hosp["is_peak_day"].sum())

    # ---------------------------------------------------------- summaries
    v = valid.copy()
    los_dept = v.groupby("department").agg(admissions=("admission_id", "count"),
                                           avg_los_days=("los_days", "mean"),
                                           median_los_days=("los_days", "median"),
                                           same_day_stays=("status_flag", lambda s: int((s == "SAME_DAY").sum())))
    occ_dept = census.groupby("department").agg(avg_occupancy_pct=("occupancy_pct", "mean"),
                                                peak_occupancy_pct=("occupancy_pct", "max"))
    dept_summary = los_dept.join(occ_dept).join(beds.set_index("department")[["total_beds"]]).reset_index()
    dept_summary = dept_summary.round(2).sort_values("avg_los_days", ascending=False)
    dept_summary.to_csv(OUT_DIR / "dept_summary.csv", index=False)

    census["month"] = census["census_date"].dt.to_period("M").astype(str)
    occ_month = census.groupby("month").agg(occupied=("occupied_beds", "sum"), beds=("total_beds", "sum"))
    occ_month["avg_occupancy_pct"] = occ_month["occupied"] / occ_month["beds"] * 100
    v2024 = v[v["admit_date"] >= CENSUS_START]
    los_month = v2024.groupby("admit_month").agg(admissions=("admission_id", "count"), avg_los_days=("los_days", "mean"))
    month_summary = los_month.join(occ_month[["avg_occupancy_pct"]], how="outer").reset_index()
    month_summary = month_summary.rename(columns={"index": "month", "admit_month": "month"}).round(2)
    month_summary.to_csv(OUT_DIR / "monthly_summary.csv", index=False)

    # ------------------------------------------- manual verification sample
    sample = valid.sample(VERIFY_SAMPLE - 4, random_state=SEED)
    same_day = valid[valid["status_flag"] == "SAME_DAY"].sample(4, random_state=SEED)
    ver = pd.concat([sample, same_day]).sort_values("admission_id")
    ver = ver[["admission_id", "patient_id", "department", "admit_date", "discharge_date", "los_days"]].rename(
        columns={"los_days": "python_los_days"})
    ver["python_los_days"] = ver["python_los_days"].astype(int)
    ver["manual_los_days"] = ""
    ver["match"] = ""
    ver.to_csv(OUT_DIR / "los_verification_20.csv", index=False, date_format="%Y-%m-%d")
    ids = ", ".join(f"'{i}'" for i in ver["admission_id"])
    (SQL_DIR / "05_los_verification.sql").write_text(
        "-- 05_los_verification.sql : the same 20 admissions as data/processed/los_verification_20.csv\n"
        "-- Fill 'manual_los_days' in the CSV by hand, then compare with this result and with Power BI.\n"
        "SELECT admission_id, patient_id, admit_date, discharge_date,\n"
        "       discharge_date - admit_date AS los_days\n"
        "FROM   fact_admission\n"
        f"WHERE  admission_id IN ({ids})\n"
        "ORDER  BY admission_id;\n", encoding="utf-8")

    # --------------------------------------------------- overall KPI block
    kpi = {
        "Total valid admissions": len(valid),
        "Average LOS (days)": round(valid["los_days"].mean(), 2),
        "Median LOS (days)": float(valid["los_days"].median()),
        "Average hospital occupancy (%)": round(hosp["occupancy_pct"].mean(), 2),
        "Highest daily occupancy (%)": float(hosp["occupancy_pct"].max()),
        "Total beds (assumed)": int(sum(DEPT_BEDS.values())),
    }

    # ------------------------------------------------------ DQ report file
    lines = ["DATA QUALITY REPORT - Hospital Admissions", "=" * 52, ""]
    lines += [f"{k:<58}{v:>8,}" for k, v in dq.items()]
    lines += ["", "KEY KPIs", "-" * 52]
    lines += [f"{k:<58}{v:>8}" for k, v in kpi.items()]
    lines += ["", "Status flag counts", "-" * 52]
    lines += [f"{k:<58}{v:>8,}" for k, v in clean["status_flag"].value_counts().items()]
    (OUT_DIR / "data_quality_report.txt").write_text("\n".join(lines), encoding="utf-8")

    # ------------------------------------------------------------ figures
    plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})
    d = dept_summary.sort_values("avg_los_days")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(d["department"], d["avg_los_days"], color="#2a6f97")
    ax.set_xlabel("Average length of stay (days)")
    ax.set_title("Average Length of Stay by Department")
    plt.tight_layout(); fig.savefig(FIG_DIR / "avg_los_by_department.png"); plt.close(fig)

    d = dept_summary.sort_values("avg_occupancy_pct")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(d["department"], d["avg_occupancy_pct"], color="#468faf")
    ax.set_xlabel("Average bed occupancy (%)")
    ax.set_title("Average Bed Occupancy by Department (2024)")
    plt.tight_layout(); fig.savefig(FIG_DIR / "avg_occupancy_by_department.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(month_summary["month"], month_summary["avg_occupancy_pct"], marker="o", color="#01497c")
    ax.set_ylabel("Average occupancy (%)"); ax.set_title("Monthly Average Bed Occupancy (2024)")
    plt.xticks(rotation=45); plt.tight_layout(); fig.savefig(FIG_DIR / "monthly_occupancy_trend.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(hosp["census_date"], hosp["occupancy_pct"], color="#2a6f97", lw=1)
    ax.axhline(PEAK_THRESHOLD, color="red", ls="--", lw=1, label=f"Peak threshold {PEAK_THRESHOLD:.0f}%")
    pk = hosp[hosp["is_peak_day"]]
    ax.scatter(pk["census_date"], pk["occupancy_pct"], color="red", s=12, zorder=3)
    ax.set_ylabel("Hospital occupancy (%)"); ax.set_title("Daily Bed Occupancy and Peak-Load Days (2024)"); ax.legend()
    plt.tight_layout(); fig.savefig(FIG_DIR / "daily_occupancy_peak_days.png"); plt.close(fig)

    # --------------------------------------------- Oracle load script (INSERTs)
    def sql_date(x):
        return "NULL" if pd.isna(x) else f"DATE '{x:%Y-%m-%d}'"

    def sql_num(x):
        return "NULL" if pd.isna(x) else str(int(x))

    out = ["-- 02_load_data.sql : generated by clean_admissions.py", "-- Run 01_schema.sql first.", ""]
    for r in beds.itertuples(index=False):
        out.append(f"INSERT INTO dim_department VALUES ({r.dept_id}, '{r.department}', {r.total_beds});")
    for r in clean.itertuples(index=False):
        out.append(
            "INSERT INTO fact_admission VALUES ("
            f"'{r.admission_id}', '{r.patient_id}', {sql_num(r.age)}, '{r.gender}', {dept_id[r.department]}, "
            f"'{r.diagnosis}', '{r.admission_type}', {sql_date(r.admit_date)}, {sql_date(r.discharge_date)}, "
            f"{sql_num(r.los_days)}, '{r.status_flag}');"
        )
    out.append("COMMIT;")
    (SQL_DIR / "02_load_data.sql").write_text("\n".join(out), encoding="utf-8")

    print((OUT_DIR / "data_quality_report.txt").read_text())
    print("\nFiles written to:", OUT_DIR)


if __name__ == "__main__":
    main()
