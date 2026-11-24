"""Lazy model loading and probability inference."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import joblib

from .train import METRICS_PATH, MODEL_PATH, MODEL_VERSION

LAST_ERROR: str | None = None


@lru_cache(maxsize=1)
def load_model():
    """Return the persisted model artifact, or None when training has not run."""
    global LAST_ERROR
    if not MODEL_PATH.exists():
        LAST_ERROR = "Model artefact not found. Run python -m scripts.train_model."
        return None
    try:
        artifact = joblib.load(MODEL_PATH)
    except Exception as error:  # pragma: no cover - defensive
        LAST_ERROR = f"Could not load model artefact: {error}"
        return None
    if artifact.get("model_version") != MODEL_VERSION:
        LAST_ERROR = "Model artefact version does not match the application version."
        return None
    LAST_ERROR = None
    return artifact


def model_status() -> dict:
    artifact = load_model()
    metrics = {}
    if METRICS_PATH.exists():
        try:
            metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            metrics = {}
    return {
        "available": artifact is not None,
        "model_version": MODEL_VERSION,
        "last_error": LAST_ERROR,
        "selected_model": metrics.get("selected_model"),
        "dataset": metrics.get("dataset"),
        "calibrated_holdout": metrics.get("calibrated_holdout"),
        "caveat": metrics.get("caveat"),
    }


def predict_probabilities(vectors: list[dict]) -> dict[str, float] | None:
    """Return calibrated probabilities keyed by career slug, or None if unavailable."""
    artifact = load_model()
    if artifact is None:
        return None

    from sklearn.feature_extraction import DictVectorizer

    vectorizer: DictVectorizer = artifact["vectorizer"]
    matrix = vectorizer.transform(vectors)
    probabilities = artifact["model"].predict_proba(matrix)
    classes = artifact["classes"]
    return {
        slug: float(probabilities[:, index].mean())
        for index, slug in enumerate(classes)
    }
