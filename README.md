# Non-GxP Clinical Data Management (CDM) Co-Pilot

**Live Interactive App:** [https://cdm-copilot-prototype.streamlit.app](https://cdm-copilot-prototype.streamlit.app)  
**Author:** Rajan Singh ([GitHub](https://github.com/rajansingh-bio) | [LinkedIn](https://www.linkedin.com/in/rajan-singh-84915637a))

A portable, browser-based Clinical Data Management (CDM) workbench built with Python (`pandas`) and Streamlit. It pairs a deterministic rule-based validation engine with human-in-the-loop query approval, automated UAT verification, and optional LLM-assisted non-leading query drafting.

---

## Core Workbench Modules

1. **SDTM Cross-Domain Edit Checks (`DM`, `AE`, `CM`):**
   - `EC-DM-AE-01`: Flags Adverse Event start dates (`AESTDTC`) prior to Informed Consent (`RFICDTC`).
   - `EC-AE-02`: Flags Adverse Event end dates (`AEENDTC`) prior to start dates (`AESTDTC`).
   - `EC-AE-03`: Flags missing Adverse Event severity (`AESEV`).
   - `EC-AE-04`: Flags partial ISO 8601 dates (e.g., `YYYY-MM`) for site verification.
   - `EC-CM-AE-01`: Reconciles Concomitant Medication indications (`CMINDC`) against reported `AETERM` records.
   - `EC-DM-CM-02`: Flags Concomitant Medications started prior to Informed Consent (`RFICDTC`).
   - Includes inline human review (`st.data_editor`), selective approval checkboxes, and `approved_cdm_query_log.csv` export.
2. **AI Non-Leading Query / Re-Query Drafter (Optional):**
   - Assists with drafting GCP-compliant, neutral site queries and concise re-queries for complex discrepancies using anonymized placeholders.
3. **EDC vs. Safety Database SAE Reconciliation:**
   - Matches Serious Adverse Events across synthetic EDC and Safety extracts on `USUBJID` + normalized `AETERM` to flag missing records (`SAE-REC-01`, `SAE-REC-02`) and onset date, severity, or outcome mismatches (`SAE-REC-03`).
4. **Risk-Based Quality Management (RBQM) — Site KRI Tracker:**
   - Evaluates site-level Key Risk Indicators (open queries per subject, aged queries >14 days, and median data entry lag) against configurable thresholds to classify sites into **Green**, **Amber**, or **Red** risk tiers.
5. **Automated UAT Execution Log:**
   - Runs a 7-case Trigger vs. Clean User Acceptance Testing suite (`uat_runner.py`) against `checks.py` and exports a timestamped `uat_execution_log.csv`.

---

## Repository Structure

```text
cdm-copilot-prototype/
├── app.py                # 5-tab Streamlit UI, PII regex gatekeeper & human-in-the-loop controls
├── checks.py             # Deterministic SDTM edit-check engine (DM, AE, CM)
├── sae_reconcile.py      # EDC vs. Safety SAE reconciliation engine
├── rbqm_kri.py           # Site-level RBQM Key Risk Indicator scoring module
├── uat_runner.py         # Automated Trigger/Clean UAT verification runner
├── requirements.txt      # Python dependencies
└── sample_data/          # Synthetic SDTM CSV extracts (dm, ae, cm)
