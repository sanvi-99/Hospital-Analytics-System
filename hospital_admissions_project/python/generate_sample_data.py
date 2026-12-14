"""
generate_sample_data.py
-----------------------
Creates a SIMULATED hospital admissions file (data/raw/hospital_admissions_raw.csv).

Why this exists: use it only if you do not have a real hospital admissions dataset yet.
If you download a real dataset (e.g. from Kaggle), skip this script, put the CSV in
data/raw/ and map its column names in the CONFIG block of clean_admissions.py.

The file deliberately contains the data problems the project must handle:
  * same-day discharges
  * missing discharge dates
  * overlapping stays for the same patient
  * discharge date earlier than admission date
  * mixed date formats and a few unreadable dates
  * exact duplicate rows
  * inconsistent department spelling

Run:  python python/generate_sample_data.py
"""
from pathlib import Path
from datetime import date, timedelta
import random

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
random.seed(SEED)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "hospital_admissions_raw.csv"

START = date(2023, 12, 1)   # warm-up month so January 2024 does not start empty
END = date(2024, 12, 31)

# department: (beds, mean length of stay in days, diagnoses, (age mean, age sd))
DEPTS = {
    "General Medicine": (24, 5.0, ["Pneumonia", "Diabetes", "Infection", "Hypertension", "Anaemia"], (52, 18)),
    "Emergency":        (16, 2.5, ["Trauma", "Chest Pain", "Abdominal Pain", "Fracture", "Poisoning"], (40, 20)),
    "Cardiology":       (14, 5.0, ["Heart Failure", "Arrhythmia", "Angina", "Heart Attack"], (62, 14)),
    "Orthopedics":      (14, 6.0, ["Fracture", "Joint Replacement", "Spine Disorder", "Ligament Injury"], (50, 18)),
    "Neurology":        (12, 6.5, ["Stroke", "Epilepsy", "Migraine", "Neuropathy"], (56, 17)),
    "Pediatrics":       (14, 3.5, ["Fever", "Asthma", "Gastroenteritis", "Bronchiolitis"], (6, 4)),
    "Oncology":         (12, 8.0, ["Chemotherapy", "Radiotherapy", "Surgery Recovery", "Palliative Care"], (58, 14)),
    "Obstetrics":       (14, 3.0, ["Normal Delivery", "C-Section", "Pre-eclampsia", "Prenatal Care"], (29, 5)),
}
TARGET_OCC = 0.84
SEASON = {1: 1.12, 2: 1.05, 3: 0.98, 4: 0.92, 5: 0.90, 6: 0.95, 7: 1.08,
          8: 1.10, 9: 1.04, 10: 0.98, 11: 1.00, 12: 1.06}
WEEKDAY = {0: 1.20, 1: 1.05, 2: 1.00, 3: 1.00, 4: 0.98, 5: 0.85, 6: 0.75}  # Mon..Sun


def simulate():
    rows = []
    patient_busy_until = {}
    active = {d: [] for d in DEPTS}          # discharge dates of patients currently in each dept
    next_new_patient = 6000
    adm_no = 0
    day = START
    while day <= END:
        for dept, (beds, mean_los, diags, (a_mu, a_sd)) in DEPTS.items():
            active[dept] = [x for x in active[dept] if x > day]   # discharged patients leave
            occupied = len(active[dept])
            same_day_today = 0
            lam = beds * TARGET_OCC / mean_los * SEASON[day.month] * WEEKDAY[day.weekday()]
            n_arrivals = rng.poisson(lam)
            for _ in range(n_arrivals):
                if occupied + same_day_today >= beds:
                    break                      # ward full -> patient diverted, not recorded
                los = int(round(rng.gamma(shape=2.0, scale=mean_los / 2.0)))
                # pick a patient who is not currently admitted
                pid = None
                for _try in range(15):
                    cand = f"P{rng.integers(1, 5500):05d}"
                    if patient_busy_until.get(cand, START) <= day:
                        pid = cand
                        break
                if pid is None:
                    next_new_patient += 1
                    pid = f"P{next_new_patient:05d}"
                discharge = day + timedelta(days=los)
                patient_busy_until[pid] = discharge
                if los == 0:
                    same_day_today += 1
                else:
                    active[dept].append(discharge)
                    occupied += 1
                if dept == "Pediatrics":
                    age = int(rng.integers(0, 15))
                elif dept == "Obstetrics":
                    age = int(np.clip(rng.normal(a_mu, a_sd), 18, 44))
                else:
                    age = int(np.clip(rng.normal(a_mu, a_sd), 1, 95))
                gender = "Female" if dept == "Obstetrics" else random.choice(["Male", "Female"])
                if dept == "Emergency":
                    atype = "Emergency"
                elif dept == "Obstetrics":
                    atype = random.choice(["Elective", "Emergency"])
                else:
                    atype = "Elective" if random.random() < 0.6 else "Emergency"
                adm_no += 1
                rows.append({
                    "admission_id": f"ADM{adm_no:06d}", "patient_id": pid, "age": age,
                    "gender": gender, "department": dept, "diagnosis": random.choice(diags),
                    "admission_type": atype, "admit_date": day, "discharge_date": discharge,
                })
        day += timedelta(days=1)
    return pd.DataFrame(rows), adm_no


def add_data_problems(df, adm_no):
    df = df.copy()
    n = len(df)

    # 1) overlapping stays: new admission for the same patient inside an existing stay
    cand = df[(df["discharge_date"] - df["admit_date"]).apply(lambda d: d.days) >= 3].sample(40, random_state=SEED)
    extra = []
    for _, r in cand.iterrows():
        adm_no += 1
        new = r.copy()
        new["admission_id"] = f"ADM{adm_no:06d}"
        new["department"] = random.choice(list(DEPTS))
        new["admit_date"] = r["admit_date"] + timedelta(days=1)
        new["discharge_date"] = r["discharge_date"] + timedelta(days=2)
        extra.append(new)
    protected = set(cand.index) | set(range(n, n + len(extra)))   # keep overlap pairs readable
    df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)

    # convert dates to text so formats can be mixed
    df["admit_date"] = df["admit_date"].astype(str)
    df["discharge_date"] = df["discharge_date"].astype(str)

    idx = np.array([i for i in df.index if i not in protected])

    # 2) discharge date earlier than admission date (swapped by 1-3 days)
    bad = rng.choice(idx, size=int(0.003 * n), replace=False)
    for i in bad:
        a = pd.to_datetime(df.at[i, "admit_date"])
        df.at[i, "discharge_date"] = str((a - timedelta(days=int(rng.integers(1, 4)))).date())

    # 3) missing discharge date (still in hospital / not recorded)
    miss = rng.choice(idx, size=int(0.02 * n), replace=False)
    df.loc[miss, "discharge_date"] = ""

    # 4) some rows use DD/MM/YYYY instead of ISO dates
    fmt_rows = rng.choice(idx, size=int(0.03 * n), replace=False)
    for i in fmt_rows:
        for col in ("admit_date", "discharge_date"):
            v = df.at[i, col]
            if v:
                y, m, d = v.split("-")
                df.at[i, col] = f"{d}/{m}/{y}"

    # 5) a few unreadable discharge dates
    unread = rng.choice(idx, size=6, replace=False)
    df.loc[unread, "discharge_date"] = "31/02/2024"

    # 6) inconsistent department spelling
    messy = rng.choice(idx, size=int(0.01 * n), replace=False)
    for i in messy:
        v = df.at[i, "department"]
        df.at[i, "department"] = random.choice([v.lower(), v.upper(), v + " ", " " + v])

    # 7) exact duplicate rows
    dups = df.sample(int(0.005 * n), random_state=SEED)
    df = pd.concat([df, dups], ignore_index=True)

    return df.sort_values("admission_id", kind="stable").reset_index(drop=True)


if __name__ == "__main__":
    base, last_no = simulate()
    raw = add_data_problems(base, last_no)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    raw.to_csv(OUT, index=False)
    print(f"Saved {len(raw):,} rows -> {OUT}")
