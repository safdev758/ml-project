"""Loads the trained models and runs a prediction for one visit."""
import shutil
import threading

import joblib
import numpy as np
import pandas as pd

from src.data.features import add_features
from src.data.schema import MODELS, DRUG_CLASSES, SUBTYPES
from src.rl.safety import apply_rules
from app.backend.paths import POLICY_DIR

_lock = threading.Lock()
_cache = {}


def subtype_model():
    if "subtype" not in _cache:
        _cache["subtype"] = joblib.load(MODELS / "subtype_model.joblib")
    return _cache["subtype"]


def context_builder():
    if "ctx" not in _cache:
        _cache["ctx"] = joblib.load(MODELS / "context.joblib")
    return _cache["ctx"]


def warm_prior():
    if "prior" not in _cache:
        w = np.load(MODELS / "warm_start.npz")
        _cache["prior"] = {"A": w["A"], "b": w["b"]}
    return _cache["prior"]


def load_policy(path):
    with _lock:
        key = ("policy", str(path))
        if key not in _cache:
            _cache[key] = joblib.load(path)
        return _cache[key]


def install_v1():
    """Copy the warm-start policy made by src.rl.setup into the app's policy folder."""
    dst = POLICY_DIR / "policy_v1.joblib"
    if not dst.exists():
        shutil.copy(MODELS / "policies" / "policy_v1.joblib", dst)
    return dst


def age_from(birth_year, when):
    return when.year - birth_year


def predict(inputs: dict, rules, hidden_drugs, policy, policy_version, rng=None):
    """inputs: raw lab values. Returns everything the visit screen shows."""
    raw = pd.DataFrame([inputs])
    feats = add_features(raw).iloc[0]
    probs = subtype_model().predict_proba(raw)[0]
    stab = subtype_model().stability

    patient_vals = {k: (None if pd.isna(v) else float(v)) for k, v in feats.items() if isinstance(v, (int, float, np.floating, np.integer))}
    allowed, reasons = apply_rules(patient_vals, rules)
    for d in hidden_drugs:
        i = DRUG_CLASSES.index(d)
        allowed[i] = False
        reasons.setdefault(d, "hidden in Settings")
    recommendation = {
        "policy_version": policy_version,
        "context": None,
        "scores": {},
        "suggested": None,
        "propensity": None,
        "allowed": allowed.astype(int).tolist(),
        "masked": reasons,
    }
    if allowed.any():
        x = context_builder().transform(raw, probs[None, :])[0]
        rec = policy.recommend(x, allowed, rng or np.random.default_rng())
        recommendation.update(
            context=x.tolist(),
            scores={
                d: {"mean": float(np.clip(rec["mean"][i], 0, 1)), "width": float(rec["width"][i]),
                    "prob": float(rec["probs"][i])}
                for i, d in enumerate(DRUG_CLASSES)
            },
            suggested=DRUG_CLASSES[rec["action"]],
            propensity=rec["propensity"],
        )
    return {
        "features": {k: patient_vals.get(k) for k in ("egfr", "log_homa_ir", "homa_b", "tyg", "duration")},
        "subtype_probs": {s: float(p) for s, p in zip(SUBTYPES, probs)},
        "stability": stab,
        "subtype_model": subtype_model().name,
        "recommendation": recommendation,
    }
