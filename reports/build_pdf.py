"""Build the report PDF from the text below and reports/figures/pdf/*.png.  Usage: python reports/build_pdf.py"""
from pathlib import Path

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image as RLImage, KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures" / "pdf"
OUT = ROOT / "reports" / "Sucedre_report.pdf"

F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Italic", F + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("Mono", F + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Italic", boldItalic="Sans-Bold")

CEDAR, INK, MUTED, LINE, TINT = colors.HexColor("#1D4433"), colors.HexColor("#1E2823"), colors.HexColor("#5B6660"), colors.HexColor("#D5DDD0"), colors.HexColor("#EEF2EC")

body = ParagraphStyle("body", fontName="Sans", fontSize=9.6, leading=14, textColor=INK, spaceAfter=6, alignment=TA_LEFT)
small = ParagraphStyle("small", parent=body, fontSize=8.2, leading=11, textColor=MUTED, spaceAfter=10)
h1 = ParagraphStyle("h1", fontName="Sans-Bold", fontSize=16, leading=20, textColor=CEDAR, spaceBefore=6, spaceAfter=10)
h2 = ParagraphStyle("h2", fontName="Sans-Bold", fontSize=11.5, leading=15, textColor=INK, spaceBefore=10, spaceAfter=5)
cell = ParagraphStyle("cell", parent=body, fontSize=8.3, leading=11, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-Bold")

W = A4[0] - 40 * mm
story = []
n_fig = [0]


def P(t, s=body):
    story.append(Paragraph(t, s))


def H1(t):
    story.append(Paragraph(t, h1))


def H2(t):
    story.append(Paragraph(t, h2))


def bullets(items, numbered=False):
    story.append(ListFlowable([ListItem(Paragraph(t, body), leftIndent=12, value=None) for t in items],
                              bulletType="1" if numbered else "bullet", start="1" if numbered else "•",
                              leftIndent=14, bulletFontName="Sans", bulletFontSize=9, bulletColor=MUTED))
    story.append(Spacer(1, 4))


def fig(name, caption, width=W):
    n_fig[0] += 1
    path = FIG / f"{name}.png"
    w, h = Image.open(path).size
    img = RLImage(str(path), width=width, height=width * h / w)
    story.append(KeepTogether([img, Paragraph(f"<b>Figure {n_fig[0]}.</b> {caption}", small)]))


def table(rows, widths, bold_rows=()):
    data = [[Paragraph(str(c), cellb if (i == 0 or i in bold_rows) else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TINT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, CEDAR),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 8))


def code(t):
    return f'<font face="Mono" size="8.6">{t}</font>'


# ---------------- title page ----------------
story.append(Spacer(1, 50 * mm))
story.append(Paragraph("Diabetes subtyping without clustering<br/>and offline reinforcement learning<br/>for treatment suggestions",
                       ParagraphStyle("t", fontName="Sans-Bold", fontSize=24, leading=31, textColor=CEDAR)))
story.append(Spacer(1, 8 * mm))
P("Weak supervision, semi-supervised learning and a contextual bandit on NHANES data, with no clustering and no deep learning.",
  ParagraphStyle("st", parent=body, fontSize=12, leading=17, textColor=MUTED))
story.append(Spacer(1, 25 * mm))
P("ESI-SBA · Machine Learning mini-project · Dr. N. Dif", body)
P("Project name: Sucèdre (sucre + cèdre)", body)
P("December 2026", body)
story.append(PageBreak())

# ---------------- abstract ----------------
H1("Abstract")
P("Type 2 diabetes is not one disease. Ahlqvist et al. described subtypes (SIDD, SIRD, MOD, MARD) that differ in insulin "
  "production, insulin resistance, weight and age at onset. Those subtypes were found by clustering, which this project was "
  "not allowed to use. We rebuilt the subtyping with two permitted paradigms instead.")
bullets([
    "<b>Weak supervision.</b> Published subtype descriptions are written as 9 labelling rules, in a strict and a loose version. A label model combines their votes into noisy labels.",
    "<b>Semi-supervised learning.</b> Those labels are spread to the patients the rules could not label.",
])
P("On top of the subtype model, a <b>contextual-bandit reinforcement learner</b> suggests a drug class. It learns from doctors' "
  "correct/wrong marks in a scheduled <b>offline</b> session, and the session only replaces the current policy after "
  "off-policy evaluation shows the new one is better. No deep learning is used anywhere.")
P("The data is NHANES: 842 adults with type 2 diabetes from 2017–2020 for training, and 486 from 2015–2016 for a transfer test. "
  "All results come from pre-registered selection rules.")
bullets([
    "<b>Labels:</b> majority vote on the strict rules was the best label model (leave-one-rule-out agreement 0.69). Standard Dawid–Skene collapsed every patient into one class; we explain why and use a one-coin variant.",
    "<b>Subtype model:</b> across 198 semi-supervised runs, self-training with logistic regression was selected. All four subtypes are stable under bootstrap (Jaccard 0.70 to 0.90), and the model agrees with the rules on 97% of the 2015–2016 patients.",
    "<b>Reinforcement learning:</b> in a 30-day simulation with a simulated doctor, the gated nightly loop cut cumulative regret to 152, against 570 for prescribing what NHANES doctors prescribe most and 1,416 for random choice.",
    "<b>A real error we found:</b> scoring a policy on the data it was trained on inflated its estimate by about 0.10 and once promoted a worse policy. Cross-fitting fixed it (Doubly Robust error 0.020, correlation 0.96 with the truth).",
])
story.append(PageBreak())

# ---------------- 1 introduction ----------------
H1("1. Introduction")
H2("1.1 Problem")
P("Ahlqvist et al. (2018) split adult-onset diabetes into five groups using k-means on six variables: GAD antibodies, age at "
  "diagnosis, BMI, HbA1c, HOMA-B (insulin production) and HOMA-IR (insulin resistance). The groups differ in complications "
  "and in how patients respond to treatment. Replications agree on the clear groups (SIDD, SIRD) and disagree on the mild ones "
  "(MOD, MARD). That raises the question this project starts from: <b>which subtypes are real, stable categories, and which are "
  "continuous variation cut into bins?</b> The project then asks a second question: <b>can a system learn, from doctors' own "
  "judgements, which drug class suits which kind of patient?</b>")
H2("1.2 Constraints")
table([
    ["Constraint", "Consequence for the method"],
    ["No purely supervised learning", "There is no gold-standard subtype, so labels come from rules (weak supervision) and are completed by semi-supervised learning"],
    ["No clustering", "Groups are never invented by an algorithm; they are defined by published medical criteria and then learned"],
    ["No deep learning", "Only numpy, pandas and scikit-learn: linear and tree models, graph propagation, ridge regression, EM"],
    ["Reinforcement learning from doctors' marks", "A contextual bandit trained offline on logged decisions, retrained on a fixed schedule"],
    ["Public data, domain preprocessing, several runs, explicit criteria", "NHANES; medical feature engineering; 6 + 198 + 27 runs, each stage with criteria fixed before the results"],
], [0.34, 0.66])
H2("1.3 Pipeline")
bullets([
    "Load NHANES and select adults with type 2 diabetes.",
    "Build medical features (HOMA-IR, HOMA-B, TyG index, eGFR) and preprocess them.",
    "Apply labelling functions and combine their votes with a label model (weak supervision).",
    "Train semi-supervised classifiers on confident labels plus unlabelled patients; select by stability.",
    "Learn a drug-class policy with a contextual bandit; evaluate candidates off-policy; promote only through a safety gate.",
], numbered=True)
P("The fifth Ahlqvist subtype (SAID, autoimmune) needs a GAD antibody test that NHANES does not have, so this project uses four subtypes.")

# ---------------- 2 theory ----------------
H1("2. Theory")
H2("2.1 Weak supervision")
P(f"The true label {code('y')} is never observed. Instead, {code('m')} <b>labelling functions</b> (LFs) {code('λ_j(x)')} each "
  "return a class or ABSTAIN. They are cheap, noisy, partly overlapping heuristics written from domain knowledge. Running "
  f"them on {code('n')} examples gives a label matrix {code('L')} of size {code('n × m')}. A <b>label model</b> estimates how "
  f"reliable each LF is, without any ground truth, and turns each row of {code('L')} into {code('P(y | L_i)')}. We compare three:")
bullets([
    f"<b>Majority vote.</b> {code('P(y = k)')} is proportional to the number of LFs voting k. Every LF counts the same.",
    f"<b>Weighted majority vote.</b> Each vote is weighted by {code('log(a_j / (1 − a_j))')}, where a<sub>j</sub> is the LF's estimated accuracy (agreement with the majority where it overlaps other LFs).",
    f"<b>Dawid–Skene (1979).</b> The true class is a latent variable fitted by EM. E-step: {code('P(y_i = k | L_i) ∝ π_k ∏_j θ_j[k, L_ij]')}. M-step: re-estimate the class prior π and each LF's confusion matrix θ<sub>j</sub>. In the <i>one-coin</i> variant each LF has a single accuracy a<sub>j</sub> on the diagonal, and the remaining 1 − a<sub>j</sub> is shared equally among the other classes.",
])
P("Selecting a label model without gold labels needs a proxy. We use <b>leave-one-LF-out agreement</b>: refit the label model "
  "without LF j, then measure how often its prediction matches LF j's own votes.")
H2("2.2 Semi-supervised learning")
P("A small labelled set and a large unlabelled set are used together, under the <b>smoothness</b> assumption (nearby points "
  "tend to share a label) and the <b>low-density separation</b> assumption (class boundaries pass through sparse regions).")
bullets([
    f"<b>Label propagation</b> (Zhu &amp; Ghahramani, 2002): build a k-nearest-neighbour graph W and iterate {code('F ← D⁻¹WF')}, clamping known labels after every step.",
    f"<b>Label spreading</b> (Zhou et al., 2004): iterate {code('F ← αSF + (1 − α)Y')} with {code('S = D^-½ W D^-½')}. The factor α lets a given label change when all its neighbours disagree, which suits noisy weak labels.",
    "<b>Self-training</b> (Yarowsky, 1995): train a base classifier on the labelled set, predict the unlabelled set, move predictions above a confidence threshold into the labelled set, repeat. Base classifiers: logistic regression, random forest, SVM.",
])
P("None of these methods creates groups: they only copy existing labels to similar patients, which is why they are not clustering.")
H2("2.3 Reinforcement learning as a contextual bandit")
P("A <b>contextual bandit</b> is one-step reinforcement learning. At each round the learner sees a context x, chooses one of K "
  "actions, and receives a reward for that action only. There is no state transition, which matches one visit = one "
  f"decision = one mark. The goal is to minimise <b>regret</b> {code('Σ_t [max_a μ(x_t, a) − μ(x_t, a_t)]')}. All our "
  f"policies model each action's expected reward with <b>ridge regression</b>: {code('A_a = λI + Σ xxᵀ')}, "
  f"{code('b_a = Σ r x')}, {code('θ_a = A_a⁻¹ b_a')}, with uncertainty {code('√(xᵀ A_a⁻¹ x)')}.")
bullets([
    "<b>ε-greedy:</b> best predicted action, except with probability ε a random allowed one.",
    f"<b>LinUCB</b> (Li et al., 2010): score {code('θ_aᵀx + α√(xᵀA_a⁻¹x)')}, turned into probabilities with a softmax so every decision has a known propensity.",
    f"<b>Linear Thompson sampling</b> (Agrawal &amp; Goyal, 2013): sample each score from {code('N(θ_aᵀx, v² xᵀA_a⁻¹x)')} and pick the best; action probabilities are estimated from 300 draws.",
])
P("<b>Offline</b> means the policy is frozen while doctors use it. Learning happens only in a scheduled session that refits on "
  "the logged tuples (x, a, r, p), where p is the propensity of the logged action.")
H2("2.4 Off-policy evaluation")
P(f"To decide whether a new policy π beats the one that produced the logs, without deploying it, we estimate "
  f"{code('V(π) = E_x[Σ_a π(a|x) μ(x, a)]')} from logged data, with weights {code('w_i = π(a_i|x_i) / p_i')}:")
bullets([
    f"<b>IPS:</b> {code('mean(w_i r_i)')}. Unbiased, but high variance when the weights are large.",
    f"<b>SNIPS:</b> {code('Σ w_i r_i / Σ w_i')}. Self-normalised: slightly biased, much lower variance.",
    f"<b>Doubly Robust</b> (Dudík et al., 2011): {code('DM + mean(w_i (r_i − q(x_i, a_i)))')}, where q is a reward model. Consistent if either q or the propensities are correct.",
])
P("An evaluation is only honest if the policy, and q, were <b>not trained on the rows used to evaluate it</b>. Section 7 shows what happens otherwise.")

# ---------------- 3 data ----------------
H1("3. Data")
P("NHANES (CDC) is public and needs no login. Each table is an .xpt file keyed by the participant id SEQN. We merged 11 tables "
  "per cycle: demographics, diabetes questionnaire, body measures, HbA1c, fasting glucose, fasting insulin, triglycerides, HDL, "
  "biochemistry (creatinine), fasting time and prescription drugs. Two independent cycles are used: <b>2017 to March 2020</b> "
  "for training and <b>2015–2016</b> for the transfer test, never used for training or selection.")
fig("01_cohort_funnel", "Cohort selection on both cycles. The final cohorts are highlighted.")
bullets([
    "<b>Has diabetes:</b> told by a doctor, or HbA1c ≥ 6.5%, or fasting glucose ≥ 126 mg/dL (standard diagnostic thresholds, so undiagnosed diabetics are included).",
    "<b>Fasting 8 h or more:</b> glucose, insulin and triglycerides are only interpretable after fasting.",
    "<b>Probable type 1 removed:</b> diagnosed before 30, on insulin, and taking no pills.",
])
fig("03_clinical_distributions", "Key clinical variables in the training cohort (dashed line: median). 19% inject insulin and 49% take metformin.")

# ---------------- 4 preprocessing ----------------
H1("4. Domain-specific preprocessing")
table([
    ["Feature", "Formula", "Why"],
    ["Age at diagnosis", "questionnaire age when first told; current age if undiagnosed", "Main variable of MARD (late onset)"],
    ["Diabetes duration", "age − age at diagnosis", "Long duration wears down insulin production"],
    ["HOMA-IR", "glucose (mg/dL) × insulin (µU/mL) / 405", "Insulin resistance, main variable of SIRD"],
    ["HOMA-B", "360 × insulin / (glucose − 63), then log", "Insulin production, main variable of SIDD"],
    ["TyG index", "ln(triglycerides × glucose / 2)", "Insulin-resistance substitute that needs no insulin value"],
    ["eGFR", "CKD-EPI 2021 (race-free) from creatinine, age, sex", "Kidney function, used by the RL safety rules"],
], [0.2, 0.42, 0.38])
P("<b>The key domain trap:</b> HOMA is invalid for patients who inject insulin, because part of the insulin in their blood is the "
  "injected one. For them (19% of the cohort) HOMA is set to missing on purpose, a binary column <i>homa_missing</i> keeps "
  "that information, and TyG stands in for insulin resistance.")
fig("04_missing_values", "Missing values before imputation. The block of missing HOMA values is the insulin users, missing by design; every other variable is under 6% missing.")
P("One scikit-learn Pipeline, fitted on the training cycle only and saved with the model:")
bullets([
    "<b>Impossible values → missing:</b> BMI outside 12–80, HbA1c outside 3–20%, negative HOMA-B.",
    "<b>Log transform</b> of insulin, triglycerides, HOMA-IR and HOMA-B.",
    "<b>Winsorising</b> at the 1st and 99th training percentile (extreme patients are clipped, not deleted).",
    "<b>Imputation</b>, compared as a training variation: IterativeImputer (MICE-style) versus KNNImputer (k = 10).",
    "<b>Scaling</b> with StandardScaler.",
], numbered=True)
fig("02_skew_before_after", "Before (grey) and after (green) the log transform. Long right tails would dominate any distance-based method, including the kNN graph of label propagation.")
fig("05_correlation", "Correlations after preprocessing. Expected clinical structure appears: BMI with waist, TyG with triglycerides, HbA1c against HOMA-B.", width=W * 0.78)

# ---------------- 5 weak supervision ----------------
H1("5. Weak supervision: labels without a gold standard")
table([
    ["Subtype", "Meaning", "Defining traits"],
    ["SIDD", "Severe insulin-deficient diabetes", "Low insulin production (low HOMA-B), high HbA1c"],
    ["SIRD", "Severe insulin-resistant diabetes", "High insulin resistance (high HOMA-IR), high BMI"],
    ["MOD", "Mild obesity-related diabetes", "Obese, younger onset, not very insulin resistant"],
    ["MARD", "Mild age-related diabetes", "Late onset, mild metabolic problems"],
], [0.12, 0.38, 0.5])
P("Nine LFs encode these traits. Thresholds are percentiles of our own training cohort (P25 = 25th percentile), learned on the "
  "training cycle and reused unchanged on the test cycle. Each LF exists in a <b>strict</b> version (percentiles moved 10 points "
  "further out) and a <b>loose</b> one (10 points further in).")
table([
    ["LF", "Rule", "Votes"],
    ["sidd_homab", "HOMA-B < P25 and HbA1c > P66", "SIDD"],
    ["sidd_lean_insulin", "on insulin, BMI < P50, diagnosed before 50", "SIDD"],
    ["sidd_hba1c_lean", "HOMA missing, HbA1c > P75, BMI < P50", "SIDD"],
    ["sird_homair", "HOMA-IR > P75", "SIRD"],
    ["sird_tyg", "TyG > P75 and BMI > P50", "SIRD"],
    ["mod_obese_young", "BMI > P66, age at diagnosis < P50, HOMA-IR ≤ P75", "MOD"],
    ["mod_waist", "waist > P75, HbA1c < P50, age at diagnosis < P50", "MOD"],
    ["mard_old", "age at diagnosis > P66 and HbA1c < P50", "MARD"],
    ["mard_mild", "age at diagnosis > P50, BMI < P66, HOMA-IR < P50, HbA1c < P66", "MARD"],
], [0.24, 0.62, 0.14])
fig("06_lf_coverage_conflict", "Coverage and conflict of each rule. Strict rules label 43.7% of patients (10.8% get two or more votes); loose rules label 84.7% but conflict far more (up to 18.6%).")
fig("07_label_models", "Label-model selection by leave-one-rule-out agreement (pre-registered), with coverage in brackets.")
P("Majority vote on the strict rules wins. The smarter models need overlap between rules to estimate each rule's accuracy, and "
  "with strict rules only 10.8% of patients have two or more votes.")
H2("5.1 Why standard Dawid–Skene failed")
P("The first Dawid–Skene implementation, with a full confusion matrix per rule, put <b>every patient into MARD</b>: its learned "
  "matrix for the SIRD rule said \"when the truth is MARD, this rule says SIRD 97% of the time\". Each rule only ever votes for one "
  "subtype, so its confusion matrix has a single informative column and is not identifiable. EM is free to relabel classes, and "
  "with a learned class prior it collapses onto one class. Two changes fixed it: a <b>one-coin</b> parameterisation with a "
  "Beta(7, 3) prior that keeps accuracy above chance, and accuracies estimated <b>only where rules overlap</b>, with the class "
  "prior held at the majority-vote balance. It still trails majority vote, a known limit of generative label models on sparse, "
  "low-overlap rule sets.")

# ---------------- 6 semi-supervised ----------------
H1("6. Semi-supervised subtype model")
bullets([
    "<b>Features:</b> age at diagnosis, BMI, waist, HbA1c, log HOMA-IR, log HOMA-B, TyG and homa_missing.",
    "<b>Labelled set:</b> patients whose weak-label confidence is at least τ; everyone else is unlabelled (y = −1).",
    "<b>Hidden test labels:</b> 20% of the confident patients are hidden before training and used only for scoring.",
    "<b>Label budget:</b> only 5%, 10% or 30% of the cohort is kept as labelled.",
])
P("<b>Grid:</b> 2 imputers × 3 thresholds τ (0.6, 0.7, 0.8) × 3 label budgets × 11 method settings = <b>198 runs</b>. The 11 "
  "settings are label propagation (k = 7, 15), label spreading (α = 0.2, 0.5, 0.8) and self-training at threshold 0.75 or 0.9 "
  "with logistic regression, an SVM or a random forest.")
H2("6.1 Pre-registered selection criteria")
bullets([
    "<b>Primary, stability:</b> refit on 10 bootstrap resamples; for each subtype, the Jaccard overlap between the patients it holds in the bootstrap fit and in the full fit, averaged over subtypes. Under 0.6 a subtype counts as unstable.",
    "<b>Tie rule:</b> every run within 0.02 of the best stability is a candidate; the simplest family wins (label propagation < label spreading < logistic regression < SVM < random forest), then the highest macro-F1.",
    "<b>Secondary, reported for every run:</b> macro-F1 and Brier score on hidden labels, expected calibration error (ECE), agreement with the rules on 2015–2016.",
], numbered=True)
fig("09_label_efficiency", "Label efficiency: every family gains stability with more labels; self-training with logistic regression is the most stable at low budgets.")
fig("10_all_runs", "All 198 runs. The orange band is the tie zone; the selected run (circled) is the simplest family inside it.")
table([
    ["Family (mean over its runs)", "Stability", "Macro-F1", "ECE", "Transfer"],
    ["Label propagation", "0.556", "0.701", "0.116", "0.781"],
    ["Label spreading", "0.664", "0.858", "0.083", "0.876"],
    ["Self-training, logistic regression", "0.726", "0.899", "0.071", "0.917"],
    ["Self-training, SVM", "0.663", "0.857", "0.100", "0.894"],
    ["Self-training, random forest", "0.665", "0.920", "0.146", "0.935"],
], [0.4, 0.15, 0.15, 0.15, 0.15], bold_rows=(3,))
bullets([
    "<b>Label budget matters most;</b> the random forest is the most label-hungry (0.52 to 0.78).",
    "<b>Imputer and τ barely matter:</b> 0.653 with kNN, 0.658 with MICE.",
    "<b>Plain label propagation is weakest:</b> it clamps the noisy weak labels; label spreading may overrule them and is markedly better.",
    "<b>Random forest agrees best but is overconfident</b> (ECE 0.15), which is dangerous for a doctor-facing probability.",
])
H2("6.2 Selected model")
P("The single most stable run was self-training with a random forest (0.797). Self-training with logistic regression (kNN "
  "imputation, τ 0.6, 30% labelled, threshold 0.9) reached 0.778, inside the 0.02 tie margin, so the simpler family wins. It "
  "scores macro-F1 0.974 and Brier 0.044 on hidden labels, ECE 0.057 (about a third of the random forest's), and "
  "<b>96.8% agreement with the rules on the 2015–2016 cycle</b>.")
fig("11_final_stability", "Final model, refitted on all confident patients: all four subtypes clear the 0.6 bar. MOD is the least stable, as in the replication literature.")
fig("12_subtype_profiles", "Clinical profile of each predicted subtype (training cohort). The model reproduces the published definitions: SIDD has the lowest HOMA-B and highest HbA1c, SIRD the highest HOMA-IR, MOD the highest BMI and youngest onset, MARD the oldest onset with mild values.")
fig("08_subtype_shares", "Subtype shares from the weak labels (labelled patients only) and from the final model (all patients), on both cycles.")
fig("13_pca_view", "A two-dimensional PCA projection, for visualisation only (no model uses it). The subtypes occupy different regions but overlap at their borders, consistent with partly continuous variation.")
P("<b>Caveat.</b> The model learns from labels made by rules on the same features, so it partly re-learns the rules and high F1 "
  "on hidden labels is expected. That is why stability and transfer, not F1, are the primary evidence.")

# ---------------- 7 RL ----------------
H1("7. Offline reinforcement learning for drug-class suggestions")
table([
    ["RL element", "In this project"],
    ["Context x", "bias + 12 scaled patient features + the 4 subtype probabilities (17 dimensions)"],
    ["Actions", "7 drug classes: metformin, SGLT2 inhibitor, GLP-1 agonist, DPP-4 inhibitor, sulfonylurea, thiazolidinedione, insulin"],
    ["Reward", "the doctor's later mark: 1 correct, 0 wrong (delayed; unmarked visits wait)"],
    ["Propensity p", "probability the policy gave its suggestion, logged with every decision"],
    ["Safety layer", "rules applied before the policy, e.g. eGFR < 30 removes metformin"],
], [0.22, 0.78])
P("When a doctor overrides the suggestion, the reward belongs to the drug actually given. Reward models train on every marked "
  "visit; the propensity-weighted estimators use only accepted suggestions, the only ones with a known propensity (a selection "
  "bias we acknowledge).")
H2("7.1 The scheduled offline session")
bullets([
    "Snapshot all marked visits; skip if fewer than 20 new marks have arrived.",
    "Fit <b>27 candidates</b>: ε-greedy (0.05, 0.1, 0.2), LinUCB (α 0.25, 0.5, 1.0) and Thompson (v 0.1, 0.25, 0.5), each with ridge λ 0.1, 1 and 10.",
    "Evaluate every candidate and the current policy with IPS, SNIPS and Doubly Robust, with 95% bootstrap intervals.",
    "<b>Safety gate:</b> promote the best candidate only if its DR lower bound beats the current policy's DR estimate and every allowed drug class has at least 5 marked visits.",
], numbered=True)
P("<b>Warm start:</b> before any real mark, policy v1 is a LinUCB whose ridge prior comes from 2,000 simulated random-policy visits, weighted 0.2.")
H2("7.2 Simulated doctor")
P("Real doctors will mark only a few dozen visits in a semester, too few to show learning. A simulated doctor marks a drug correct "
  f"with probability {code('Σ_k P(subtype k) · B[k, drug]')}, adjusted for kidney function (metformin almost always wrong below "
  "eGFR 30, SGLT2 penalised below 45) and BMI (GLP-1 favoured above 35). Patients are the real NHANES cohort. "
  "<b>The table B is an illustration written by the team, not evidence.</b>")
fig("14_prescriptions_and_simulator", "Left: what NHANES patients actually take, by predicted subtype. Prescriptions barely differ between subtypes (metformin about half everywhere), which is why the most-prescribed baseline cannot personalise. Right: the simulated doctor's table.")
H2("7.3 A bug we found: in-sample evaluation")
P("The first version scored each candidate on the same logs it had been fitted on. Candidates' DR estimates sat at 0.80–0.86 while "
  "their true value was about 0.70, and on day 17 the gate promoted a LinUCB estimated at 0.80 whose true value was 0.696, "
  "<b>worse than the current policy (0.707)</b>. The fix is <b>cross-fitting</b>: logs are split into 5 folds, each candidate "
  "and the DR reward model are fitted on 4 and scored on the fifth, the current policy is scored only on visits marked after it "
  "was trained, candidates are compared to it on exactly those visits, and the winner is refitted on all logs before it is saved.")
H2("7.4 Results")
fig("15_rl_regret", "Thirty simulated days of 200 visits. Left: cumulative regret. Right: expected share of suggestions marked correct.")
table([
    ["Arm", "Cumulative regret", "Share correct, last week"],
    ["Thompson v = 0.1 (no gate)", "127", "0.725"],
    ["Nightly loop (gated)", "152", "0.717"],
    ["Thompson v = 0.25", "173", "0.721"],
    ["ε-greedy ε = 0.05", "209", "0.708"],
    ["LinUCB α = 0.25", "242", "0.709"],
    ["Most-prescribed baseline", "570", "0.637"],
    ["Random", "1,417", "0.495"],
], [0.5, 0.25, 0.25], bold_rows=(2,))
fig("16_gate_sessions", "Inside the nightly loop. After the fix, the current policy's cross-fitted DR estimate tracks its true value; the gate promotes once (night 7) and then holds, because no candidate's lower bound beats the current policy.")
bullets([
    "<b>The loop learns</b>: 0.685 (warm start) to 0.714 after its single promotion, and it never promoted a worse policy.",
    "<b>The gate costs a little</b>: ungated Thompson v = 0.1 did slightly better (127). The gate trades speed for never deploying a policy the evidence does not support, the right trade in a clinical setting.",
    "<b>Exploration has to be small</b>: in each family the least exploratory setting wins (ε 0.05, α 0.25, v 0.1).",
])
fig("17_ope_vs_truth", "Offline estimates of the 27 candidates on night 30 against their true value under the simulator. IPS ranks candidates backwards; DR ranks them best.")
table([
    ["Estimator", "Mean absolute error", "Correlation with truth"],
    ["IPS", "0.066", "−0.61"],
    ["SNIPS", "0.014", "0.85"],
    ["Doubly Robust", "0.020", "0.96"],
], [0.4, 0.3, 0.3], bold_rows=(3,))
P("SNIPS has the lowest error, but the gate's job is to rank candidates, and DR ranks them most reliably.")

# ---------------- 8 selection summary ----------------
H1("8. Model selection summary")
P("Every criterion below was written down before the runs it judges.")
table([
    ["Stage", "Runs", "Primary criterion", "Tie / secondary", "Selected"],
    ["Weak supervision", "6", "Leave-one-rule-out agreement", "Coverage", "Strict rules + majority vote (0.69)"],
    ["Preprocessing", "2 (inside the 198)", "Stability of the final subtypes", "—", "No real difference (0.658 vs 0.653)"],
    ["Semi-supervised", "198", "Mean bootstrap Jaccard stability", "Within 0.02: simpler family, then macro-F1", "Self-training + logistic regression, τ 0.6, 30% labelled"],
    ["Offline RL, per session", "27 per night", "Cross-fitted Doubly Robust value", "Gate: lower bound beats current; ≥ 5 marks per class", "Promoted once (Thompson), then held"],
    ["RL evaluation", "12 arms", "Cumulative regret", "Last-week share correct", "Gated loop 152, second to Thompson v = 0.1 (127)"],
], [0.17, 0.13, 0.22, 0.22, 0.26])

# ---------------- 9 limitations, 10 conclusion ----------------
H1("9. Limitations")
bullets([
    "<b>No gold standard.</b> No NHANES patient has a confirmed subtype; the evidence is stability, transfer and agreement with published criteria.",
    "<b>Partial circularity.</b> The subtype model learns from rules on the same features.",
    "<b>Four subtypes, not five.</b> SAID needs GAD antibodies, which NHANES does not measure.",
    "<b>Cross-sectional data.</b> No follow-up, so we cannot test whether subtypes predict complications or treatment response.",
    "<b>Simulated doctor.</b> The RL curves show the method learns and the evaluation is honest, not which drug is right for whom.",
    "<b>Override bias.</b> Propensity-based estimates use only accepted suggestions.",
    "<b>Small sample.</b> 842 training patients; 21.5% have no valid HOMA, mostly insulin users.",
    "<b>Prototype safety rules,</b> to be validated by clinicians before any real use.",
])
H1("10. Conclusion")
P("Type 2 diabetes subtypes can be built without clustering. Writing the published definitions as labelling functions and "
  "completing them with semi-supervised learning gives four subtypes that are all stable under bootstrap (0.70 to 0.90), that "
  "transfer to an independent NHANES cycle (97% agreement) and whose clinical profiles match the published descriptions. "
  "With sparse rules, majority vote beats generative label models; clamped label propagation passes on label noise that label "
  "spreading and self-training absorb; and the most stable model is not automatically the best, since the random forest was "
  "overconfident.")
P("A contextual bandit retrained in a scheduled offline session, behind a Doubly Robust safety gate, learns from correct/wrong "
  "marks and never deploys a policy the evidence does not support. The main methodological lesson is that <b>off-policy "
  "evaluation is only trustworthy when the evaluated policy never saw the evaluation data</b>; without cross-fitting, our own "
  "gate was fooled. The next step is real doctors' marks on real follow-up visits, which would replace the simulated reward.")
H1("References")
refs = [
    "Ahlqvist E. et al. Novel subgroups of adult-onset diabetes and their association with outcomes. <i>Lancet Diabetes &amp; Endocrinology</i>, 2018.",
    "Ratner A. et al. Snorkel: rapid training data creation with weak supervision. <i>VLDB</i>, 2017.",
    "Dawid A. P., Skene A. M. Maximum likelihood estimation of observer error-rates using the EM algorithm. <i>Applied Statistics</i>, 1979.",
    "Zhu X., Ghahramani Z. Learning from labeled and unlabeled data with label propagation. CMU technical report, 2002.",
    "Zhou D. et al. Learning with local and global consistency. <i>NeurIPS</i>, 2004.",
    "Yarowsky D. Unsupervised word sense disambiguation rivaling supervised methods. <i>ACL</i>, 1995.",
    "Li L., Chu W., Langford J., Schapire R. A contextual-bandit approach to personalized news article recommendation. <i>WWW</i>, 2010.",
    "Agrawal S., Goyal N. Thompson sampling for contextual bandits with linear payoffs. <i>ICML</i>, 2013.",
    "Dudík M., Langford J., Li L. Doubly robust policy evaluation and learning. <i>ICML</i>, 2011.",
    "Matthews D. R. et al. Homeostasis model assessment. <i>Diabetologia</i>, 1985.",
    "Inker L. A. et al. New creatinine- and cystatin C–based equations to estimate GFR without race. <i>NEJM</i>, 2021.",
    "CDC / NCHS. National Health and Nutrition Examination Survey, 2015–2016 and 2017–March 2020 pre-pandemic data files.",
]
bullets(refs, numbered=True)


def page(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Sans", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 12 * mm, "Diabetes subtyping without clustering and offline RL")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, str(doc.page))
    canvas.restoreState()


doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
                        title="Diabetes subtyping without clustering and offline RL", author="ML mini-project team")
doc.build(story, onFirstPage=page, onLaterPages=page)
print(OUT, n_fig[0], "figures")
