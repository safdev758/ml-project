"""Prepare everything the RL stage and the app need, from the NHANES cohort.

Usage:  python -m src.rl.setup
Output: models/context.joblib       context builder
        models/warm_start.npz       ridge prior from 2000 simulated random-policy visits
        models/popularity.joblib    baseline: most prescribed drug class per subtype (NHANES)
        models/policies/policy_v1.joblib   first policy (warm start only)
"""
import joblib
import numpy as np
import pandas as pd

from src.data.schema import PROCESSED, MODELS, DRUG_CLASSES, SUBTYPES
from src.rl.context import ContextBuilder
from src.rl.policies import N_ACTIONS, LinUCB, FixedPolicy
from src.rl.safety import apply_rules, DEFAULT_RULES
from src.rl.simulator import p_correct, SimulatedDoctor

POLICY_DIR = MODELS / "policies"
POLICY_DIR.mkdir(exist_ok=True)
PRIOR_WEIGHT = 0.2


def cohort_contexts(split="train"):
    df = pd.read_parquet(PROCESSED / f"cohort_{split}.parquet")
    sub = joblib.load(MODELS / "subtype_model.joblib")
    probs = sub.predict_proba(df)
    return df, probs


def allowed_masks(df):
    return np.stack([apply_rules({"egfr": e}, DEFAULT_RULES)[0] for e in df["egfr"].to_numpy()])


def main(n_warm=2000, seed=0):
    df, probs = cohort_contexts("train")
    ctx = ContextBuilder().fit(df)
    joblib.dump(ctx, MODELS / "context.joblib")
    X = ctx.transform(df, probs)
    allowed = allowed_masks(df)
    true_p = p_correct(probs, df["egfr"], df["bmi"])

    # warm start: random allowed drug, simulated mark
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(df), n_warm)
    acts = np.array([rng.choice(np.where(allowed[i])[0]) for i in idx])
    rew = SimulatedDoctor(seed).mark(true_p[idx], acts)
    d = X.shape[1]
    A = np.zeros((N_ACTIONS, d, d))
    b = np.zeros((N_ACTIONS, d))
    for a in range(N_ACTIONS):
        m = acts == a
        A[a] = X[idx][m].T @ X[idx][m]
        b[a] = X[idx][m].T @ rew[m]
    np.savez(MODELS / "warm_start.npz", A=A, b=b)
    prior = {"A": A, "b": b}

    # popularity baseline from real NHANES prescriptions
    sub = probs.argmax(1)
    by_subtype = {}
    for k in range(len(SUBTYPES)):
        rates = df.loc[sub == k, [f"rx_{c}" for c in DRUG_CLASSES]].mean().to_numpy()
        by_subtype[k] = list(np.argsort(-rates))
        print(f"  most prescribed for {SUBTYPES[k]}: {[DRUG_CLASSES[i] for i in by_subtype[k][:3]]}")
    joblib.dump(FixedPolicy(by_subtype, ctx.subtype_slice), MODELS / "popularity.joblib")

    v1 = LinUCB(alpha=0.5, lam=1.0, prior=prior, prior_weight=PRIOR_WEIGHT).fit(np.zeros((0, d)), [], [])
    joblib.dump(v1, POLICY_DIR / "policy_v1.joblib")
    print(f"context dim {d}; warm start from {n_warm} simulated visits; policy v1 saved")


if __name__ == "__main__":
    main()
