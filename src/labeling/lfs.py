"""Stage 2a: labelling functions (LFs).

Each LF encodes one published characteristic of a subtype as a rule. It votes for a
subtype or ABSTAINs (-1). Thresholds are percentiles of the TRAINING cohort, so the
same numbers are reused on the test cycle and in the app.

Every LF exists in a strict and a loose version (percentiles moved by 10 points).
"""
import numpy as np
import pandas as pd

from src.data.schema import SUBTYPES

ABSTAIN = -1
S = {name: i for i, name in enumerate(SUBTYPES)}

# (name, subtype, conditions). A condition is (feature, op, threshold) where threshold
# is ("p", percentile) or ("abs", value).
LF_SPECS = [
    ("sidd_homab", "SIDD", [("homa_b", "<", ("p", 25)), ("hba1c", ">", ("p", 66))]),
    ("sidd_lean_insulin", "SIDD", [("on_insulin", "==", ("abs", 1)), ("bmi", "<", ("p", 50)), ("age_dx", "<", ("abs", 50))]),
    ("sidd_hba1c_lean", "SIDD", [("homa_missing", "==", ("abs", 1)), ("hba1c", ">", ("p", 75)), ("bmi", "<", ("p", 50))]),
    ("sird_homair", "SIRD", [("log_homa_ir", ">", ("p", 75))]),
    ("sird_tyg", "SIRD", [("tyg", ">", ("p", 75)), ("bmi", ">", ("p", 50))]),
    ("mod_obese_young", "MOD", [("bmi", ">", ("p", 66)), ("age_dx", "<", ("p", 50)), ("log_homa_ir", "<=", ("p", 75))]),
    ("mod_waist", "MOD", [("waist", ">", ("p", 75)), ("hba1c", "<", ("p", 50)), ("age_dx", "<", ("p", 50))]),
    ("mard_old", "MARD", [("age_dx", ">", ("p", 66)), ("hba1c", "<", ("p", 50))]),
    ("mard_mild", "MARD", [("age_dx", ">", ("p", 50)), ("bmi", "<", ("p", 66)), ("log_homa_ir", "<", ("p", 50)), ("hba1c", "<", ("p", 66))]),
]


def _shift(op, p, version):
    """strict = more extreme percentile, loose = less extreme."""
    d = 10 if version == "strict" else -10
    if op in (">", ">="):
        return min(95, p + d)
    if op in ("<", "<="):
        return max(5, p - d)
    return p


class LabelingFunctions:
    def __init__(self, version: str = "strict"):
        assert version in ("strict", "loose")
        self.version = version

    def fit(self, df: pd.DataFrame):
        self.thresholds_ = {}
        for name, _, conds in LF_SPECS:
            for feat, op, (kind, val) in conds:
                key = (name, feat, op)
                if kind == "p":
                    p = _shift(op, val, self.version)
                    self.thresholds_[key] = float(np.nanpercentile(df[feat], p))
                else:
                    self.thresholds_[key] = float(val)
        return self

    @property
    def names(self):
        return [f"{n}_{self.version}" for n, _, _ in LF_SPECS]

    def apply(self, df: pd.DataFrame) -> np.ndarray:
        L = np.full((len(df), len(LF_SPECS)), ABSTAIN, dtype=int)
        for j, (name, sub, conds) in enumerate(LF_SPECS):
            ok = np.ones(len(df), dtype=bool)
            for feat, op, _ in conds:
                x = df[feat].to_numpy(dtype=float)
                t = self.thresholds_[(name, feat, op)]
                with np.errstate(invalid="ignore"):
                    if op == ">":
                        c = x > t
                    elif op == ">=":
                        c = x >= t
                    elif op == "<":
                        c = x < t
                    elif op == "<=":
                        c = x <= t
                    else:
                        c = x == t
                ok &= np.nan_to_num(c, nan=False).astype(bool) & ~np.isnan(x)
            L[ok, j] = S[sub]
        return L


def lf_summary(L: np.ndarray, names) -> pd.DataFrame:
    """Coverage, overlap and conflict per LF (the table for the report)."""
    voted = L != ABSTAIN
    n_votes = voted.sum(1)
    rows = []
    for j, n in enumerate(names):
        v = voted[:, j]
        others = [k for k in range(L.shape[1]) if k != j]
        overlap = v & (voted[:, others].sum(1) > 0)
        conflict = np.zeros(len(L), dtype=bool)
        for k in others:
            conflict |= v & voted[:, k] & (L[:, k] != L[:, j])
        rows.append({"lf": n, "coverage": v.mean(), "overlap": overlap.mean(), "conflict": conflict.mean()})
    out = pd.DataFrame(rows)
    out.loc[len(out)] = {"lf": "ANY", "coverage": (n_votes > 0).mean(), "overlap": (n_votes > 1).mean(), "conflict": np.nan}
    return out.round(3)
