"""Medical feature engineering, shared by training and the app.

Input: a DataFrame with the raw INPUT_FIELDS (see schema.py).
Output: the same rows with MODEL_FEATURES added.
"""
import numpy as np
import pandas as pd

from src.data.schema import MODEL_FEATURES


def egfr_ckd_epi_2021(creatinine, age, sex):
    """CKD-EPI 2021 (race-free). creatinine in mg/dL, sex 1=man 2=woman."""
    scr = np.asarray(creatinine, dtype=float)
    age = np.asarray(age, dtype=float)
    female = np.asarray(sex) == 2
    kappa = np.where(female, 0.7, 0.9)
    alpha = np.where(female, -0.241, -0.302)
    ratio = scr / kappa
    e = 142 * np.minimum(ratio, 1) ** alpha * np.maximum(ratio, 1) ** -1.200 * 0.9938 ** age
    return np.where(female, e * 1.012, e)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for c in ["age", "age_dx", "bmi", "waist", "hba1c", "glucose", "insulin_lab", "tg", "hdl", "creatinine", "on_insulin", "sex"]:
        if c not in d:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")

    d["duration"] = (d["age"] - d["age_dx"]).clip(lower=0)

    # HOMA is invalid when insulin is injected (blood insulin is partly the injected one)
    valid = (d["on_insulin"].fillna(0) != 1) & d["insulin_lab"].notna() & d["glucose"].notna()
    homa_ir = d["glucose"] * d["insulin_lab"] / 405
    denom = d["glucose"] - 63
    homa_b = np.where(denom > 0, 360 * d["insulin_lab"] / denom, np.nan)
    d["log_homa_ir"] = np.where(valid, np.log1p(homa_ir), np.nan)
    d["homa_b"] = np.where(valid, homa_b, np.nan)
    d["homa_missing"] = d["log_homa_ir"].isna().astype(float)

    d["tyg"] = np.log(d["tg"] * d["glucose"] / 2)
    d["log_tg"] = np.log1p(d["tg"])
    d["egfr"] = egfr_ckd_epi_2021(d["creatinine"], d["age"], d["sex"])

    # physiologically impossible values -> missing
    d.loc[(d["bmi"] < 12) | (d["bmi"] > 80), "bmi"] = np.nan
    d.loc[(d["hba1c"] < 3) | (d["hba1c"] > 20), "hba1c"] = np.nan
    d.loc[(d["homa_b"] < 0) | (d["homa_b"] > 2000), "homa_b"] = np.nan
    d["homa_b"] = np.log1p(d["homa_b"])  # strongly skewed
    return d


def feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    return add_features(df)[MODEL_FEATURES]
