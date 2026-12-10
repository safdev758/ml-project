"""Stage 3: semi-supervised subtype model, full comparative study.

Grid: 2 imputers x 11 method settings x 3 confidence thresholds (tau) x 3 labelled shares.
Pre-registered selection: mean subtype stability (bootstrap Jaccard) first; within 0.02 of
the best, the simpler method wins; then macro-F1 on hidden labels.

Usage:  python -m src.semisup.train            (full grid, ~10 min on a laptop CPU)
        python -m src.semisup.train --quick    (small grid for testing)
Output: reports/results/semisup_runs.csv, semisup_choice.json, stability.json
        models/subtype_model.joblib
"""
import argparse
import json
import time
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.semi_supervised import LabelPropagation, LabelSpreading, SelfTrainingClassifier
from sklearn.svm import SVC

from src.data.preprocess import make_preprocessor
from src.data.schema import PROCESSED, RESULTS, MODELS, FIGURES, SUBTYPES, SUBTYPE_FEATURES
from src.semisup.model import SubtypeModel

warnings.filterwarnings("ignore")
K = len(SUBTYPES)
SEED = 0

METHODS = {
    "label_prop_k7": (0, lambda: LabelPropagation(kernel="knn", n_neighbors=7, max_iter=3000)),
    "label_prop_k15": (0, lambda: LabelPropagation(kernel="knn", n_neighbors=15, max_iter=3000)),
    "label_spread_a0.2": (1, lambda: LabelSpreading(kernel="knn", n_neighbors=10, alpha=0.2, max_iter=100)),
    "label_spread_a0.5": (1, lambda: LabelSpreading(kernel="knn", n_neighbors=10, alpha=0.5, max_iter=100)),
    "label_spread_a0.8": (1, lambda: LabelSpreading(kernel="knn", n_neighbors=10, alpha=0.8, max_iter=100)),
    "self_logreg_t0.75": (2, lambda: SelfTrainingClassifier(LogisticRegression(max_iter=2000, C=1.0), threshold=0.75)),
    "self_logreg_t0.9": (2, lambda: SelfTrainingClassifier(LogisticRegression(max_iter=2000, C=1.0), threshold=0.9)),
    "self_svm_t0.75": (3, lambda: SelfTrainingClassifier(SVC(probability=True, C=1.0, random_state=SEED), threshold=0.75)),
    "self_svm_t0.9": (3, lambda: SelfTrainingClassifier(SVC(probability=True, C=1.0, random_state=SEED), threshold=0.9)),
    "self_rf_t0.75": (4, lambda: SelfTrainingClassifier(RandomForestClassifier(100, min_samples_leaf=3, random_state=SEED, n_jobs=-1), threshold=0.75)),
    "self_rf_t0.9": (4, lambda: SelfTrainingClassifier(RandomForestClassifier(100, min_samples_leaf=3, random_state=SEED, n_jobs=-1), threshold=0.9)),
}


def proba_full(clf, X):
    P = clf.predict_proba(X)
    out = np.zeros((len(X), K))
    for c, k in enumerate(clf.classes_):
        if k >= 0:
            out[:, int(k)] = P[:, c]
    s = out.sum(1, keepdims=True)
    return np.divide(out, s, out=np.full_like(out, 1 / K), where=s > 0)


def ece(P, y, bins=10):
    conf, pred = P.max(1), P.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for a, b in zip(edges[:-1], edges[1:]):
        m = (conf > a) & (conf <= b)
        if m.any():
            e += m.mean() * abs((pred[m] == y[m]).mean() - conf[m].mean())
    return e


def jaccard_per_class(ref, other):
    out = []
    for k in range(K):
        a, b = ref == k, other == k
        u = (a | b).sum()
        out.append((a & b).sum() / u if u else np.nan)
    return np.array(out)


def stability(make, X, y, ref_pred, B, rng):
    scores = []
    n = len(X)
    for _ in range(B):
        idx = rng.integers(0, n, n)
        yb = y[idx]
        if (yb >= 0).sum() < 2 * K:
            continue
        clf = make().fit(X[idx], yb)
        scores.append(jaccard_per_class(ref_pred, proba_full(clf, X).argmax(1)))
    return np.nanmean(np.array(scores), 0)


def make_masks(weak, tau, frac, rng):
    conf_ok = (weak["covered"].to_numpy()) & (weak["confidence"].to_numpy() >= tau)
    idx = np.where(conf_ok)[0]
    rng.shuffle(idx)
    n_hold = int(0.2 * len(idx))
    hold, pool = idx[:n_hold], idx[n_hold:]
    n_lab = min(len(pool), int(round(frac * len(weak))))
    lab = pool[:n_lab]
    y_true = weak["weak_label"].to_numpy().astype(int)
    y = np.full(len(weak), -1)
    y[lab] = y_true[lab]
    return y, hold, y_true


def main(quick=False):
    tr = pd.read_parquet(PROCESSED / "cohort_train.parquet")
    te = pd.read_parquet(PROCESSED / "cohort_test.parquet")
    wtr = pd.read_parquet(PROCESSED / "weak_labels_train.parquet")
    wte = pd.read_parquet(PROCESSED / "weak_labels_test.parquet")
    assert (tr.SEQN.values == wtr.SEQN.values).all()

    imputers = ["mice"] if quick else ["mice", "knn"]
    methods = dict(list(METHODS.items())[::4]) if quick else METHODS
    taus = [0.7] if quick else [0.6, 0.7, 0.8]
    fracs = [0.1] if quick else [0.05, 0.10, 0.30]
    B = 4 if quick else 10

    pre = {imp: make_preprocessor(imp).fit(tr[SUBTYPE_FEATURES]) for imp in imputers}
    Xtr = {imp: pre[imp].transform(tr[SUBTYPE_FEATURES]) for imp in imputers}
    Xte = {imp: pre[imp].transform(te[SUBTYPE_FEATURES]) for imp in imputers}

    rows = []
    t0 = time.time()
    for imp in imputers:
        for tau in taus:
            for frac in fracs:
                rng = np.random.default_rng(SEED)
                y, hold, y_true = make_masks(wtr, tau, frac, rng)
                te_ok = wte["covered"].to_numpy() & (wte["confidence"].to_numpy() >= tau)
                for mname, (rank, make) in methods.items():
                    clf = make().fit(Xtr[imp], y)
                    P = proba_full(clf, Xtr[imp])
                    pred = P.argmax(1)
                    stab = stability(make, Xtr[imp], y, pred, B, np.random.default_rng(SEED + 1))
                    Ph = P[hold]
                    yh = y_true[hold]
                    onehot = np.eye(K)[yh]
                    Pte = proba_full(clf, Xte[imp])
                    rows.append({
                        "imputer": imp, "tau": tau, "labelled_share": frac, "method": mname, "simplicity": rank,
                        "n_labelled": int((y >= 0).sum()), "n_hidden": len(hold),
                        "stability_mean": float(np.nanmean(stab)),
                        **{f"stab_{s}": float(stab[k]) for k, s in enumerate(SUBTYPES)},
                        "macro_f1_hidden": f1_score(yh, Ph.argmax(1), average="macro", labels=range(K), zero_division=0),
                        "brier_hidden": float(((Ph - onehot) ** 2).sum(1).mean()),
                        "ece_hidden": float(ece(Ph, yh)),
                        "transfer_agreement": float((Pte[te_ok].argmax(1) == wte["weak_label"].to_numpy()[te_ok]).mean()),
                        **{f"share_{s}": float((pred == k).mean()) for k, s in enumerate(SUBTYPES)},
                    })
                print(f"  {imp} tau={tau} frac={frac}: done ({time.time() - t0:.0f}s)", flush=True)

    res = pd.DataFrame(rows).round(4)
    res.to_csv(RESULTS / "semisup_runs.csv", index=False)

    # pre-registered selection
    best_stab = res.stability_mean.max()
    cands = res[res.stability_mean >= best_stab - 0.02].sort_values(["simplicity", "macro_f1_hidden"], ascending=[True, False])
    win = cands.iloc[0]
    print("\nTop 8 by stability:")
    print(res.sort_values("stability_mean", ascending=False).head(8)[["imputer", "tau", "labelled_share", "method", "stability_mean", "macro_f1_hidden", "ece_hidden", "transfer_agreement"]].to_string(index=False))
    print(f"\nChosen: {win.method}, imputer={win.imputer}, tau={win.tau}, share={win.labelled_share}")

    # final model: same configuration, every confident patient labelled (no hold-out)
    imp, tau, mname = win.imputer, float(win.tau), win.method
    make = METHODS[mname][1]
    conf_ok = wtr["covered"].to_numpy() & (wtr["confidence"].to_numpy() >= tau)
    idx = np.where(conf_ok)[0]
    rng = np.random.default_rng(SEED)
    rng.shuffle(idx)
    n_lab = min(len(idx), int(round(float(win.labelled_share) * len(wtr))))
    y = np.full(len(wtr), -1)
    y[idx[:n_lab]] = wtr["weak_label"].to_numpy().astype(int)[idx[:n_lab]]
    clf = make().fit(Xtr[imp], y)
    ref = proba_full(clf, Xtr[imp]).argmax(1)
    stab = stability(make, Xtr[imp], y, ref, 4 if quick else 30, np.random.default_rng(SEED + 2))
    stab_d = {s: round(float(stab[k]), 3) for k, s in enumerate(SUBTYPES)}
    model = SubtypeModel(pre[imp], clf, name=f"{mname} ({imp}, tau {tau}, {int(win.labelled_share*100)}% labelled)", stability=stab_d)
    joblib.dump(model, MODELS / "subtype_model.joblib")
    (MODELS / "stability.json").write_text(json.dumps(stab_d, indent=2))
    (RESULTS / "semisup_choice.json").write_text(json.dumps({**{k: (v.item() if hasattr(v, "item") else v) for k, v in win.to_dict().items()}, "final_stability": stab_d}, indent=2))
    print("Final stability per subtype:", stab_d)
    figures(res)


def figures(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fam = res.assign(family=res.method.str.extract(r"^(label_prop|label_spread|self_logreg|self_svm|self_rf)")[0])
    g = fam.groupby(["family", "labelled_share"])[["stability_mean", "macro_f1_hidden"]].mean().reset_index()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for f, d in g.groupby("family"):
        axes[0].plot(d.labelled_share * 100, d.stability_mean, marker="o", label=f)
        axes[1].plot(d.labelled_share * 100, d.macro_f1_hidden, marker="o", label=f)
    axes[0].set(title="Stability vs labelled share", xlabel="% labelled", ylabel="mean bootstrap Jaccard")
    axes[0].axhline(0.6, ls="--", c="grey")
    axes[1].set(title="Macro-F1 on hidden labels", xlabel="% labelled")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "label_efficiency.png", dpi=130)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    main(ap.parse_args().quick)
