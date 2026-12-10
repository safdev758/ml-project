"""Off-policy evaluation: how good would a policy have been, using only logged visits?

logs: X (contexts), a (action given), r (reward 0/1), p (propensity of a under the policy
that logged it), allowed (actions the safety rules allowed), accepted (the doctor gave
the suggested drug; only those rows have a known propensity and enter IPS/SNIPS/DR).

IMPORTANT: a policy must never be scored on visits it was trained on. In-sample scores
were inflated by ~0.10 in our simulation and once promoted a worse policy. offline_session
therefore uses cross-fitting (candidates) and only post-training visits (current policy).
"""
import numpy as np

from src.rl.policies import RidgeBandit


def reward_model(X, a, r, lam=1.0):
    """Direct-method model q(x, a): one ridge per action."""
    return RidgeBandit(lam=lam).fit(X, a, r)


def row_terms(policy, q, X, a, r, p, allowed):
    """Per-row IPS weight and DR term for the given rows (all assumed accepted, p > 0)."""
    pi = policy.action_probs(X, allowed)
    qhat, _ = q.mean_and_width(X)
    qhat = qhat.clip(0, 1)
    w = pi[np.arange(len(a)), a] / p
    dm = (pi * qhat).sum(1)
    dr = dm + w * (r - qhat[np.arange(len(a)), a])
    return w, dr, dm


def summarise(w, r, dr, n_boot=300, seed=0):
    out = {"n_ope": int(len(w))}
    if len(w) == 0:
        return {**out, "ips": np.nan, "snips": np.nan, "dr": np.nan, "dr_low": np.nan, "dr_high": np.nan}
    out["ips"] = float((w * r).mean())
    out["snips"] = float((w * r).sum() / w.sum()) if w.sum() > 0 else np.nan
    out["dr"] = float(dr.mean())
    if len(w) >= 10:
        rng = np.random.default_rng(seed)
        boots = [dr[rng.integers(0, len(dr), len(dr))].mean() for _ in range(n_boot)]
        out["dr_low"], out["dr_high"] = map(float, np.percentile(boots, [2.5, 97.5]))
    else:
        out["dr_low"] = out["dr_high"] = np.nan
    return out


def evaluate(policy, X, a, r, p, allowed, accepted, q=None, seed=0):
    """Plain evaluation on the given rows (use only rows the policy was NOT trained on)."""
    X, a, r, p = np.asarray(X, float), np.asarray(a, int), np.asarray(r, float), np.asarray(p, float)
    allowed, accepted = np.asarray(allowed, bool), np.asarray(accepted, bool)
    q = q or reward_model(X, a, r)
    idx = np.where(accepted & (p > 0))[0]
    w, dr, _ = row_terms(policy, q, X[idx], a[idx], r[idx], p[idx], allowed[idx])
    return summarise(w, r[idx], dr, seed=seed)
