"""Load the saved genre classifiers and predict from the 58 CSV features.

The KNN, SVM, and Logistic Regression artifacts include their own fitted
StandardScaler pipelines. The Decision Tree was trained without scaling.
This module deliberately delegates preprocessing to those saved artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import pandas as pd
import joblib

from .feature_extractor import FEATURE_NAMES


DEFAULT_MODELS_DIR = Path(__file__).resolve().parent / "models"
MODEL_FILES = {
    "knn": "knn.joblib",
    "svm": "svm_pipeline.joblib",
    "decision_tree": "decision_tree.joblib",
    "logistic_regression": "logistic_regression.joblib",
}


@dataclass(frozen=True)
class ModelPrediction:
    """One model's predicted label and optional class probability outputs.

    Returned probabilities are estimator outputs, not calibrated confidence
    scores. ``None`` means the saved estimator does not support predict_proba.
    """

    predicted_genre: str
    class_probabilities: dict[str, float] | None


class GenrePredictionService:
    """Run all four persisted models on one ordered 58-feature input."""

    def __init__(self, models_dir: str | Path = DEFAULT_MODELS_DIR) -> None:
        model_path = Path(models_dir)
        self.models = {
            name: joblib.load(model_path / filename)
            for name, filename in MODEL_FILES.items()
        }
        for name, model in self.models.items():
            self._validate_model_contract(name, model)

    @staticmethod
    def _validate_model_contract(name: str, model: object) -> None:
        n_features = getattr(model, "n_features_in_", None)
        if n_features != len(FEATURE_NAMES):
            raise ValueError(
                f"Model {name!r} expects {n_features!r} features; "
                f"the application contract has {len(FEATURE_NAMES)}."
            )
        model_names = getattr(model, "feature_names_in_", None)
        if model_names is not None and tuple(model_names) != FEATURE_NAMES:
            raise ValueError(f"Model {name!r} feature names/order do not match.")

    @staticmethod
    def _to_frame(
        features: Mapping[str, float] | Sequence[float] | np.ndarray,
    ) -> pd.DataFrame:
        if isinstance(features, Mapping):
            missing = [column for column in FEATURE_NAMES if column not in features]
            extra = [column for column in features if column not in FEATURE_NAMES]
            if missing or extra:
                raise ValueError(
                    f"Feature keys must exactly match the 58-feature contract; "
                    f"missing={missing}, extra={extra}."
                )
            values = [features[column] for column in FEATURE_NAMES]
        else:
            values = np.asarray(features, dtype=np.float64).reshape(-1).tolist()
            if len(values) != len(FEATURE_NAMES):
                raise ValueError(
                    f"Expected {len(FEATURE_NAMES)} features, got {len(values)}."
                )

        row = np.asarray(values, dtype=np.float64)
        if not np.isfinite(row).all():
            raise ValueError("Features must all be finite numeric values.")
        return pd.DataFrame([row], columns=FEATURE_NAMES)

    def predict_all(
        self,
        features: Mapping[str, float] | Sequence[float] | np.ndarray,
    ) -> dict[str, ModelPrediction]:
        """Return labels for every model and probabilities only if supported.

        Probability values are model-produced class probabilities. They are
        not claimed to be calibrated measures of prediction confidence.
        """
        frame = self._to_frame(features)
        results: dict[str, ModelPrediction] = {}
        for name, model in self.models.items():
            label = str(model.predict(frame)[0])
            probabilities: dict[str, float] | None = None
            if hasattr(model, "predict_proba"):
                scores = model.predict_proba(frame)[0]
                classes = model.classes_
                probabilities = {
                    str(label_name): float(score)
                    for label_name, score in zip(classes, scores, strict=True)
                }
            results[name] = ModelPrediction(
                predicted_genre=label,
                class_probabilities=probabilities,
            )
        return results
