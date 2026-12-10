"""The SIMULATED doctor. Illustrative only: the numbers below were written by the team to
look plausible, they are NOT clinical evidence. It exists so we can show the offline RL
loop learning (regret curves) without waiting months for real doctors' marks.

P(marked correct | patient, drug) = sum over subtypes of P(subtype) * BASE[subtype][drug],
then adjusted for kidney function and BMI.
"""
import numpy as np

from src.data.schema import DRUG_CLASSES, SUBTYPES

#            metformin sglt2 glp1 dpp4 sulfonylurea tzd insulin
BASE = {
    "SIDD": [0.50, 0.35, 0.40, 0.45, 0.60, 0.30, 0.78],
    "SIRD": [0.60, 0.72, 0.70, 0.40, 0.30, 0.60, 0.40],
    "MOD":  [0.62, 0.60, 0.80, 0.45, 0.35, 0.35, 0.30],
    "MARD": [0.74, 0.50, 0.45, 0.66, 0.40, 0.35, 0.30],
}
B = np.array([BASE[s] for s in SUBTYPES])  # (4, 7)
I = {d: i for i, d in enumerate(DRUG_CLASSES)}


def p_correct(subtype_probs, egfr, bmi):
    """Vectorised: returns (n, 7) probability that each drug would be marked correct."""
    P = np.asarray(subtype_probs) @ B
    egfr = np.nan_to_num(np.asarray(egfr, float), nan=90)
    bmi = np.nan_to_num(np.asarray(bmi, float), nan=30)
    P[:, I["metformin"]] = np.where(egfr < 30, 0.05, P[:, I["metformin"]])
    P[:, I["sglt2"]] -= np.where(egfr < 45, 0.15, 0.0)
    P[:, I["glp1"]] += np.where(bmi > 35, 0.08, 0.0)
    P[:, I["insulin"]] -= np.where(bmi > 35, 0.05, 0.0)
    return P.clip(0.02, 0.98)


class SimulatedDoctor:
    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)

    def mark(self, true_p, actions):
        """Draw the 0/1 mark for the action actually given."""
        pa = true_p[np.arange(len(actions)), actions]
        return (self.rng.random(len(actions)) < pa).astype(int)
