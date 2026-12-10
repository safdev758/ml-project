"""Rule-based safety layer applied BEFORE the policy ranks drugs.

Rules live in the app database (table safety_rules) and are edited from Settings.
A rule masks one drug class when a patient value meets a condition.
These are prototype rules: a doctor must check them before any real use.
"""
import operator

import numpy as np

from src.data.schema import DRUG_CLASSES

OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq}

DEFAULT_RULES = [
    {"drug": "metformin", "feature": "egfr", "op": "<", "value": 30.0, "message": "eGFR under 30"},
    {"drug": "sglt2", "feature": "egfr", "op": "<", "value": 20.0, "message": "eGFR under 20"},
]


def apply_rules(patient: dict, rules) -> tuple[np.ndarray, dict]:
    """Return (allowed mask over DRUG_CLASSES, {drug: reason} for masked drugs)."""
    allowed = np.ones(len(DRUG_CLASSES), bool)
    reasons = {}
    for rule in rules:
        if not rule.get("active", True):
            continue
        v = patient.get(rule["feature"])
        if v is None or (isinstance(v, float) and np.isnan(v)) or rule["drug"] not in DRUG_CLASSES:
            continue
        if OPS[rule["op"]](float(v), float(rule["value"])):
            i = DRUG_CLASSES.index(rule["drug"])
            allowed[i] = False
            reasons[rule["drug"]] = rule["message"]
    if not allowed.any():  # never leave the doctor with nothing
        allowed[:] = True
        reasons = {}
    return allowed, reasons
