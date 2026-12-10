"""Stage 1b: the preprocessing pipeline (winsorise, impute, scale) + before/after figures.

The pipeline is a scikit-learn object saved inside the subtype model, so the app
cleans a new patient exactly like the training data.

Usage:  python -m src.data.preprocess      (makes the report figures)
"""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, KNNImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.data.schema import PROCESSED, FIGURES, MODEL_FEATURES


class Winsorizer(BaseEstimator, TransformerMixin):
    """Clip every column at its 1st and 99th percentile (learned on training data)."""

    def __init__(self, low=1, high=99):
        self.low, self.high = low, high

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lo_ = np.nanpercentile(X, self.low, axis=0)
        self.hi_ = np.nanpercentile(X, self.high, axis=0)
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        return np.clip(X, self.lo_, self.hi_)


def make_preprocessor(imputer: str = "mice") -> Pipeline:
    imp = (
        IterativeImputer(max_iter=15, random_state=0, sample_posterior=False)
        if imputer == "mice"
        else KNNImputer(n_neighbors=10)
    )
    return Pipeline([("clip", Winsorizer()), ("impute", imp), ("scale", StandardScaler())])


def figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = pd.read_parquet(PROCESSED / "cohort_train.parquet")

    fig, axes = plt.subplots(2, 3, figsize=(12, 6))
    for i, (raw, logged) in enumerate([("insulin_lab", "log_homa_ir"), ("tg", "log_tg"), ("glucose", "tyg")]):
        axes[0, i].hist(df[raw].dropna(), bins=40, color="#1D4433")
        axes[0, i].set_title(f"{raw} (raw)")
        axes[1, i].hist(df[logged].dropna(), bins=40, color="#7FA65A")
        axes[1, i].set_title(f"{logged} (after transform)")
    fig.tight_layout()
    fig.savefig(FIGURES / "skew_before_after.png", dpi=130)

    X = df[MODEL_FEATURES]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].imshow(X.isna().values[:400].T, aspect="auto", cmap="Greens", interpolation="nearest")
    axes[0].set_yticks(range(len(MODEL_FEATURES)), MODEL_FEATURES)
    axes[0].set_title("Missing values before imputation (first 400 patients)")
    Xt = make_preprocessor("mice").fit_transform(X)
    corr = np.corrcoef(Xt.T)
    im = axes[1].imshow(corr, cmap="RdYlGn", vmin=-1, vmax=1)
    axes[1].set_xticks(range(len(MODEL_FEATURES)), MODEL_FEATURES, rotation=90)
    axes[1].set_yticks(range(len(MODEL_FEATURES)), MODEL_FEATURES)
    axes[1].set_title("Correlation after preprocessing")
    fig.colorbar(im, ax=axes[1])
    fig.tight_layout()
    fig.savefig(FIGURES / "missing_and_correlation.png", dpi=130)

    miss = X.isna().mean().round(3).to_dict()
    print("missing share per feature:", miss)


if __name__ == "__main__":
    figures()
