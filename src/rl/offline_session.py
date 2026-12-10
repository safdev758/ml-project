"""The timed offline session: refit candidates on logged marks, evaluate offline, gate, promote.

The app calls run() on a schedule (default 02:00) or from the "Run session now" button.
It never touches the live database itself: the caller passes a snapshot of the logs,
in the order the marks arrived.

Fair comparison (no in-sample scores):
  * evaluation window = visits marked AFTER the current policy was trained
    (rows current_trained_n onwards); the current policy never saw them;
  * candidates are cross-fitted: each is fitted on the other folds and scored on the
    held-out fold, so every window row gets an out-of-sample score;
  * the reward model used by Doubly Robust is cross-fitted the same way;
  * the winner is then refitted on ALL logs before it is saved.
"""
import numpy as np

from src.rl.ope import reward_model, row_terms, summarise
from src.rl.policies import N_ACTIONS, candidate_grid


def run(logs: dict, current_policy=None, current_trained_n=0, prior=None, prior_weight=0.2,
        n_new=None, min_new=20, min_per_action=5, min_window=30, n_folds=5, margin=0.0, seed=0):
    """logs: dict with arrays X (n,d), action, reward, propensity, allowed (n,7), accepted.
    Returns (result dict, new policy or None)."""
    n = len(logs["action"])
    if n_new is not None and n_new < min_new:
        return {"status": "skipped", "reason": f"{n_new} new marks, under {min_new}"}, None
    if n == 0:
        return {"status": "skipped", "reason": "no marked visits yet"}, None

    X = np.asarray(logs["X"], float)
    a = np.asarray(logs["action"], int)
    r = np.asarray(logs["reward"], float)
    p = np.asarray(logs["propensity"], float)
    allowed = np.asarray(logs["allowed"], bool)
    acc = np.asarray(logs["accepted"], bool) & (p > 0)

    rng = np.random.default_rng(seed)
    fold = rng.integers(0, n_folds, n)
    window = np.zeros(n, bool)
    window[min(current_trained_n, n):] = True
    ev = window & acc                                        # rows scored for everyone
    ev_idx = np.where(ev)[0]

    # cross-fitted reward models (one per fold)
    q_fold = [reward_model(X[fold != k], a[fold != k], r[fold != k]) for k in range(n_folds)]

    rows, best, best_res = [], None, None
    for cand in candidate_grid(prior, prior_weight):
        w_all, dr_all = np.zeros(n), np.zeros(n)
        for k in range(n_folds):
            test = np.where(ev & (fold == k))[0]
            if not len(test):
                continue
            tr = fold != k
            cand.fit(X[tr], a[tr], r[tr])
            w, dr, _ = row_terms(cand, q_fold[k], X[test], a[test], r[test], p[test], allowed[test])
            w_all[test], dr_all[test] = w, dr
        res = summarise(w_all[ev_idx], r[ev_idx], dr_all[ev_idx], seed=seed)
        rows.append({**cand.describe(), **res})
        if not np.isnan(res["dr"]) and (best_res is None or res["dr"] > best_res["dr"]):
            best, best_res = cand, res

    cur_res = None
    if current_policy is not None and len(ev_idx):
        w_c, dr_c = np.zeros(n), np.zeros(n)
        for k in range(n_folds):
            test = np.where(ev & (fold == k))[0]
            if len(test):
                w, dr, _ = row_terms(current_policy, q_fold[k], X[test], a[test], r[test], p[test], allowed[test])
                w_c[test], dr_c[test] = w, dr
        cur_res = summarise(w_c[ev_idx], r[ev_idx], dr_c[ev_idx], seed=seed)

    # safety gate
    counts = np.bincount(a, minlength=N_ACTIONS)
    ever_allowed = allowed.any(0)
    thin = [i for i in range(N_ACTIONS) if ever_allowed[i] and counts[i] < min_per_action]
    reasons = []
    if len(ev_idx) < min_window:
        reasons.append(f"only {len(ev_idx)} usable marks since the current policy was trained (need {min_window})")
    if thin:
        reasons.append(f"{len(thin)} drug class(es) have fewer than {min_per_action} marked visits")
    if best_res and cur_res and not np.isnan(best_res["dr_low"]) and best_res["dr_low"] <= cur_res["dr"] + margin:
        reasons.append(f"best lower bound {best_res['dr_low']:.3f} does not beat current {cur_res['dr']:.3f}")

    result = {
        "status": "kept" if reasons else "promoted",
        "reason": "; ".join(reasons) if reasons else f"{best.family} lower bound {best_res['dr_low']:.3f} beats current {cur_res['dr'] if cur_res else float('nan'):.3f}",
        "n_logs": n, "n_new": n_new, "n_window": int(len(ev_idx)),
        "candidates": sorted(rows, key=lambda d: -(d["dr"] if not np.isnan(d["dr"]) else -1)),
        "best": {**best.describe(), **best_res} if best else None,
        "current": cur_res,
        "action_counts": counts.tolist(),
    }
    if reasons or best is None:
        return result, None
    best.fit(X, a, r)  # refit the winner on everything
    return result, best
