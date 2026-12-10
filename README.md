# Sucèdre

**sucre** (sugar, diabetes) + **cèdre** (the Chréa cedar palette), and it sounds like *succéder*:
every night a new policy may succeed the previous one.

Type 2 diabetes subtypes **without clustering** (weak supervision + semi-supervised learning) and a
doctor-review app whose drug-class suggestions are retrained by a **timed offline RL session**
(contextual bandit). No deep learning anywhere: numpy, pandas, scikit-learn.

## Run it

Quick start (Linux / macOS):

```bash
./setup.sh    # once: creates .venv and installs the packages
./start.sh    # opens http://localhost:8000, sign in with admin@sucedre.local
```

Notebook walkthrough of the whole pipeline (outputs already saved inside):

```bash
.venv/bin/jupyter lab notebooks/sucedre_pipeline.ipynb
```

Full pipeline by hand:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# the ML pipeline (results already in models/ and reports/; rerun to reproduce)
python -m src.data.load_nhanes        # downloads NHANES 2017-2020 (train) and 2015-2016 (test)
python -m src.data.build_cohort       # 842 train / 486 test patients
python -m src.data.preprocess         # before/after figures
python -m src.labeling.run            # 9 labelling functions x 2 versions x 3 label models
python -m src.semisup.train           # 198 semi-supervised runs (~10 min), saves subtype_model.joblib
python -m src.rl.setup                # context builder, warm start, policy v1
python -m src.rl.study                # 30-day simulation: regret curves, OPE check (~1 min)

# the app (backend serves the built frontend on the same port)
uvicorn app.backend.main:app --port 8000
# open http://localhost:8000 and sign in with admin@sucedre.local
```

Frontend development (hot reload on :5173, API proxied to :8000):

```bash
cd app/frontend && npm install && npm run dev
npm run build   # refresh app/frontend/dist, which the backend serves
```

## Where things are

| Path | What |
|---|---|
| `src/data/` | NHANES download, cohort, medical features (HOMA, TyG, eGFR CKD-EPI 2021), preprocessing pipeline |
| `src/labeling/` | labelling functions, majority / weighted / Dawid–Skene label models |
| `src/semisup/` | label propagation / spreading / self-training study and the saved subtype model |
| `src/rl/` | ε-greedy, LinUCB, Thompson (ridge per drug class), IPS / SNIPS / DR, safety rules, simulated doctor, offline session |
| `app/backend/` | FastAPI + SQLite + APScheduler (the nightly job) |
| `app/frontend/` | React + Mantine UI |
| `reports/results/` | every table for the report (CSV / JSON) |
| `reports/figures/` | every plot for the report |
| `sessions/` | one folder per offline session run by the app (log snapshot + result) |

## Results so far (real NHANES data, simulated doctor for RL)

- Cohort: 15,560 participants, then 842 adults with type 2 diabetes in the fasting subsample (train). The transfer-test cycle gives 486.
- Label models (leave-one-rule-out agreement): **majority vote, strict rules, 0.69**, beating weighted vote (0.67) and Dawid–Skene (0.48).
  The rules overlap on only 11% of patients, so a smarter label model has little to learn from.
- Plain Dawid–Skene collapsed every patient into one subtype (EM label swap, because each rule only ever votes one subtype).
  We use the one-coin variant, with accuracies estimated where rules overlap. Worth a paragraph in the report.
- Semi-supervised (198 runs, pre-registered rule): **self-training + logistic regression, kNN imputation, τ 0.6, 30% labelled**.
  Bootstrap stability: SIDD 0.84, SIRD 0.84, MOD 0.70, MARD 0.90, so all four are above 0.6.
  Agreement with the rules on the 2015–2016 cycle: 0.97.
- Offline RL, 30 simulated days × 200 visits, cumulative regret (lower is better):
  - gated nightly loop: 152
  - best single setting, Thompson v=0.1: 127
  - most-prescribed baseline: 570
  - random: 1416

  The gate promoted once (true value 0.685 to 0.714) and never promoted a worse policy.
- **Bug we found and fixed:** scoring a policy on the visits it was trained on inflated its Doubly Robust estimate by about 0.10.
  In one run the inflated score promoted a policy that was actually worse. The session now uses cross-fitting, and it scores the current policy only on visits marked after it was trained.
  Doubly Robust error against the simulated truth: 0.015, the best of the three estimators.

## Honest limits

No gold-standard subtype. The doctor in the RL study is a simulation written by us. The safety rules are prototype values a doctor must check.
There is no SAID subtype, because NHANES has no GAD antibodies. Sign-in has no passwords (prototype).
