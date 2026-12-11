import pandas as pd


def get_synthetic_kri_data() -> pd.DataFrame:
    """Returns built-in synthetic site operational metrics for RBQM KRI evaluation."""
    return pd.DataFrame({
        "SITEID": ["SITE-101", "SITE-102", "SITE-103", "SITE-104"],
        "Enrolled_Subjects": [18, 12, 22, 9],
        "Open_Queries": [6, 29, 14, 21],
        "Queries_Over_14_Days": [1, 14, 3, 11],
        "Median_Entry_Lag_Days": [2.0, 9.5, 4.0, 11.0],
        "Protocol_Deviations": [1, 5, 2, 4],
    })


def evaluate_site_kris(
    site_df: pd.DataFrame,
    query_rate_thresh: float = 1.5,
    aging_pct_thresh: float = 30.0,
    entry_lag_thresh: float = 5.0,
) -> pd.DataFrame:
    """
    Calculates site-level Key Risk Indicators (KRIs) and assigns Green / Amber / Red risk tiers.
    Thresholds are illustrative prototype defaults—actual studies define QTLs/KRIs in the RBQM plan.
    """
    df = site_df.copy()

    numeric_cols = [
        "Enrolled_Subjects",
        "Open_Queries",
        "Queries_Over_14_Days",
        "Median_Entry_Lag_Days",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    enrolled = df["Enrolled_Subjects"].replace(0, pd.NA)
    open_q = df["Open_Queries"].replace(0, pd.NA)

    df["Open_Queries_Per_Subject"] = pd.to_numeric(df["Open_Queries"] / enrolled, errors="coerce").fillna(0.0).round(2)
    df["Aged_Query_Pct"] = pd.to_numeric((df["Queries_Over_14_Days"] / open_q) * 100, errors="coerce").fillna(0.0).round(1)

    breaches = []
    risk_levels = []

    for _, row in df.iterrows():
        site_flags = []
        if row["Open_Queries_Per_Subject"] > query_rate_thresh:
            site_flags.append(f"High Query Rate ({row['Open_Queries_Per_Subject']}/subj > {query_rate_thresh})")
        if row["Aged_Query_Pct"] > aging_pct_thresh:
            site_flags.append(f"Aged Queries ({row['Aged_Query_Pct']}% > {aging_pct_thresh}%)")
        if row["Median_Entry_Lag_Days"] > entry_lag_thresh:
            site_flags.append(f"Data Entry Lag ({row['Median_Entry_Lag_Days']}d > {entry_lag_thresh}d)")

        if len(site_flags) >= 2:
            risk_levels.append("RED (High Risk)")
        elif len(site_flags) == 1:
            risk_levels.append("AMBER (Medium Risk)")
        else:
            risk_levels.append("GREEN (On Track)")

        breaches.append("; ".join(site_flags) if site_flags else "None")

    df["Risk_Tier"] = risk_levels
    df["Triggered_KRIs"] = breaches
    return df
    
