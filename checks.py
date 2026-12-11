import re
from typing import Optional
import pandas as pd


ISO_FULL_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
OUTPUT_COLUMNS = ["Check_ID", "Domain", "USUBJID", "Record", "Discrepancy", "Draft_Query"]


def run_edit_checks(
    dm_df: pd.DataFrame,
    ae_df: pd.DataFrame,
    cm_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Runs deterministic CDM edit checks across synthetic DM, AE, and optional CM domains.
    Non-GxP prototype for educational/synthetic data only.
    """
    flags = []

    dm = dm_df.copy()
    ae = ae_df.copy()
    dm["USUBJID"] = dm["USUBJID"].astype(str).str.strip()
    ae["USUBJID"] = ae["USUBJID"].astype(str).str.strip()

    # --- 1. DM + AE CHECKS ---
    merged_ae = ae.merge(dm[["USUBJID", "RFICDTC"]], on="USUBJID", how="left")
    merged_ae["RFICDTC_DT"] = pd.to_datetime(merged_ae["RFICDTC"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")
    merged_ae["AESTDTC_DT"] = pd.to_datetime(merged_ae["AESTDTC"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")
    merged_ae["AEENDTC_DT"] = pd.to_datetime(merged_ae["AEENDTC"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")

    for _, row in merged_ae.iterrows():
        subj = row["USUBJID"]
        term = "" if pd.isna(row["AETERM"]) else str(row["AETERM"]).strip()
        rfic_raw = "" if pd.isna(row["RFICDTC"]) else str(row["RFICDTC"]).strip()
        start_raw = "" if pd.isna(row["AESTDTC"]) else str(row["AESTDTC"]).strip()
        end_raw = "" if pd.isna(row["AEENDTC"]) else str(row["AEENDTC"]).strip()

        # EC-DM-AE-01: AE start date prior to Informed Consent date
        if pd.notna(row["AESTDTC_DT"]) and pd.notna(row["RFICDTC_DT"]):
            if row["AESTDTC_DT"] < row["RFICDTC_DT"]:
                flags.append({
                    "Check_ID": "EC-DM-AE-01",
                    "Domain": "AE / DM",
                    "USUBJID": subj,
                    "Record": term,
                    "Discrepancy": f"AESTDTC ({start_raw}) is prior to RFICDTC ({rfic_raw}).",
                    "Draft_Query": (
                        f"Adverse Event '{term}' start date is recorded as {start_raw}, "
                        f"which is prior to the Informed Consent date of {rfic_raw}. "
                        "Please review source documentation and clarify or update as appropriate."
                    ),
                })

        # EC-AE-02: AE end date prior to AE start date
        if pd.notna(row["AEENDTC_DT"]) and pd.notna(row["AESTDTC_DT"]):
            if row["AEENDTC_DT"] < row["AESTDTC_DT"]:
                flags.append({
                    "Check_ID": "EC-AE-02",
                    "Domain": "AE",
                    "USUBJID": subj,
                    "Record": term,
                    "Discrepancy": f"AEENDTC ({end_raw}) is prior to AESTDTC ({start_raw}).",
                    "Draft_Query": (
                        f"Adverse Event '{term}' end date ({end_raw}) is recorded prior "
                        f"to the start date ({start_raw}). Please review source records "
                        "and clarify or update the date(s) as appropriate."
                    ),
                })

        # EC-AE-03: Missing AE Severity
        if pd.isna(row["AESEV"]) or str(row["AESEV"]).strip() == "":
            flags.append({
                "Check_ID": "EC-AE-03",
                "Domain": "AE",
                "USUBJID": subj,
                "Record": term,
                "Discrepancy": "AESEV is blank.",
                "Draft_Query": (
                    f"Severity for Adverse Event '{term}' (Start Date: {start_raw}) "
                    "is missing. Please review source records and provide the missing information."
                ),
            })

        # EC-AE-04: Partial ISO 8601 Date Check
        if (start_raw and not ISO_FULL_DATE.match(start_raw)) or (end_raw and not ISO_FULL_DATE.match(end_raw)):
            flags.append({
                "Check_ID": "EC-AE-04",
                "Domain": "AE",
                "USUBJID": subj,
                "Record": term,
                "Discrepancy": f"Partial date recorded (AESTDTC='{start_raw}', AEENDTC='{end_raw}').",
                "Draft_Query": (
                    f"Adverse Event '{term}' contains an incomplete date (Start: '{start_raw}', "
                    f"End: '{end_raw}'). Please verify source records and provide the complete "
                    "date(s) or confirm if unknown."
                ),
            })

    # --- 2. OPTIONAL CM + AE + DM CHECKS ---
    if cm_df is not None and not cm_df.empty:
        cm = cm_df.copy()
        cm["USUBJID"] = cm["USUBJID"].astype(str).str.strip()
        merged_cm = cm.merge(dm[["USUBJID", "RFICDTC"]], on="USUBJID", how="left")
        merged_cm["RFICDTC_DT"] = pd.to_datetime(merged_cm["RFICDTC"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")
        merged_cm["CMSTDTC_DT"] = pd.to_datetime(merged_cm["CMSTDTC"].astype(str).str.strip(), format="%Y-%m-%d", errors="coerce")

        ae_lookup = (
            ae.dropna(subset=["USUBJID", "AETERM"])
            .groupby("USUBJID")["AETERM"]
            .apply(lambda s: {str(x).strip().lower() for x in s})
            .to_dict()
        )

        for _, row in merged_cm.iterrows():
            subj = row["USUBJID"]
            rfic_raw = "" if pd.isna(row["RFICDTC"]) else str(row["RFICDTC"]).strip()
            trt = "" if pd.isna(row["CMTRT"]) else str(row["CMTRT"]).strip()
            indc = "" if pd.isna(row["CMINDC"]) else str(row["CMINDC"]).strip()
            cm_start_raw = "" if pd.isna(row["CMSTDTC"]) else str(row["CMSTDTC"]).strip()

            # EC-CM-AE-01: CM Indication has no matching AE term for the subject
            if indc:
                subject_aes = ae_lookup.get(subj, set())
                if indc.lower() not in subject_aes:
                    flags.append({
                        "Check_ID": "EC-CM-AE-01",
                        "Domain": "CM / AE",
                        "USUBJID": subj,
                        "Record": f"{trt} ({indc})",
                        "Discrepancy": f"CMINDC '{indc}' has no matching AETERM for subject {subj}.",
                        "Draft_Query": (
                            f"Concomitant Medication '{trt}' (Start Date: {cm_start_raw}) is recorded "
                            f"with indication '{indc}', but no corresponding Adverse Event entry is present. "
                            "Please review source documentation and clarify or update the applicable form."
                        ),
                    })

            # EC-DM-CM-02: CM Start Date prior to Informed Consent
            if pd.notna(row["CMSTDTC_DT"]) and pd.notna(row["RFICDTC_DT"]):
                if row["CMSTDTC_DT"] < row["RFICDTC_DT"]:
                    flags.append({
                        "Check_ID": "EC-DM-CM-02",
                        "Domain": "CM / DM",
                        "USUBJID": subj,
                        "Record": trt,
                        "Discrepancy": f"CMSTDTC ({cm_start_raw}) is prior to RFICDTC ({rfic_raw}).",
                        "Draft_Query": (
                            f"Concomitant Medication '{trt}' start date ({cm_start_raw}) is prior to "
                            f"the Informed Consent date ({rfic_raw}). Please review source records "
                            "and clarify or update as appropriate."
                        ),
                    })

    return pd.DataFrame(flags, columns=OUTPUT_COLUMNS)
            
