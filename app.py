import re
from pathlib import Path
import streamlit as st
import pandas as pd
from google import genai
from checks import run_edit_checks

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


# Sidebar Configuration
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Optional: Gemini API Key (for AI Re-Query Tab)",
        type="password",
        help="Required only if you use Tab 2 (AI Custom/Re-Query Drafter). Never stored permanently.",
    )
    model_name = st.text_input("Gemini Model", value="gemini-2.5-flash")

tab1, tab2 = st.tabs(
    ["1. Deterministic Edit Checks & Query Log", "2. AI Non-Leading Query Drafter"]
)

# --- TAB 1: DETERMINISTIC ENGINE + HUMAN REVIEW ---
with tab1:
    st.subheader("Step A: Load Synthetic SDTM Domains (DM, AE & CM)")
    data_source = st.radio(
        "Choose dataset source:",
        ["Use Built-in Synthetic Sample Data", "Upload Custom Synthetic CSVs"],
        horizontal=True,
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
            dm_df = pd.DataFrame(
                {
                    "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-004"],
                    "RFICDTC": ["2026-01-10", "2026-01-15", "2026-02-01", "2026-02-10"],
                }
            )
            ae_df = pd.DataFrame(
                {
                    "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-004", "SYN-004"],
                    "AETERM": ["Headache", "Nausea", "Fatigue", "Dizziness", "Fever"],
                    "AESTDTC": [
                        "2026-01-12",
                        "2026-01-10",
                        "2026-02-05",
                        "2026-02-12",
                        "2026-02",
                    ],
                    "AEENDTC": [
                        "2026-01-13",
                        "2026-01-12",
                        "2026-02-03",
                        "2026-02-14",
                        "2026-02-18",
                    ],
                    "AESEV": ["MILD", "MODERATE", "MILD", "", "SEVERE"],
                }
            )

        if cm_path.exists():
            cm_df = pd.read_csv(cm_path)
        else:
            cm_df = pd.DataFrame(
                {
                    "USUBJID": ["SYN-001", "SYN-002", "SYN-003"],
                    "CMTRT": ["Paracetamol", "Ibuprofen", "Cetirizine"],
                    "CMINDC": ["Headache", "Back Pain", "Allergy"],
                    "CMSTDTC": ["2026-01-12", "2026-01-16", "2026-01-20"],
                }
            )
    else:
        col1, col2, col3 = st.columns(3)
        with col1:
            dm_file = st.file_uploader(
                "Upload Synthetic DM.csv (needs USUBJID, RFICDTC)", type=["csv"]
            )
        with col2:
            ae_file = st.file_uploader(
                "Upload Synthetic AE.csv (needs USUBJID, AETERM, AESTDTC, AEENDTC, AESEV)",
                type=["csv"],
            )
        with col3:
            cm_file = st.file_uploader(
                "Optional: Upload Synthetic CM.csv (needs USUBJID, CMTRT, CMINDC, CMSTDTC)",
                type=["csv"],
            )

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
            st.error(
                "Upload blocked: Possible email address or phone number detected. Use anonymized synthetic data only."
            )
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
            st.write(
                f"**{len(flags_df)} discrepancies flagged.** Review, edit text if needed, and select queries to approve:"
            )
            flags_df.insert(0, "Approve", True)

            edited_df = st.data_editor(
                flags_df,
                use_container_width=True,
                num_rows="fixed",
                disabled=["Check_ID", "Domain", "USUBJID", "Record", "Discrepancy"],
            )

            approved_df = edited_df[edited_df["Approve"] == True].drop(
                columns=["Approve"]
            )

            st.download_button(
                label=f"Download Approved Query Log ({len(approved_df)} queries)",
                data=approved_df.to_csv(index=False).encode("utf-8"),
                file_name="approved_cdm_query_log.csv",
                mime="text/csv",
            )

# --- TAB 2: OPTIONAL AI RE-QUERY DRAFTER ---
with tab2:
    st.subheader("Assistive Non-Leading Query / Re-Query Drafter")
    st.caption(
        "Use this for complex cross-domain discrepancies or inadequate site responses. Use anonymized placeholders only."
    )

    discrepancy_input = st.text_area(
        "Describe the discrepancy or previous site response (NO real Subject IDs or PHI):",
        placeholder="Example: Concomitant medication Paracetamol (start 2026-02-10) has indication 'Headache', but no Adverse Event or Medical History entry for Headache exists.",
    )
    char_limit = st.number_input(
        "Target character limit", min_value=100, max_value=500, value=250, step=25
    )

    if st.button("Draft Non-Leading Query"):
        if not api_key:
            st.warning(
                "Please enter a Gemini API key in the left sidebar to run the AI drafter."
            )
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
                
