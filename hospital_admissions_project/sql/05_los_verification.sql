-- 05_los_verification.sql : the same 20 admissions as data/processed/los_verification_20.csv
-- Fill 'manual_los_days' in the CSV by hand, then compare with this result and with Power BI.
SELECT admission_id, patient_id, admit_date, discharge_date,
       discharge_date - admit_date AS los_days
FROM   fact_admission
WHERE  admission_id IN ('ADM000369', 'ADM000462', 'ADM001941', 'ADM002313', 'ADM002904', 'ADM002905', 'ADM003415', 'ADM003771', 'ADM003807', 'ADM003999', 'ADM004035', 'ADM004703', 'ADM005355', 'ADM005719', 'ADM006012', 'ADM006877', 'ADM007755', 'ADM008011', 'ADM008425', 'ADM008689')
ORDER  BY admission_id;
