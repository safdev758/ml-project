"""All report figures, from the saved data and results.  Usage: python reports/make_figures.py"""
import json
import warnings

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import skew
from sklearn.decomposition import PCA

warnings.filterwarnings("ignore")
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.schema import MODEL_FEATURES, SUBTYPES, SUBTYPE_FEATURES, DRUG_CLASSES, DRUG_LABELS  # noqa: E402
from src.data.preprocess import make_preprocessor  # noqa: E402
from src.rl.simulator import B  # noqa: E402

R, P, M = ROOT / "reports" / "results", ROOT / "data" / "processed", ROOT / "models"
OUT = ROOT / "reports" / "figures" / "pdf"
OUT.mkdir(parents=True, exist_ok=True)

CEDAR, FERN, STREAM, LICHEN, POPPY, RESIN, GREY, INK, MUTED = (
    "#1D4433", "#7FA65A", "#2A6283", "#B89B4A", "#A8382A", "#E3A73B", "#B8BDB5", "#1E2823", "#5B6660")
SUB_COL = {"SIDD": STREAM, "SIRD": CEDAR, "MOD": FERN, "MARD": LICHEN}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#9AA39C", "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": INK, "axes.grid": False, "figure.dpi": 100, "savefig.dpi": 200, "legend.frameon": False,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


tr = pd.read_parquet(P / "cohort_train.parquet")
te = pd.read_parquet(P / "cohort_test.parquet")
sub_model = joblib.load(M / "subtype_model.joblib")
probs = sub_model.predict_proba(tr)
pred = probs.argmax(1)
tr["subtype"] = [SUBTYPES[i] for i in pred]
te["subtype"] = [SUBTYPES[i] for i in sub_model.predict_proba(te).argmax(1)]
hi = tr.glucose * tr.insulin_lab / 405

# 01 cohort funnel
flow = json.load(open(R / "cohort_flow.json"))
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
for ax, f, col in zip(axes, flow, (CEDAR, STREAM)):
    steps = [s for s, _ in f["flow"]][::-1]
    ns = [n for _, n in f["flow"]][::-1]
    short = ["All participants", "Adults (20+)", "Has diabetes", "Fasting 8 h or more", "Not pregnant", "Type 1 removed"][::-1]
    ax.barh(short, ns, color=[col] + [GREY] * (len(ns) - 1))
    for i, n in enumerate(ns):
        ax.text(n + max(ns) * 0.01, i, f"{n:,}", va="center", fontsize=9)
    ax.set_title(f"{'Training, 2017 to March 2020' if f['split'] == 'train' else 'Transfer test, 2015 to 2016'}: {ns[0]:,} patients")
    ax.set_xlim(0, max(ns) * 1.18)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
save(fig, "01_cohort_funnel")

# 02 skew before / after
fig, axes = plt.subplots(2, 3, figsize=(10, 5))
for j, (name, raw, t) in enumerate([("Fasting insulin (µU/mL)", tr.insulin_lab, np.log1p(tr.insulin_lab)),
                                     ("Triglycerides (mg/dL)", tr.tg, np.log1p(tr.tg)),
                                     ("HOMA-IR (non-insulin users)", hi[tr.on_insulin == 0], tr.log_homa_ir)]):
    raw, t = raw.dropna(), t.dropna()
    axes[0, j].hist(raw, bins=40, color=GREY, edgecolor="white", linewidth=0.4)
    axes[0, j].set_title(f"{name}\nraw, skewness {skew(raw):.2f}", fontsize=9.5)
    axes[1, j].hist(t, bins=40, color=CEDAR, edgecolor="white", linewidth=0.4)
    axes[1, j].set_title(f"after log1p, skewness {skew(t):.2f}", fontsize=9.5)
    for a in axes[:, j]:
        a.set_yticks([])
save(fig, "02_skew_before_after")

# 03 key clinical distributions
fig, axes = plt.subplots(1, 4, figsize=(10, 2.6))
for ax, (c, lab, col) in zip(axes, [("age_dx", "Age at diagnosis (years)", CEDAR), ("bmi", "BMI (kg/m²)", FERN),
                                     ("hba1c", "HbA1c (%)", STREAM), ("egfr", "eGFR (mL/min/1.73 m²)", LICHEN)]):
    x = tr[c].dropna()
    ax.hist(x, bins=30, color=col, edgecolor="white", linewidth=0.4)
    ax.axvline(x.median(), color=INK, lw=1, ls="--")
    ax.set_title(f"{lab}\nmedian {x.median():.1f}", fontsize=9.5)
    ax.set_yticks([])
save(fig, "03_clinical_distributions")

# 04 missing before / after imputation
X = tr[MODEL_FEATURES]
miss = X.isna().mean().sort_values()
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [1.1, 1]})
ax = axes[0]
cols = [POPPY if v > 0.1 else GREY for v in miss.values]
ax.barh(miss.index, miss.values * 100, color=cols)
for i, v in enumerate(miss.values):
    ax.text(v * 100 + 0.4, i, f"{v * 100:.1f}%", va="center", fontsize=8.5)
ax.set_title("Missing before imputation (% of 842)")
ax.set_xlim(0, 27)
ax.set_xticks([])
ax = axes[1]
order = np.argsort(X["homa_missing"].values)
ax.imshow(X.isna().values[order][:, :].T, aspect="auto", cmap=matplotlib.colors.ListedColormap(["#EEF2EC", POPPY]), interpolation="nearest")
ax.set_yticks(range(len(MODEL_FEATURES)), MODEL_FEATURES, fontsize=8)
ax.set_xticks([])
ax.set_xlabel("842 patients (sorted by HOMA availability)")
ax.set_title("Where values are missing (red)")
save(fig, "04_missing_values")

# 05 correlation after preprocessing
Xt = make_preprocessor("mice").fit_transform(X)
corr = np.corrcoef(Xt.T)
fig, ax = plt.subplots(figsize=(6.8, 5.6))
im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(MODEL_FEATURES)), MODEL_FEATURES, rotation=60, ha="right", fontsize=8)
ax.set_yticks(range(len(MODEL_FEATURES)), MODEL_FEATURES, fontsize=8)
for i in range(len(corr)):
    for j in range(len(corr)):
        if abs(corr[i, j]) >= 0.4 and i != j:
            ax.text(j, i, f"{corr[i, j]:.1f}", ha="center", va="center", fontsize=6.5, color="white" if abs(corr[i, j]) > 0.6 else INK)
ax.set_title("Correlation after preprocessing (|r| ≥ 0.4 printed)")
fig.colorbar(im, ax=ax, shrink=0.8)
save(fig, "05_correlation")

# 06 LF coverage and conflict
s = pd.read_csv(R / "lf_summary_strict.csv").iloc[:-1]
l = pd.read_csv(R / "lf_summary_loose.csv").iloc[:-1]
names = s.lf.str.replace("_strict", "")
y = np.arange(len(names))
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
for ax, col, title in ((axes[0], "coverage", "Coverage: % of patients the rule labels"), (axes[1], "conflict", "Conflict: % where it disagrees with another rule")):
    ax.barh(y + 0.2, s[col] * 100, 0.38, color=CEDAR, label="strict")
    ax.barh(y - 0.2, l[col] * 100, 0.38, color=GREY, label="loose")
    ax.set_yticks(y, names, fontsize=8.5)
    ax.set_title(title, fontsize=10)
    ax.invert_yaxis()
axes[0].legend(loc="lower right")
save(fig, "06_lf_coverage_conflict")

# 07 label models
lm = pd.read_csv(R / "label_models.csv")
lm["name"] = lm.lf_set.str.capitalize() + " rules, " + lm.label_model.map({"majority": "majority vote", "weighted": "weighted vote", "dawid_skene": "Dawid–Skene"})
lm = lm.sort_values("loo_agreement")
fig, ax = plt.subplots(figsize=(10, 2.8))
cols = [CEDAR if v == lm.loo_agreement.max() else GREY for v in lm.loo_agreement]
ax.barh(lm.name, lm.loo_agreement, color=cols)
for i, (v, c) in enumerate(zip(lm.loo_agreement, lm.coverage)):
    ax.text(v + 0.01, i, f"{v:.2f}   (coverage {c:.0%})", va="center", fontsize=8.5)
ax.set_xlim(0, 1)
ax.set_xticks([])
ax.set_title("Leave-one-rule-out agreement: strict rules + majority vote wins (0.69)")
save(fig, "07_label_models")

# 08 weak labels vs final model shares, train and test
wtr = pd.read_parquet(P / "weak_labels_train.parquet")
wte = pd.read_parquet(P / "weak_labels_test.parquet")
def shares(labels):
    v = pd.Series(labels).value_counts(normalize=True)
    return [v.get(s, 0) for s in SUBTYPES]
data = {
    "Weak labels, train (43.7% covered)": shares([SUBTYPES[int(i)] for i in wtr.weak_label[wtr.covered]]),
    "Weak labels, test (46.9% covered)": shares([SUBTYPES[int(i)] for i in wte.weak_label[wte.covered]]),
    "Model, all train patients": shares(tr.subtype),
    "Model, all test patients": shares(te.subtype),
}
fig, ax = plt.subplots(figsize=(10, 2.6))
for i, (k, v) in enumerate(data.items()):
    left = 0
    for s_, x in zip(SUBTYPES, v):
        ax.barh(i, x, left=left, color=SUB_COL[s_])
        if x > 0.06:
            ax.text(left + x / 2, i, f"{s_} {x:.0%}", ha="center", va="center", color="white" if s_ != "MARD" else INK, fontsize=8)
        left += x
ax.set_yticks(range(len(data)), list(data), fontsize=8.5)
ax.invert_yaxis()
ax.set_xticks([])
ax.spines["bottom"].set_visible(False)
ax.set_title("Subtype shares: weak labels and the final model, on both cycles")
save(fig, "08_subtype_shares")

# 09 label efficiency
runs = pd.read_csv(R / "semisup_runs.csv")
runs["family"] = runs.method.str.extract(r"^(label_prop|label_spread|self_logreg|self_svm|self_rf)")[0]
FAM = {"label_prop": ("Label propagation", GREY), "label_spread": ("Label spreading", FERN),
       "self_logreg": ("Self-training, logistic reg. (chosen)", CEDAR), "self_svm": ("Self-training, SVM", STREAM),
       "self_rf": ("Self-training, random forest", LICHEN)}
g = runs.groupby(["family", "labelled_share"])[["stability_mean", "macro_f1_hidden"]].mean().reset_index()
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
for f, (lab, col) in FAM.items():
    d = g[g.family == f]
    lw = 2.8 if f == "self_logreg" else 1.5
    axes[0].plot(d.labelled_share * 100, d.stability_mean, marker="o", color=col, lw=lw, label=lab)
    axes[1].plot(d.labelled_share * 100, d.macro_f1_hidden, marker="o", color=col, lw=lw)
axes[0].axhline(0.6, color=MUTED, ls="--", lw=1)
axes[0].text(29, 0.605, "stable above 0.6", ha="right", fontsize=8, color=MUTED)
axes[0].set(title="Stability (bootstrap Jaccard)", xlabel="% of patients labelled", xticks=[5, 10, 30])
axes[1].set(title="Macro-F1 on hidden labels", xlabel="% of patients labelled", xticks=[5, 10, 30])
axes[0].legend(fontsize=7.5, loc="lower right")
save(fig, "09_label_efficiency")

# 10 all 198 runs
fig, ax = plt.subplots(figsize=(10, 4))
for f, (lab, col) in FAM.items():
    d = runs[runs.family == f]
    ax.scatter(d.stability_mean, d.macro_f1_hidden, s=18 + d.labelled_share * 80, color=col, alpha=0.75, label=lab, edgecolor="white", linewidth=0.4)
ch = json.load(open(R / "semisup_choice.json"))
ax.scatter([ch["stability_mean"]], [ch["macro_f1_hidden"]], s=220, facecolor="none", edgecolor=POPPY, lw=2)
ax.annotate("selected run", (ch["stability_mean"], ch["macro_f1_hidden"]), xytext=(ch["stability_mean"] - 0.12, 0.62),
            arrowprops=dict(arrowstyle="-", color=POPPY), color=POPPY, fontsize=9)
best = runs.stability_mean.max()
ax.axvspan(best - 0.02, best, color=RESIN, alpha=0.15)
ax.text(best - 0.01, 0.42, "tie zone\n(within 0.02)", ha="center", fontsize=7.5, color=MUTED)
ax.axvline(0.6, color=MUTED, ls="--", lw=1)
ax.set(xlabel="Mean stability (primary criterion)", ylabel="Macro-F1 on hidden labels", title="All 198 semi-supervised runs (dot size = labelled share)")
ax.legend(fontsize=7.5, loc="lower left")
save(fig, "10_all_runs")

# 11 final stability per subtype
st = ch["final_stability"]
fig, ax = plt.subplots(figsize=(10, 2.4))
ax.barh(list(st), list(st.values()), color=[SUB_COL[s_] for s_ in st])
for i, v in enumerate(st.values()):
    ax.text(v + 0.01, i, f"{v + 1e-6:.2f}", va="center")
ax.axvline(0.6, color=MUTED, ls="--", lw=1)
ax.text(0.605, -0.55, "0.6 threshold", fontsize=8, color=MUTED, va="bottom")
ax.set_xlim(0, 1)
ax.invert_yaxis()
ax.set_title("Final model: every subtype is stable (30 bootstraps)")
save(fig, "11_final_stability")

# 12 subtype profiles
feats = [("age_dx", "Age at diagnosis"), ("bmi", "BMI"), ("hba1c", "HbA1c (%)"), ("log_homa_ir", "log HOMA-IR"), ("homa_b", "log HOMA-B"), ("tyg", "TyG index")]
fig, axes = plt.subplots(2, 3, figsize=(10, 5.4))
for ax, (c, lab) in zip(axes.ravel(), feats):
    data_ = [tr.loc[tr.subtype == s_, c].dropna() for s_ in SUBTYPES]
    bp = ax.boxplot(data_, patch_artist=True, widths=0.6, showfliers=False, medianprops=dict(color="white", lw=1.5))
    for patch, s_ in zip(bp["boxes"], SUBTYPES):
        patch.set_facecolor(SUB_COL[s_])
        patch.set_edgecolor(SUB_COL[s_])
    for k in ("whiskers", "caps"):
        for line in bp[k]:
            line.set_color("#9AA39C")
    ax.set_xticks(range(1, 5), SUBTYPES)
    ax.set_title(lab, fontsize=10)
save(fig, "12_subtype_profiles")

# 13 PCA view (visualisation only, not used for modelling)
Z = make_preprocessor("knn").fit_transform(tr[SUBTYPE_FEATURES])
pc = PCA(2, random_state=0).fit(Z)
Y = pc.transform(Z)
fig, ax = plt.subplots(figsize=(10, 4.2))
for s_ in SUBTYPES:
    m = (tr.subtype == s_).to_numpy()
    ax.scatter(Y[m, 0], Y[m, 1], s=12, color=SUB_COL[s_], alpha=0.7, label=f"{s_} ({m.mean():.0%})", edgecolor="none")
ax.set(xlabel=f"PC1 ({pc.explained_variance_ratio_[0]:.0%} of variance)", ylabel=f"PC2 ({pc.explained_variance_ratio_[1]:.0%})",
       title="Patients projected on two principal components, coloured by predicted subtype")
ax.legend(loc="upper right", fontsize=8.5)
save(fig, "13_pca_view")

# 14 real prescriptions per subtype (NHANES)
rx = tr.groupby("subtype")[[f"rx_{d}" for d in DRUG_CLASSES]].mean().loc[SUBTYPES]
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
for ax, mat, title, fmt in ((axes[0], rx.values, "What NHANES patients actually take (share per subtype)", "{:.0%}"),
                            (axes[1], B, "Simulated doctor: P(marked correct), illustrative", "{:.2f}")):
    ax.imshow(mat, cmap="Greens", vmin=0, vmax=max(0.8, mat.max()), aspect="auto")
    ax.set_xticks(range(len(DRUG_CLASSES)), [DRUG_LABELS[d].replace(" inhibitor", "i").replace(" agonist", "") for d in DRUG_CLASSES], rotation=40, ha="right", fontsize=8)
    ax.set_yticks(range(4), SUBTYPES)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, fmt.format(mat[i, j]), ha="center", va="center", fontsize=7.5, color="white" if mat[i, j] > 0.5 else INK)
    ax.set_title(title, fontsize=9.5)
save(fig, "14_prescriptions_and_simulator")

# 15 RL regret and daily reward
d = pd.read_csv(R / "rl_daily.csv")
ARM = {"nightly loop (gated)": (CEDAR, 3, "-"), "popularity baseline": (RESIN, 1.6, "--"), "random": (POPPY, 1.6, "--"),
       "Thompson v=0.1": (STREAM, 1.6, "-"), "LinUCB alpha=0.25": (FERN, 1.6, "-"), "eps-greedy eps=0.05": (LICHEN, 1.6, "-")}
fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for name, gdf in d.groupby("arm"):
    col, lw, ls = ARM.get(name, ("#D5D9D3", 1, "-"))
    lab = name if name in ARM else None
    axes[0].plot(gdf.day, gdf.cum_regret, color=col, lw=lw, ls=ls, label=lab, zorder=3 if name in ARM else 1)
    axes[1].plot(gdf.day, gdf.expected_correct.rolling(3, min_periods=1).mean(), color=col, lw=lw, ls=ls, zorder=3 if name in ARM else 1)
axes[0].set(title="Cumulative regret (lower is better)", xlabel="simulated day")
axes[1].set(title="Expected share marked correct (3-day mean)", xlabel="simulated day")
axes[0].legend(fontsize=7.5, loc="upper left")
axes[0].text(30, 1350, "grey: other settings", ha="right", fontsize=7.5, color=MUTED)
save(fig, "15_rl_regret")

# 16 gated loop sessions
ss = pd.DataFrame(json.load(open(R / "rl_sessions.json")))
fig, ax = plt.subplots(figsize=(10, 3.2))
ax.plot(ss.day, ss.true_value_active, color=CEDAR, lw=2.5, drawstyle="steps-post", label="true value of the active policy")
ax.plot(ss.day, ss.current_dr, color=STREAM, lw=1.3, marker="o", ms=3, label="DR estimate of the current policy (cross-fitted)")
bl = ss.best.apply(lambda b: b["dr_low"] if isinstance(b, dict) else np.nan)
ax.plot(ss.day, bl, color=GREY, lw=1, marker="x", ms=4, label="best candidate's DR lower bound")
for _, r in ss[ss.status == "promoted"].iterrows():
    ax.axvline(r.day, color=FERN, lw=1)
    ax.text(r.day + 0.3, 0.655, f"promoted v{r.version_after}", color=FERN, fontsize=8.5)
ax.set(xlabel="night", ylim=(0.62, 0.76), title="Inside the nightly loop: one promotion, then the gate holds")
ax.legend(fontsize=7.5, loc="lower right", ncol=3)
save(fig, "16_gate_sessions")

# 17 OPE vs truth
o = pd.read_csv(R / "rl_ope_check.csv")
fig, ax = plt.subplots(figsize=(10, 3.8))
for est, col, mk in (("ips", POPPY, "^"), ("snips", RESIN, "s"), ("dr", CEDAR, "o")):
    mae = (o[est] - o.true_value).abs().mean()
    rr = np.corrcoef(o[est], o.true_value)[0, 1]
    ax.scatter(o.true_value, o[est], color=col, marker=mk, s=28, label=f"{est.upper()}: MAE {mae:.3f}, r = {rr:.2f}", alpha=0.85)
lo, hi_ = min(o.true_value.min(), o[["ips", "snips", "dr"]].min().min()) - 0.01, max(o.true_value.max(), o[["ips", "snips", "dr"]].max().max()) + 0.01
ax.plot([lo, hi_], [lo, hi_], color=MUTED, ls="--", lw=1)
ax.set(xlabel="true value under the simulator", ylabel="offline estimate", title="Off-policy estimates of the 27 candidates against the truth (night 30)")
ax.legend(fontsize=8)
save(fig, "17_ope_vs_truth")
print("figures:", sorted(p.name for p in OUT.glob("*.png")))
