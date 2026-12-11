import pandas as pd


def run_edit_checks(dm_df: pd.DataFrame, ae_df: pd.DataFrame) -> pd.DataFrame:
    """
    Runs deterministic CDM edit checks across synthetic DM and AE domains.
    Non-GxP prototype for educational/synthetic data only.
    """
    flags = []

    # Merge DM informed consent date onto AE records
    merged = ae_df.merge(dm_df[["USUBJID", "RFICDTC"]], on="USUBJID", how="left")

    # Parse full ISO 8601 dates (YYYY-MM-DD); partial or invalid dates coerce to NaT
    merged["RFICDTC_DT"] = pd.to_datetime(merged["RFICDTC"], format="%Y-%m-%d", errors="coerce")
    merged["AESTDTC_DT"] = pd.to_datetime(merged["AESTDTC"], format="%Y-%m-%d", errors="coerce")
    merged["AEENDTC_DT"] = pd.to_datetime(merged["AEENDTC"], format="%Y-%m-%d", errors="coerce")

    for _, row in merged.iterrows():
        subj = row["USUBJID"]
        term = row["AETERM"]

        # EC-DM-AE-01: AE start date prior to Informed Consent date
        if pd.notna(row["AESTDTC_DT"]) and pd.notna(row["RFICDTC_DT"]):
            if row["AESTDTC_DT"] < row["RFICDTC_DT"]:
                flags.append({
                    "Check_ID": "EC-DM-AE-01",
                    "USUBJID": subj,
                    "AETERM": term,
                    "Discrepancy": f"AESTDTC ({row['AESTDTC']}) is prior to RFICDTC ({row['RFICDTC']}).",
                    "Draft_Query": (
                        f"Adverse Event '{term}' start date is recorded as {row['AESTDTC']}, "
                        f"which is prior to the Informed Consent date of {row['RFICDTC']}. "
                        "Please review source documentation and clarify or update as appropriate."
                    ),
                })

        # EC-AE-02: AE end date prior to AE start date
        if pd.notna(row["AEENDTC_DT"]) and pd.notna(row["AESTDTC_DT"]):
            if row["AEENDTC_DT"] < row["AESTDTC_DT"]:
                flags.append({
                    "Check_ID": "EC-AE-02",
                    "USUBJID": subj,
                    "AETERM": term,
                    "Discrepancy": f"AEENDTC ({row['AEENDTC']}) is prior to AESTDTC ({row['AESTDTC']}).",
                    "Draft_Query": (
                        f"Adverse Event '{term}' end date ({row['AEENDTC']}) is recorded prior "
                        f"to the start date ({row['AESTDTC']}). Please review source records "
                        "and clarify or update the date(s) as appropriate."
                    ),
                })

        # EC-AE-03: Missing AE Severity
        if pd.isna(row["AESEV"]) or str(row["AESEV"]).strip() == "":
            flags.append({
                "Check_ID": "EC-AE-03",
                "USUBJID": subj,
                "AETERM": term,
                "Discrepancy": "AESEV is blank.",
                "Draft_Query": (
                    f"Severity for Adverse Event '{term}' (Start Date: {row['AESTDTC']}) "
                    "is missing. Please review source records and provide the missing information."
                ),
            })

    return pd.DataFrame(flags)
