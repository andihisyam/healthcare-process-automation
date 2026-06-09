### System Workflow

1. **Login Session**
   - The system authenticates to the hospital SIM using username & password.
   - On success, the session is stored for accessing subsequent data.

2. **Data Input**
   - **Patient Excel** is uploaded → the system extracts patient data.
   - **SEP PDF (optional)** is uploaded → the system extracts claim data and merges it with patient data.  
     > **Note:** SEP (Surat Eligibilitas Peserta) is feedback from BPJS regarding claims that have been previously submitted.
   - **Operation files (optional)** are uploaded → the system extracts surgical records for anesthesiologist matching.

3. **Audit & Adjustment**
   - If SEP data is available, the system calculates audit deductions and bank admin deductions per patient.
   - “Approved After Adjustment” values are prepared for further analysis.

4. **CPPT Processing**
   - The system calls functions to retrieve CPPT notes (inpatient or outpatient).  
     > **Note:** CPPT (Catatan Perkembangan Pasien Terintegrasi) are integrated patient progress notes used to track treatment, procedures, and doctor observations.
   - CPPT data is processed: separated into valid/pending, expanded for multiple DPJPs, and matched with operation data.

5. **Output**
   - Results are displayed in the Streamlit dashboard.
   - The final output can be downloaded as an Excel file (with sheets for CPPT, Valid, Pending, etc.).