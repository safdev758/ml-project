"""Stage 2 runner: apply LFs, compare 2 LF sets x 3 label models, keep the best.

Usage:  python -m src.labeling.run
Output: data/processed/weak_labels_{train,test}.parquet
        reports/results/lf_summary_{strict,loose}.csv, label_models.csv
        models/labeling.joblib (fitted LFs + label model, reused in Stage 3)
"""
import json
import joblib
import numpy as np
import pandas as pd

from src.data.schema import PROCESSED, RESULTS, MODELS, SUBTYPES
from src.labeling.lfs import LabelingFunctions, lf_summary
from src.labeling.label_models import MODELS as LM, leave_one_lf_out

K = len(SUBTYPES)


def main():
    tr = pd.read_parquet(PROCESSED / "cohort_train.parquet")
    te = pd.read_parquet(PROCESSED / "cohort_test.parquet")
    rows = []
    fitted = {}
    for version in ("strict", "loose"):
        lfs = LabelingFunctions(version).fit(tr)
        L = lfs.apply(tr)
        lf_summary(L, lfs.names).to_csv(RESULTS / f"lf_summary_{version}.csv", index=False)
        for name, cls in LM.items():
            lm = cls(K).fit(L)
            P = lm.predict_proba(L)
            covered = ~np.isnan(P).any(1)
            conf = np.nanmax(np.where(covered[:, None], P, 0), 1)
            score = leave_one_lf_out(name, L, K)
            rows.append({
                "lf_set": version, "label_model": name,
                "loo_agreement": round(score, 4),
                "coverage": round(covered.mean(), 3),
                "mean_confidence": round(conf[covered].mean(), 3),
                "share_conf_ge_0.7": round((conf >= 0.7).mean(), 3),
            })
            fitted[(version, name)] = (lfs, lm)
    res = pd.DataFrame(rows).sort_values("loo_agreement", ascending=False)
    res.to_csv(RESULTS / "label_models.csv", index=False)
    print(res.to_string(index=False))

    best = res.iloc[0]
    lfs, lm = fitted[(best.lf_set, best.label_model)]
    joblib.dump({"lfs": lfs, "label_model": lm, "lf_set": best.lf_set, "name": best.label_model}, MODELS / "labeling.joblib")

    for split, df in (("train", tr), ("test", te)):
        P = lm.predict_proba(lfs.apply(df))
        out = pd.DataFrame(P, columns=[f"p_{s}" for s in SUBTYPES])
        out.insert(0, "SEQN", df["SEQN"].to_numpy())
        out["covered"] = ~np.isnan(P).any(1)
        out["confidence"] = np.nanmax(np.nan_to_num(P, nan=0), 1)
        out["weak_label"] = np.where(out["covered"], np.nan_to_num(P, nan=0).argmax(1), -1)
        out.to_parquet(PROCESSED / f"weak_labels_{split}.parquet", index=False)
        dist = out[out.covered].weak_label.map(dict(enumerate(SUBTYPES))).value_counts(normalize=True).round(3)
        print(f"[{split}] covered {out.covered.mean():.1%}; weak label shares: {dist.to_dict()}")
    (RESULTS / "label_choice.json").write_text(json.dumps({"lf_set": best.lf_set, "label_model": best.label_model}))


if __name__ == "__main__":
    main()
