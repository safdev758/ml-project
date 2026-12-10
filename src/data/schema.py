"""Shared names every stage and the app agree on. Change them here only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
FIGURES = ROOT / "reports" / "figures"
RESULTS = ROOT / "reports" / "results"

SUBTYPES = ["SIDD", "SIRD", "MOD", "MARD"]

DRUG_CLASSES = [
    "metformin",
    "sglt2",
    "glp1",
    "dpp4",
    "sulfonylurea",
    "tzd",
    "insulin",
]
DRUG_LABELS = {
    "metformin": "Metformin",
    "sglt2": "SGLT2 inhibitor",
    "glp1": "GLP-1 agonist",
    "dpp4": "DPP-4 inhibitor",
    "sulfonylurea": "Sulfonylurea",
    "tzd": "Thiazolidinedione",
    "insulin": "Insulin",
}

# Raw lab values a doctor types in the app (and that the cohort table holds).
INPUT_FIELDS = [
    "age",            # current age (years)
    "sex",            # 1 = man, 2 = woman (NHANES coding)
    "age_dx",         # age at diagnosis
    "bmi",
    "waist",          # cm
    "hba1c",          # %
    "glucose",        # fasting, mg/dL
    "insulin_lab",    # fasting serum insulin, uU/mL
    "tg",             # triglycerides, mg/dL
    "hdl",            # mg/dL
    "creatinine",     # mg/dL
    "on_insulin",     # 1 if the patient injects insulin
]

# Features the models see after feature engineering (order matters).
MODEL_FEATURES = [
    "age_dx",
    "duration",
    "bmi",
    "waist",
    "hba1c",
    "log_homa_ir",
    "homa_b",
    "tyg",
    "log_tg",
    "hdl",
    "egfr",
    "homa_missing",
]

# Features the subtype model uses (the Ahlqvist-style variables + substitutes).
SUBTYPE_FEATURES = ["age_dx", "bmi", "waist", "hba1c", "log_homa_ir", "homa_b", "tyg", "homa_missing"]

# Context for the bandit = all model features + 4 subtype probabilities.
CONTEXT_DIM = len(MODEL_FEATURES) + len(SUBTYPES) + 1  # +1 bias term

for p in (RAW, INTERIM, PROCESSED, MODELS, FIGURES, RESULTS):
    p.mkdir(parents=True, exist_ok=True)
