"""Train, compare and calibrate candidate models, then persist the best one."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, log_loss
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import label_binarize
from sklearn.tree import DecisionTreeClassifier

from app.config import Config

MODEL_DIR = Config.MODEL_DIR

from .dataset import build_training_data

MODEL_VERSION = "1.0.0"
MODEL_PATH = MODEL_DIR / "career_model.joblib"
METRICS_PATH = MODEL_DIR / "evaluation.json"


def _candidates() -> dict:
    return {
        "DecisionTree": DecisionTreeClassifier(max_depth=8, min_samples_leaf=4, random_state=42),
        "RandomForest": RandomForestClassifier(
            n_estimators=200, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=-1
        ),
        "KNeighbors": KNeighborsClassifier(n_neighbors=5, weights="distance"),
        "LogisticRegression": LogisticRegression(max_iter=2000, random_state=42),
        "NaiveBayes": MultinomialNB(alpha=0.5),
    }


def train_and_evaluate() -> dict:
    data = build_training_data()
    vectorizer = DictVectorizer(sparse=False)
    X = vectorizer.fit_transform(data.features)
    y = np.array(data.labels)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    candidate_results = {}
    for name, estimator in _candidates().items():
        scores = cross_val_score(estimator, X_train, y_train, cv=cv, scoring="f1_weighted", n_jobs=-1)
        candidate_results[name] = {
            "cv_f1_weighted_mean": round(float(scores.mean()), 4),
            "cv_f1_weighted_std": round(float(scores.std()), 4),
        }

    best_name = max(candidate_results, key=lambda name: candidate_results[name]["cv_f1_weighted_mean"])
    best_estimator = _candidates()[best_name]

    best_estimator.fit(X_train, y_train)
    predictions = best_estimator.predict(X_test)
    base_holdout = {
        "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
        "f1_weighted": round(float(f1_score(y_test, predictions, average="weighted")), 4),
        "f1_macro": round(float(f1_score(y_test, predictions, average="macro")), 4),
    }

    # Calibration is fitted only on the training split. The reported
    # probabilities are therefore calibrated on the curated training
    # distribution, not on real student outcomes.
    calibrator = CalibratedClassifierCV(
        estimator=_candidates()[best_name], method="sigmoid", cv=cv
    )
    calibrator.fit(X_train, y_train)
    calibrated_probabilities = calibrator.predict_proba(X_test)
    classes = list(calibrator.classes_)
    y_test_binary = label_binarize(y_test, classes=classes)

    calibrated_holdout = {
        "accuracy": round(float(accuracy_score(y_test, calibrator.predict(X_test))), 4),
        "f1_weighted": round(
            float(f1_score(y_test, calibrator.predict(X_test), average="weighted")), 4
        ),
        "brier_score": round(float(brier_score_loss(y_test_binary.ravel(), calibrated_probabilities.ravel())), 4),
        "log_loss": round(float(log_loss(y_test_binary, calibrated_probabilities)), 4),
    }

    # Final deployment model uses all curated rows.
    final_model = CalibratedClassifierCV(
        estimator=_candidates()[best_name], method="sigmoid", cv=cv
    )
    final_model.fit(X, y)

    artifact = {
        "model": final_model,
        "vectorizer": vectorizer,
        "classes": classes,
        "model_version": MODEL_VERSION,
        "base_estimator": best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_PATH)

    report = {
        "model_version": MODEL_VERSION,
        "selected_model": best_name,
        "selection_metric": "5-fold CV weighted F1 on the training split",
        "candidate_results": candidate_results,
        "base_holdout": base_holdout,
        "calibrated_holdout": calibrated_holdout,
        "dataset": {
            "rows": len(data.labels),
            "classes": len(set(data.labels)),
            "features": X.shape[1],
            "description": data.description,
            "source": "curated synthetic profiles from documented career archetypes",
        },
        "calibration": "sigmoid (Platt scaling) fitted on the training split only",
        "trained_at": artifact["trained_at"],
        "caveat": (
            "Probabilities are calibrated with respect to the curated training distribution. "
            "They are not real-world admission, placement or success probabilities."
        ),
    }
    METRICS_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
