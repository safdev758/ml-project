"""Builds the bandit context x = [1, scaled patient features, 4 subtype probabilities]."""
import numpy as np
import pandas as pd

from src.data.features import add_features
from src.data.preprocess import make_preprocessor
from src.data.schema import MODEL_FEATURES, SUBTYPES


class ContextBuilder:
    def fit(self, cohort: pd.DataFrame):
        self.pre_ = make_preprocessor("mice").fit(cohort[MODEL_FEATURES])
        return self

    def transform(self, raw: pd.DataFrame, subtype_probs: np.ndarray) -> np.ndarray:
        z = self.pre_.transform(add_features(raw)[MODEL_FEATURES])
        return np.hstack([np.ones((len(z), 1)), z, np.asarray(subtype_probs)])

    @property
    def subtype_slice(self):
        start = 1 + len(MODEL_FEATURES)
        return slice(start, start + len(SUBTYPES))
