from typing import Tuple
import pandas as pd


RECON_COLUMNS = ["Recon_ID", "USUBJID", "AETERM", "Discrepancy_Type", "Details", "Action_Note"]


def get_synthetic_sae_data() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Returns built-in synthetic EDC SAE and Safety Database extracts for demo/testing."""
    edc_sae = pd.DataFrame({
        "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-004"],
        "AETERM": ["Pneumonia", "Myocardial Infarction", "Syncope", "Sepsis"],
        "AESTDTC": ["2026-01-15", "2026-01-20", "2026-02-04", "2026-02-12"],
        "AESEV": ["SEVERE", "LIFE THREATENING", "MODERATE", "SEVERE"],
        "AEOUT": ["RECOVERED/RESOLVED", "NOT RECOVERED/NOT RESOLVED", "RECOVERED/RESOLVED", "FATAL"],
    })

    safety_sae = pd.DataFrame({
        "USUBJID": ["SYN-001", "SYN-002", "SYN-003", "SYN-005"],
        "AETERM": ["Pneumonia", "Myocardial Infarction", "Syncope", "Anaphylaxis"],
        "AESTDTC": ["2026-01-15", "2026-01-22", "2026-02-04", "2026-02-15"],
        "AESEV": ["SEVERE", "SEVERE", "MODERATE", "LIFE THREATENING"],
        "AEOUT": ["RECOVERED/RESOLVED", "RECOVERED/RESOLVED", "RECOVERED/RESOLVED", "RECOVERED/RESOLVED"],
    })
    return edc_sae, safety_sae


def run_sae_reconciliation(edc_df: pd.DataFrame, safety_df: pd.DataFrame) -> pd.DataFrame:
    """
    Deterministic EDC vs. Safety Database SAE reconciliation.
    Matches records on USUBJID + normalized AETERM and flags missing records or field mismatches.
    """
    edc = edc_df.copy()
    saf = safety_df.copy()

    edc["USUBJID"] = edc["USUBJID"].astype(str).str.strip()
    saf["USUBJID"] = saf["USUBJID"].astype(str).str.strip()
    edc["TERM_KEY"] = edc["AETERM"].fillna("").astype(str).str.strip().str.upper()
    saf["TERM_KEY"] = saf["AETERM"].fillna("").astype(str).str.strip().str.upper()

    merged = pd.merge(
        edc,
        saf,
        on=["USUBJID", "TERM_KEY"],
        how="outer",
        suffixes=("_EDC", "_SAFETY"),
        indicator=True,
    )

    discrepancies = []

    for _, row in merged.iterrows():
        subj = row["USUBJID"]
        merge_status = row["_merge"]

        if merge_status == "left_only":
            discrepancies.append({
                "Recon_ID": "SAE-REC-01",
                "USUBJID": subj,
                "AETERM": row["AETERM_EDC"],
                "Discrepancy_Type": "Missing in Safety DB",
                "Details": f"SAE '{row['AETERM_EDC']}' (Start: {row['AESTDTC_EDC']}) exists in EDC but is missing in Safety Database.",
                "Action_Note": "Verify SAE reporting status with site / Safety team and ensure timely Safety DB entry.",
            })
        elif merge_status == "right_only":
            discrepancies.append({
                "Recon_ID": "SAE-REC-02",
                "USUBJID": subj,
                "AETERM": row["AETERM_SAFETY"],
                "Discrepancy_Type": "Missing in EDC",
                "Details": f"SAE '{row['AETERM_SAFETY']}' (Start: {row['AESTDTC_SAFETY']}) exists in Safety Database but is missing in EDC AE form.",
                "Action_Note": "Query site to review source records and enter corresponding SAE into EDC as appropriate.",
            })
        else:
            term = row["AETERM_EDC"]
            fields_to_compare = [
                ("AESTDTC", "Onset Date"),
                ("AESEV", "Severity"),
                ("AEOUT", "Outcome"),
            ]
            for col, label in fields_to_compare:
                val_edc = "" if pd.isna(row[f"{col}_EDC"]) else str(row[f"{col}_EDC"]).strip().upper()
                val_saf = "" if pd.isna(row[f"{col}_SAFETY"]) else str(row[f"{col}_SAFETY"]).strip().upper()
                if val_edc != val_saf:
                    discrepancies.append({
                        "Recon_ID": "SAE-REC-03",
                        "USUBJID": subj,
                        "AETERM": term,
                        "Discrepancy_Type": f"{label} Mismatch",
                        "Details": f"{label} differs — EDC: '{val_edc}' vs. Safety DB: '{val_saf}'.",
                        "Action_Note": f"Reconcile {label} between EDC and Safety Database against source documentation.",
                    })

    return pd.DataFrame(discrepancies, columns=RECON_COLUMNS)
    
