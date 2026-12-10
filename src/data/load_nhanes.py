"""Stage 0: download NHANES .xpt files and merge them on SEQN.

Usage:  python -m src.data.load_nhanes
Output: data/interim/merged_train.parquet  (2017-Mar 2020, P_ files)
        data/interim/merged_test.parquet   (2015-2016, _I files)
        data/interim/rx_train.parquet, rx_test.parquet (one row per patient, drug classes)
"""
import requests
import pandas as pd

from src.data.schema import RAW, INTERIM, DRUG_CLASSES

BASE = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{name}.xpt"

CYCLES = {
    "train": {"year": 2017, "fmt": "P_{t}"},
    "test": {"year": 2015, "fmt": "{t}_I"},
}

# table -> columns kept
TABLES = {
    "DEMO": ["RIDAGEYR", "RIAGENDR", "RIDEXPRG"],
    "DIQ": ["DIQ010", "DID040", "DIQ050", "DIQ070"],
    "BMX": ["BMXBMI", "BMXWAIST"],
    "GHB": ["LBXGH"],
    "GLU": ["LBXGLU"],
    "INS": ["LBXIN"],
    "TRIGLY": ["LBXTR"],
    "HDL": ["LBDHDD"],
    "BIOPRO": ["LBXSCR"],
    "FASTQX": ["PHAFSTHR"],
}

RENAME = {
    "RIDAGEYR": "age", "RIAGENDR": "sex", "RIDEXPRG": "pregnant",
    "DIQ010": "told_diabetes", "DID040": "age_dx_raw", "DIQ050": "insulin_now", "DIQ070": "pills_now",
    "BMXBMI": "bmi", "BMXWAIST": "waist", "LBXGH": "hba1c", "LBXGLU": "glucose",
    "LBXIN": "insulin_lab", "LBXTR": "tg", "LBDHDD": "hdl", "LBXSCR": "creatinine",
    "PHAFSTHR": "fast_hours",
}

# Generic-name keywords -> drug class (combination pills count for each class they contain)
DRUG_KEYWORDS = {
    "metformin": ["METFORMIN"],
    "sulfonylurea": ["GLIPIZIDE", "GLIMEPIRIDE", "GLYBURIDE", "GLICLAZIDE"],
    "dpp4": ["SITAGLIPTIN", "LINAGLIPTIN", "SAXAGLIPTIN", "ALOGLIPTIN"],
    "sglt2": ["EMPAGLIFLOZIN", "DAPAGLIFLOZIN", "CANAGLIFLOZIN", "ERTUGLIFLOZIN"],
    "glp1": ["LIRAGLUTIDE", "DULAGLUTIDE", "SEMAGLUTIDE", "EXENATIDE", "LIXISENATIDE"],
    "tzd": ["PIOGLITAZONE", "ROSIGLITAZONE"],
    "insulin": ["INSULIN"],
}


def download(year: int, name: str):
    path = RAW / f"{name}.xpt"
    if path.exists() and path.stat().st_size > 0:
        return path
    url = BASE.format(year=year, name=name)
    print(f"  downloading {name} ...")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    path.write_bytes(r.content)
    return path


def read_xpt(path, keep):
    df = pd.read_sas(path, format="xport", encoding="latin-1")
    cols = ["SEQN"] + [c for c in keep if c in df.columns]
    missing = set(keep) - set(df.columns)
    if missing:
        print(f"  note: {path.name} has no column(s) {sorted(missing)}")
    return df[cols]


def drug_classes(rx: pd.DataFrame) -> pd.DataFrame:
    rx = rx.copy()
    rx["RXDDRUG"] = rx["RXDDRUG"].fillna("").astype(str).str.upper()
    out = pd.DataFrame({"SEQN": rx["SEQN"].unique()})
    for cls, words in DRUG_KEYWORDS.items():
        hit = rx[rx["RXDDRUG"].apply(lambda s: any(w in s for w in words))]["SEQN"].unique()
        out["rx_" + cls] = out["SEQN"].isin(hit).astype(int)
    return out[["SEQN"] + ["rx_" + c for c in DRUG_CLASSES]]


def build(split: str):
    cfg = CYCLES[split]
    print(f"[{split}] cycle {cfg['year']}")
    merged = None
    for t, keep in TABLES.items():
        name = cfg["fmt"].format(t=t)
        df = read_xpt(download(cfg["year"], name), keep)
        merged = df if merged is None else merged.merge(df, on="SEQN", how="left")
    merged = merged.rename(columns=RENAME)
    merged["SEQN"] = merged["SEQN"].astype(int)
    merged.to_parquet(INTERIM / f"merged_{split}.parquet", index=False)

    rx_name = cfg["fmt"].format(t="RXQ_RX")
    rx = read_xpt(download(cfg["year"], rx_name), ["RXDDRUG"])
    rxc = drug_classes(rx)
    rxc["SEQN"] = rxc["SEQN"].astype(int)
    rxc.to_parquet(INTERIM / f"rx_{split}.parquet", index=False)
    print(f"[{split}] {len(merged)} participants merged, {len(rxc)} with prescription rows")


if __name__ == "__main__":
    for s in CYCLES:
        build(s)
