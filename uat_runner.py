from datetime import datetime, timezone
import pandas as pd
from checks import run_edit_checks


def run_uat_suite() -> pd.DataFrame:
    """
    Executes automated Trigger and Clean UAT test cases against checks.py.
    Non-GxP portfolio demonstration of edit-check verification.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    dm_test = pd.DataFrame({
        "USUBJID": [
            "UAT-CLEAN-01",
            "UAT-TRIG-01",
            "UAT-TRIG-02",
            "UAT-TRIG-03",
            "UAT-TRIG-04",
            "UAT-TRIG-05",
        ],
        "RFICDTC": ["2026-03-01"] * 6,
    })

    ae_test = pd.DataFrame({
        "USUBJID": [
            "UAT-CLEAN-01",
            "UAT-TRIG-01",
            "UAT-TRIG-02",
            "UAT-TRIG-03",
            "UAT-TRIG-04",
        ],
        "AETERM": ["Headache", "Nausea", "Fatigue", "Dizziness", "Fever"],
        "AESTDTC": ["2026-03-05", "2026-02-25", "2026-03-10", "2026-03-06", "2026-03"],
        "AEENDTC": ["2026-03-06", "2026-02-26", "2026-03-08", "2026-03-07", "2026-03-12"],
        "AESEV": ["MILD", "MODERATE", "MILD", "", "SEVERE"],
    })

    cm_test = pd.DataFrame({
        "USUBJID": ["UAT-CLEAN-01", "UAT-TRIG-05"],
        "CMTRT": ["Paracetamol", "Ibuprofen"],
        "CMINDC": ["Headache", "Back Pain"],
        "CMSTDTC": ["2026-03-05", "2026-02-20"],
    })

    flags = run_edit_checks(dm_test, ae_test, cm_test)

    test_matrix = [
        ("UAT-01", "EC-DM-AE-01", "UAT-CLEAN-01", "Clean", "AE after consent, valid dates/severity, matching CM", False),
        ("UAT-02", "EC-DM-AE-01", "UAT-TRIG-01", "Trigger", "AE start date (2026-02-25) < RFICDTC (2026-03-01)", True),
        ("UAT-03", "EC-AE-02", "UAT-TRIG-02", "Trigger", "AE end date (2026-03-08) < start date (2026-03-10)", True),
        ("UAT-04", "EC-AE-03", "UAT-TRIG-03", "Trigger", "Missing AESEV value", True),
        ("UAT-05", "EC-AE-04", "UAT-TRIG-04", "Trigger", "Partial ISO 8601 date (2026-03)", True),
        ("UAT-06", "EC-CM-AE-01", "UAT-TRIG-05", "Trigger", "CM indication 'Back Pain' without matching AE", True),
        ("UAT-07", "EC-DM-CM-02", "UAT-TRIG-05", "Trigger", "CM start date (2026-02-20) < RFICDTC (2026-03-01)", True),
    ]

    rows = []
    for tc_id, check_id, subj, case_type, desc, expect_flag in test_matrix:
        if flags.empty:
            actual_flag = False
        else:
            matched = flags[(flags["Check_ID"] == check_id) & (flags["USUBJID"] == subj)]
            actual_flag = not matched.empty

        status = "PASS" if actual_flag == expect_flag else "FAIL"
        rows.append({
            "Test_Case_ID": tc_id,
            "Target_Check": check_id,
            "Subject_ID": subj,
            "Case_Type": case_type,
            "Scenario": desc,
            "Expected_Flag": expect_flag,
            "Actual_Flag": actual_flag,
            "UAT_Status": status,
            "Executed_At": timestamp,
        })

    return pd.DataFrame(rows)
