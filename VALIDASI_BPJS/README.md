# Automated BPJS Claim Verification System

This system automates the verification of BPJS claims, providing faster and more accurate validation of patient documents. It leverages PDF extraction, clinical checks, and rule-based validation to assist hospital staff in claim processing.

> **Note:** SEP (Surat Eligibilitas Peserta) is feedback from BPJS regarding claims that have been previously submitted. It is used to verify patient eligibility and validate claim data.

## System Workflow

### 1. Login to SIM RS System
- Users provide their username and password to access the SIM RS system.  
- The system creates a session and authenticates credentials via the SIM RS server.  
- Successful login allows access to subsequent steps in claim verification.

### 2. Upload Patient PDF Files (New SEP)
- Users upload one or multiple PDF files for each patient’s claim.  
- Each PDF is temporarily stored, and critical claim information is extracted using **INA-CBG diagnosis extraction**.  
- The system checks for possible **readmission** by comparing patient ID and admission date with existing records:  
  - **Readmission detected** → patient data is stored in `readmisi_list`.  
  - **No readmission** → patient data is stored in `non_readmisi_files`.

### 3. Upload Previous SEP (For Readmitted Patients)
- For patients flagged as readmitted, the previous SEP must be uploaded.  
- The system extracts diagnosis and procedures from the previous SEP and compares them with the new SEP:  
  - Matching INA-CBG code, primary diagnosis, or any secondary diagnosis → **valid readmission**.  
  - Otherwise → **not a valid readmission**.  
- Readmission status is stored for further processing.

### 4. Comprehensive Claim Check
- Once all previous SEP files are uploaded, the system processes all patient files (both readmission and non-readmission).  
- Extracted clinical data includes INA-CBG code, description, primary & secondary diagnoses, procedures, admission & discharge dates.  
- Additional document checks are performed based on predefined rules:  
  - **Pathology (PA) check** → `cek_pa` and `status_pa_from_result`.  
  - **EKG check** → `cek_ekg` (only for cardiology-related diagnoses).  
  - **Surgical report check** → `cek_laporan_operasi`.  
  - **Chemotherapy check** → `cek_kemo`.  
  - **Ventilator check** → `cek_ventilator`.  

### 5. Claim Evaluation
- Results of each check are converted into a status:  
  - ✅ Valid → document meets the required criteria.  
  - ❌ Invalid → document does not meet the criteria.  
- Final claim validity is determined based on:  
  - Presence of all required documents → claim is valid.  
  - Valid readmission detected → claim is marked invalid.  
  - Missing any required document → claim is invalid.

### 6. Output and Download
- The final results are displayed in an interactive table with columns including SEP number, INA-CBG code, diagnoses, procedures, document check results, readmission status, inpatient indication, and claim status.  
- Users can download the results as an Excel file (`hasil_klaim_bpjs.xlsx`) for record-keeping and further analysis.