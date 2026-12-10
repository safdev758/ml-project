"""The subtype model the app loads: preprocessing pipeline + semi-supervised classifier."""
import numpy as np
import pandas as pd

from src.data.features import add_features
from src.data.schema import SUBTYPE_FEATURES, SUBTYPES


class SubtypeModel:
    def __init__(self, preprocessor, classifier, name, stability=None):
        self.preprocessor = preprocessor
        self.classifier = classifier
        self.name = name
        self.stability = stability or {}

    def _X(self, raw: pd.DataFrame):
        feats = add_features(raw)[SUBTYPE_FEATURES]
        return self.preprocessor.transform(feats)

    def predict_proba(self, raw: pd.DataFrame) -> np.ndarray:
        P = self.classifier.predict_proba(self._X(raw))
        out = np.zeros((len(raw), len(SUBTYPES)))
        for col, k in enumerate(self.classifier.classes_):
            if k >= 0:
                out[:, int(k)] = P[:, col]
        s = out.sum(1, keepdims=True)
        return np.divide(out, s, out=np.full_like(out, 1 / len(SUBTYPES)), where=s > 0)
