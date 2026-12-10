"""Simulation study for the report: does the nightly offline loop learn?

30 simulated days x 200 visits. Each night the policies are refitted offline from the logs.
Compared:
  - "nightly loop": the real system (27 candidates, off-policy evaluation, safety gate)
  - each policy family/setting refitted nightly on its own (lam = 1)
  - popularity baseline (most prescribed class per subtype in NHANES) and random
Patients are real NHANES cohort patients; marks come from the SIMULATED doctor.

Usage:  python -m src.rl.study [--days 30 --per-day 200]
Output: reports/results/rl_daily.csv, rl_ope_check.csv, rl_sessions.json + figures
"""
import argparse
import json
import time

import joblib
import numpy as np
import pandas as pd

from src.data.schema import MODELS, RESULTS, FIGURES
from src.rl import offline_session
from src.rl.policies import N_ACTIONS, EpsGreedy, LinUCB, Thompson
from src.rl.setup import cohort_contexts, allowed_masks, PRIOR_WEIGHT
from src.rl.simulator import p_correct, SimulatedDoctor


class Random:
    family = "random"

    def action_probs(self, X, allowed=None):
        M = np.asarray(allowed, float)
        return M / M.sum(1, keepdims=True)


def empty_logs(d):
    return {"X": np.zeros((0, d)), "action": np.zeros(0, int), "reward": np.zeros(0), "propensity": np.zeros(0),
            "allowed": np.zeros((0, N_ACTIONS), bool), "accepted": np.zeros(0, bool)}


def append(logs, X, a, r, p, allowed):
    logs["X"] = np.vstack([logs["X"], X])
    logs["action"] = np.concatenate([logs["action"], a])
    logs["reward"] = np.concatenate([logs["reward"], r])
    logs["propensity"] = np.concatenate([logs["propensity"], p])
    logs["allowed"] = np.vstack([logs["allowed"], allowed])
    logs["accepted"] = np.concatenate([logs["accepted"], np.ones(len(a), bool)])


def act(policy, X, allowed, rng):
    P = policy.action_probs(X, allowed)
    a = np.array([rng.choice(N_ACTIONS, p=row) for row in P])
    return a, P[np.arange(len(a)), a]


def main(days=30, per_day=200, seed=0):
    ctx = joblib.load(MODELS / "context.joblib")
    df, probs = cohort_contexts("train")
    X_all = ctx.transform(df, probs)
    allowed_all = allowed_masks(df)
    true_all = p_correct(probs, df["egfr"], df["bmi"])
    true_all = np.where(allowed_all, true_all, -1)
    oracle_all = true_all.max(1)
    w = np.load(MODELS / "warm_start.npz")
    prior = {"A": w["A"], "b": w["b"]}
    d = X_all.shape[1]

    arms = {
        "nightly loop (gated)": "loop",
        "popularity baseline": joblib.load(MODELS / "popularity.joblib"),
        "random": Random(),
    }
    for e in (0.05, 0.1, 0.2):
        arms[f"eps-greedy eps={e}"] = lambda e=e: EpsGreedy(eps=e, lam=1.0, prior=prior, prior_weight=PRIOR_WEIGHT)
    for a_ in (0.25, 0.5, 1.0):
        arms[f"LinUCB alpha={a_}"] = lambda a_=a_: LinUCB(alpha=a_, lam=1.0, prior=prior, prior_weight=PRIOR_WEIGHT)
    for v in (0.1, 0.25, 0.5):
        arms[f"Thompson v={v}"] = lambda v=v: Thompson(v=v, lam=1.0, prior=prior, prior_weight=PRIOR_WEIGHT)

    stream_rng = np.random.default_rng(seed)
    stream = [stream_rng.integers(0, len(df), per_day) for _ in range(days)]

    daily, sessions, ope_check = [], [], []
    t0 = time.time()
    for name, spec in arms.items():
        rng = np.random.default_rng(seed + 1)
        doctor = SimulatedDoctor(seed + 2)
        logs = empty_logs(d)
        if spec == "loop":
            policy = joblib.load(MODELS / "policies" / "policy_v1.joblib")
        elif callable(spec):
            policy = spec().fit(np.zeros((0, d)), [], [])
        else:
            policy = spec
        version = 1
        trained_n = 0  # v1 saw no real logs (warm start only)
        cum_regret = 0.0
        for day in range(days):
            idx = stream[day]
            X, allowed, tp = X_all[idx], allowed_all[idx], true_all[idx]
            a, p = act(policy, X, allowed, rng)
            r = doctor.mark(np.where(tp < 0, 0, tp), a)
            append(logs, X, a, r, p, allowed)
            chosen = tp[np.arange(len(a)), a]
            regret = (oracle_all[idx] - chosen).sum()
            cum_regret += regret
            daily.append({"arm": name, "day": day + 1, "expected_correct": chosen.mean(), "marked_correct": r.mean(),
                          "cum_regret": cum_regret, "version": version})
            # night: offline session
            if spec == "loop":
                res, new = offline_session.run(logs, current_policy=policy, current_trained_n=trained_n, prior=prior,
                                               prior_weight=PRIOR_WEIGHT, n_new=per_day, seed=day)
                if new is not None:
                    policy, version, trained_n = new, version + 1, len(logs["action"])
                sessions.append({"day": day + 1, "status": res["status"], "reason": res["reason"],
                                 "best": {k: res["best"][k] for k in ("family", "dr", "dr_low", "dr_high")} if res.get("best") else None,
                                 "current_dr": (res.get("current") or {}).get("dr"),
                                 "true_value_active": float((policy.action_probs(X_all, allowed_all) * np.where(true_all < 0, 0, true_all)).sum(1).mean()),
                                 "version_after": version})
                if day == days - 1:
                    for c in [c for c in res["candidates"] if not np.isnan(c["dr"])]:
                        cand = {"eps_greedy": EpsGreedy, "linucb": LinUCB, "thompson": Thompson}[c["family"]](
                            **{k: v for k, v in c.items() if k in ("eps", "alpha", "v", "lam")}, prior=prior, prior_weight=PRIOR_WEIGHT)
                        cand.fit(logs["X"], logs["action"], logs["reward"])
                        Pi = cand.action_probs(X_all, allowed_all)
                        truth = (Pi * np.where(true_all < 0, 0, true_all)).sum(1).mean()
                        ope_check.append({**{k: c.get(k) for k in ("family", "eps", "alpha", "v", "lam")},
                                          "ips": c["ips"], "snips": c["snips"], "dr": c["dr"], "true_value": truth})
            elif callable(spec):
                policy = spec().fit(logs["X"], logs["action"], logs["reward"])
        print(f"  {name:<24} final regret {cum_regret:7.1f}  last-week correct {np.mean([x['expected_correct'] for x in daily[-7:]]):.3f}  ({time.time()-t0:.0f}s)", flush=True)

    pd.DataFrame(daily).to_csv(RESULTS / "rl_daily.csv", index=False)
    pd.DataFrame(ope_check).to_csv(RESULTS / "rl_ope_check.csv", index=False)
    (RESULTS / "rl_sessions.json").write_text(json.dumps(sessions, indent=2, default=float))
    figures()


def figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = pd.read_csv(RESULTS / "rl_daily.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    for name, g in d.groupby("arm"):
        lw = 3 if "loop" in name else 1.2
        ls = "--" if name in ("random", "popularity baseline") else "-"
        axes[0].plot(g.day, g.cum_regret, lw=lw, ls=ls, label=name)
        axes[1].plot(g.day, g.expected_correct.rolling(3, min_periods=1).mean(), lw=lw, ls=ls, label=name)
    axes[0].set(title="Cumulative regret (lower is better)", xlabel="simulated day")
    axes[1].set(title="Expected share marked correct (3-day mean)", xlabel="simulated day")
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "rl_regret.png", dpi=130)

    o = pd.read_csv(RESULTS / "rl_ope_check.csv")
    if len(o):
        fig, ax = plt.subplots(figsize=(5, 5))
        for est, c in (("ips", "#A8382A"), ("snips", "#E3A73B"), ("dr", "#1D4433")):
            ax.scatter(o.true_value, o[est], s=18, c=c, label=est.upper())
        lo, hi = o[["true_value", "dr"]].min().min() - 0.02, o[["true_value", "dr"]].max().max() + 0.02
        ax.plot([lo, hi], [lo, hi], c="grey", ls="--")
        ax.set(xlabel="true value (simulator)", ylabel="offline estimate", title="Off-policy estimates vs truth")
        ax.legend()
        fig.tight_layout()
        fig.savefig(FIGURES / "rl_ope_vs_truth.png", dpi=130)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--per-day", type=int, default=200)
    a = ap.parse_args()
    main(a.days, a.per_day)
