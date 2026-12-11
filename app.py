import re
from pathlib import Path
import streamlit as st
import pandas as pd
from google import genai
from checks import run_edit_checks
from sae_reconcile import get_synthetic_sae_data, run_sae_reconciliation
from rbqm_kri import get_synthetic_kri_data, evaluate_site_kris
from uat_runner import run_uat_suite

st.set_page_config(page_title="Non-GxP CDM Co-Pilot", layout="wide")

st.title("Non-GxP Clinical Data Management (CDM) Co-Pilot")
st.warning(
    "**COMPLIANCE BOUNDARY:** This is an assistive, non-validated prototype for training, "
    "portfolio demonstration, and **synthetic/dummy data only**. Do not upload Protected Health "
    "Information (PHI), real patient identifiers, or confidential sponsor trial data."
)

# Mandatory Gatekeeper Checkbox
consent = st.checkbox(
    "I confirm that any data I upload or enter is 100% synthetic/anonymized and contains no real patient or sponsor data."
)

if not consent:
    st.info("Please check the confirmation box above to unlock the workspace.")
    st.stop()


def contains_basic_pii(df: pd.DataFrame) -> bool:
    """Basic assistive regex check to flag obvious emails or 10-digit phone numbers."""
    email_pattern = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    phone_pattern = re.compile(r"\b\d{10}\b")
    for col in df.select_dtypes(include=["object", "string"]).columns:
        series_str = df[col].astype(str)
        if (
            series_str.str.contains(email_pattern, regex=True).any()
            or series_str.str.contains(phone_pattern, regex=True).any()
        ):
            return True
    return False


# Sidebar Configuration (Automatically loads GEMINI_API_KEY from Streamlit Secrets)
with st.sidebar:
    st.header("Settings")
    try:
        secret_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    except Exception:
        secret_key = ""

    custom_key = st.text_input(
        "Override Gemini API Key (Optional)",
        type="password",
        help="Leave blank to use the built-in app key, or paste your own Gemini API key.",
    ).strip()

    api_key = custom_key if custom_key else secret_key
    if api_key:
        st.caption("Gemini API key loaded and ready.")

    model_name = st.text_input("Gemini Model", value="gemini-3.5-flash-lite").strip()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1. SDTM Edit Checks",
    "2. AI Query Drafter",
    "3. SAE Reconciliation",
    "4. RBQM Site KRIs",
    "5. UAT Execution Log",
])

# --- TAB 1: DETERMINISTIC ENGINE + HUMAN REVIEW ---
with tab1:
    st.subheader("Step A: Load Synthetic SDTM Domains (DM, AE & CM)")
    data_source = st.radio(
        "Choose dataset source:",
        ["Use Built-in Synthetic Sample Data", "Upload Custom Synthetic CSVs"],
        horizontal=True,
        key="tab1_source",
    )

    dm_df, ae_df, cm_df = None, None, None

    if data_source == "Use Built-in Synthetic Sample Data":
        base_dir = Path(__file__).resolve().parent
        dm_path = base_dir / "sample_data" / "dm_synthetic.csv"
        ae_path = base_dir / "sample_data" / "ae_synthetic.csv"
        cm_path = base_dir / "sample_data" / "cm_synthetic.csv"

        if dm_path.exists() and ae_path.exists():
            dm_df = pd.read_csv(dm_path)
            ae_df = pd.read_csv(ae_path)
        else:
            dm_df = pd.DataFrame({
                "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-004"],
                "RFICDTC": ["2026-01-10", "2026-01-15", "2026-02-01", "2026-02-10"],
            })
            ae_df = pd.DataFrame({
                "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-004", "SYN-004"],
                "AETERM": ["Headache", "Nausea", "Fatigue", "Dizziness", "Fever"],
                "AESTDTC": ["2026-01-12", "2026-01-10", "2026-02-05", "2026-02-12", "2026-02"],
                "AEENDTC": ["2026-01-13", "2026-01-12", "2026-02-03", "2026-02-14", "2026-02-18"],
                "AESEV": ["MILD", "MODERATE", "MILD", "", "SEVERE"],
            })

        if cm_path.exists():
            cm_df = pd.read_csv(cm_path)
        else:
            cm_df = pd.DataFrame({
                "USUBJID": ["SYN-001", "SYN-002", "SYN-003"],
                "CMTRT": ["Paracetamol", "Ibuprofen", "Cetirizine"],
                "CMINDC": ["Headache", "Back Pain", "Allergy"],
                "CMSTDTC": ["2026-01-12", "2026-01-16", "2026-01-20"],
            })
    else:
        col1, col2, col3 = st.columns(3)
        with col1:
            dm_file = st.file_uploader("Upload Synthetic DM.csv", type=["csv"])
        with col2:
            ae_file = st.file_uploader("Upload Synthetic AE.csv", type=["csv"])
        with col3:
            cm_file = st.file_uploader("Optional: Upload Synthetic CM.csv", type=["csv"])

        if dm_file and ae_file:
            dm_df = pd.read_csv(dm_file)
            ae_df = pd.read_csv(ae_file)
            if cm_file:
                cm_df = pd.read_csv(cm_file)

    if dm_df is not None and ae_df is not None:
        pii_detected = contains_basic_pii(dm_df) or contains_basic_pii(ae_df)
        if cm_df is not None:
            pii_detected = pii_detected or contains_basic_pii(cm_df)

        if pii_detected:
            st.error("Upload blocked: Possible email address or phone number detected. Use anonymized synthetic data only.")
            st.stop()

        with st.expander("Preview Loaded Synthetic Data"):
            c1, c2, c3 = st.columns(3)
            c1.write("**DM Domain**")
            c1.dataframe(dm_df, use_container_width=True)
            c2.write("**AE Domain**")
            c2.dataframe(ae_df, use_container_width=True)
            c3.write("**CM Domain**")
            if cm_df is not None:
                c3.dataframe(cm_df, use_container_width=True)
            else:
                c3.info("No CM dataset uploaded (CM checks skipped).")

        st.subheader("Step B: Run Deterministic Edit Checks & Review Draft Queries")
        flags_df = run_edit_checks(dm_df, ae_df, cm_df)

        if flags_df.empty:
            st.success("No discrepancies flagged by the active edit checks.")
        else:
            st.write(f"**{len(flags_df)} discrepancies flagged.** Review, edit text if needed, and select queries to approve:")
            flags_df.insert(0, "Approve", True)

            edited_df = st.data_editor(
                flags_df,
                use_container_width=True,
                num_rows="fixed",
                disabled=["Check_ID", "Domain", "USUBJID", "Record", "Discrepancy"],
            )

            approved_df = edited_df[edited_df["Approve"] == True].drop(columns=["Approve"])

            st.download_button(
                label=f"Download Approved Query Log ({len(approved_df)} queries)",
                data=approved_df.to_csv(index=False).encode("utf-8"),
                file_name="approved_cdm_query_log.csv",
                mime="text/csv",
            )

# --- TAB 2: OPTIONAL AI RE-QUERY DRAFTER ---
with tab2:
    st.subheader("Assistive Non-Leading Query / Re-Query Drafter")
    st.caption("Use this for complex cross-domain discrepancies or inadequate site responses. Use anonymized placeholders only.")

    discrepancy_input = st.text_area(
        "Describe the discrepancy or previous site response (NO real Subject IDs or PHI):",
        placeholder="Example: Concomitant medication Paracetamol (start 2026-02-10) has indication 'Headache', but no Adverse Event or Medical History entry for Headache exists.",
    )
    char_limit = st.number_input("Target character limit", min_value=100, max_value=500, value=250, step=25)

    if st.button("Draft Non-Leading Query"):
        if not api_key:
            st.warning("Please enter a Gemini API key in the left sidebar to run the AI drafter.")
        elif not discrepancy_input.strip():
            st.warning("Please enter a discrepancy description first.")
        else:
            prompt = (
                "Role: Clinical Data Management assistant.\n"
                f"Task: Draft 1 standard non-leading site query (under {char_limit} characters) and 1 concise "
                "version (under 150 characters) for the discrepancy below.\n"
                f"Context: {discrepancy_input}\n"
                "Constraints: Follow GCP non-leading query principles. State the observed discrepancy neutrally "
                "and ask the site to review source documentation and clarify or update as appropriate. "
                "Do not suggest which value is wrong or tell the site what specific change to make."
            )
            try:
                client = genai.Client(api_key=api_key)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                st.markdown("### Suggested Drafts (Verify Before Use)")
                st.write(response.text)
            except Exception as e:
                st.error(f"API call failed: {e}")

# --- TAB 3: AUTOMATED EDC vs. SAFETY SAE RECONCILIATION ---
with tab3:
    st.subheader("Automated EDC vs. Safety Database SAE Reconciliation")
    sae_source = st.radio(
        "Choose SAE dataset source:",
        ["Use Built-in Synthetic SAE Extracts", "Upload Custom Synthetic EDC & Safety CSVs"],
        horizontal=True,
        key="tab3_source",
    )

    edc_sae_df, safety_sae_df = None, None

    if sae_source == "Use Built-in Synthetic SAE Extracts":
        edc_sae_df, safety_sae_df = get_synthetic_sae_data()
    else:
        sc1, sc2 = st.columns(2)
        with sc1:
            edc_file = st.file_uploader("Upload Synthetic EDC_SAE.csv (USUBJID, AETERM, AESTDTC, AESEV, AEOUT)", type=["csv"])
        with sc2:
            saf_file = st.file_uploader("Upload Synthetic Safety_SAE.csv (USUBJID, AETERM, AESTDTC, AESEV, AEOUT)", type=["csv"])
        if edc_file and saf_file:
            edc_sae_df = pd.read_csv(edc_file)
            safety_sae_df = pd.read_csv(saf_file)

    if edc_sae_df is not None and safety_sae_df is not None:
        if contains_basic_pii(edc_sae_df) or contains_basic_pii(safety_sae_df):
            st.error("Upload blocked: Possible email address or phone number detected.")
            st.stop()

        with st.expander("Preview EDC & Safety SAE Extracts"):
            c1, c2 = st.columns(2)
            c1.write("**EDC SAE Extract**")
            c1.dataframe(edc_sae_df, use_container_width=True)
            c2.write("**Safety Database Extract**")
            c2.dataframe(safety_sae_df, use_container_width=True)

        recon_df = run_sae_reconciliation(edc_sae_df, safety_sae_df)
        if recon_df.empty:
            st.success("Zero discrepancies found between EDC and Safety Database extracts.")
        else:
            st.write(f"**{len(recon_df)} SAE reconciliation discrepancies identified:**")
            st.dataframe(recon_df, use_container_width=True)
            st.download_button(
                label="Download SAE Reconciliation Log (CSV)",
                data=recon_df.to_csv(index=False).encode("utf-8"),
                file_name="sae_reconciliation_log.csv",
                mime="text/csv",
            )

# --- TAB 4: RBQM SITE KRI TRACKER ---
with tab4:
    st.subheader("Risk-Based Quality Management (RBQM) — Site KRI Tracker")
    kri_source = st.radio(
        "Choose site metrics source:",
        ["Use Built-in Synthetic Site Metrics", "Upload Custom Synthetic Site Metrics CSV"],
        horizontal=True,
        key="tab4_source",
    )

    site_df = None
    if kri_source == "Use Built-in Synthetic Site Metrics":
        site_df = get_synthetic_kri_data()
    else:
        kri_file = st.file_uploader(
            "Upload Site Metrics CSV (SITEID, Enrolled_Subjects, Open_Queries, Queries_Over_14_Days, Median_Entry_Lag_Days, Protocol_Deviations)",
            type=["csv"],
        )
        if kri_file:
            site_df = pd.read_csv(kri_file)

    if site_df is not None:
        if contains_basic_pii(site_df):
            st.error("Upload blocked: Possible email address or phone number detected.")
            st.stop()

        kc1, kc2, kc3 = st.columns(3)
        with kc1:
            q_rate_t = st.number_input("Max Open Queries / Subject", min_value=0.1, max_value=10.0, value=1.5, step=0.1)
        with kc2:
            aging_t = st.number_input("Max Aged Queries >14d (%)", min_value=5.0, max_value=100.0, value=30.0, step=5.0)
        with kc3:
            lag_t = st.number_input("Max Data Entry Lag (Days)", min_value=1.0, max_value=30.0, value=5.0, step=0.5)

        kri_results = evaluate_site_kris(site_df, q_rate_t, aging_t, lag_t)
        st.dataframe(kri_results, use_container_width=True)

        st.download_button(
            label="Download Site KRI Risk Report (CSV)",
            data=kri_results.to_csv(index=False).encode("utf-8"),
            file_name="rbqm_site_kri_report.csv",
            mime="text/csv",
        )

# --- TAB 5: AUTOMATED UAT EXECUTION LOG ---
with tab5:
    st.subheader("Edit-Check User Acceptance Testing (UAT) Verification")
    st.caption(
        "Executes deterministic Trigger and Clean test scenarios against checks.py to verify rule logic "
        "(Non-GxP portfolio demonstration)."
    )

    uat_df = run_uat_suite()
    passed_count = int((uat_df["UAT_Status"] == "PASS").sum())
    total_count = len(uat_df)

    if passed_count == total_count:
        st.success(f"UAT Suite Passed: {passed_count}/{total_count} test cases verified (1 Clean, 6 Trigger).")
    else:
        st.error(f"UAT Suite Alert: {passed_count}/{total_count} test cases passed. Review failed cases below.")

    st.dataframe(uat_df, use_container_width=True)

    st.download_button(
        label="Download UAT Execution Log (CSV)",
        data=uat_df.to_csv(index=False).encode("utf-8"),
        file_name="uat_execution_log.csv",
        mime="text/csv",
    )
    
