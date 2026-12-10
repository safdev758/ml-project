"""Stage 1a: select the patients (adults with type 2 diabetes, fasting subsample).

Usage:  python -m src.data.build_cohort
Output: data/processed/cohort_train.parquet, cohort_test.parquet
        reports/results/cohort_flow.json (patients removed at each step)
"""
import json
import numpy as np
import pandas as pd

from src.data.schema import INTERIM, PROCESSED, RESULTS
from src.data.features import add_features


def build(split: str) -> dict:
    df = pd.read_parquet(INTERIM / f"merged_{split}.parquet")
    flow = [("All participants", len(df))]

    df = df[df["age"] >= 20]
    flow.append(("Adults (20+)", len(df)))

    has_dm = (df["told_diabetes"] == 1) | (df["hba1c"] >= 6.5) | (df["glucose"] >= 126)
    df = df[has_dm]
    flow.append(("Has diabetes (told, HbA1c >= 6.5 or FPG >= 126)", len(df)))

    df = df[(df["fast_hours"] >= 8) & df["glucose"].notna()]
    flow.append(("Fasting subsample, 8 h or more", len(df)))

    df = df[df["pregnant"] != 1]
    flow.append(("Not pregnant", len(df)))

    # age at diagnosis: DID040 when valid, else current age (undiagnosed today)
    raw = df["age_dx_raw"]
    ok = raw.notna() & (raw < 120) & (raw <= df["age"] + 1)
    df = df.assign(age_dx=np.where(ok, raw, df["age"]))
    df = df.assign(on_insulin=(df["insulin_now"] == 1).astype(int))

    probable_t1 = (df["age_dx"] < 30) & (df["insulin_now"] == 1) & (df["pills_now"] != 1)
    df = df[~probable_t1]
    flow.append(("Probable type 1 removed", len(df)))

    rx = pd.read_parquet(INTERIM / f"rx_{split}.parquet")
    df = df.merge(rx, on="SEQN", how="left")
    rx_cols = [c for c in df.columns if c.startswith("rx_")]
    df[rx_cols] = df[rx_cols].fillna(0).astype(int)

    df = add_features(df)
    df.to_parquet(PROCESSED / f"cohort_{split}.parquet", index=False)
    print(f"[{split}]")
    for step, n in flow:
        print(f"  {n:>6}  {step}")
    return {"split": split, "flow": flow}


if __name__ == "__main__":
    out = [build("train"), build("test")]
    (RESULTS / "cohort_flow.json").write_text(json.dumps(out, indent=2))
