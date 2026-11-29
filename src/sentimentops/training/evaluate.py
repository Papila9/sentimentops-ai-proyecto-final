"""Training, metrics, acceptance checks, and McNemar comparison."""

from __future__ import annotations

import math
import pickle
import time
from typing import Any

from scipy.stats import chi2
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline

from sentimentops.data.split import grouped_cv, validate_cv_splits


def build_search(name: str, cv: Any, *, random_state: int = 42) -> GridSearchCV:
    vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode", sublinear_tf=True, min_df=2)
    if name == "logistic_regression":
        estimator = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=random_state)
        grid = {"classifier__C": [1.0, 3.0], "tfidf__ngram_range": [(1, 1), (1, 2)]}
    elif name == "random_forest":
        estimator = RandomForestClassifier(
            class_weight="balanced_subsample", n_estimators=60, random_state=random_state, n_jobs=1
        )
        grid = {"classifier__max_depth": [30], "classifier__min_samples_leaf": [3], "tfidf__max_features": [10000]}
    elif name == "dummy":
        estimator = DummyClassifier(strategy="most_frequent")
        grid = {}
    else:
        raise ValueError(f"Unknown model: {name}")
    pipeline = Pipeline([("tfidf", vectorizer), ("classifier", estimator)])
    return GridSearchCV(pipeline, grid, scoring="f1_macro", cv=cv, refit=True, n_jobs=1, error_score="raise")


def evaluate_model(model: Any, x_test: list[str], y_test: list[str], labels: list[str]) -> dict[str, Any]:
    started = time.perf_counter()
    predictions = model.predict(x_test)
    latency_ms = (time.perf_counter() - started) * 1000 / max(1, len(x_test))
    probabilities = model.predict_proba(x_test) if hasattr(model, "predict_proba") else None
    result: dict[str, Any] = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision_macro": float(precision_score(y_test, predictions, labels=labels, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_test, predictions, labels=labels, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_test, predictions, labels=labels, average="macro", zero_division=0)),
        "f1_weighted": float(f1_score(y_test, predictions, labels=labels, average="weighted", zero_division=0)),
        "classification_report": classification_report(
            y_test, predictions, labels=labels, output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=labels).tolist(),
        "local_inference_latency_ms_per_row": latency_ms,
        "predictions": predictions.tolist(),
    }
    if probabilities is not None and len(set(y_test)) == len(labels):
        result["roc_auc_ovr_macro"] = float(roc_auc_score(y_test, probabilities, labels=labels, multi_class="ovr"))
    return result


def mcnemar(y_true: list[str], left: list[str], right: list[str]) -> dict[str, Any]:
    if not (len(y_true) == len(left) == len(right)):
        raise ValueError("McNemar inputs must have the same length")
    both_correct = sum(a == y and b == y for y, a, b in zip(y_true, left, right))
    left_only = sum(a == y and b != y for y, a, b in zip(y_true, left, right))
    right_only = sum(b == y and a != y for y, a, b in zip(y_true, left, right))
    both_wrong = sum(a != y and b != y for y, a, b in zip(y_true, left, right))
    discordant = left_only + right_only
    exact_p = (
        1.0
        if discordant == 0
        else min(
            1.0, 2.0 * sum(math.comb(discordant, k) for k in range(min(left_only, right_only) + 1)) / (2**discordant)
        )
    )
    chi_square = ((abs(left_only - right_only) - 1) ** 2 / discordant) if discordant else 0.0
    return {
        "total_examples": len(y_true),
        "contingency": {
            "both_correct": both_correct,
            "left_correct_right_wrong": left_only,
            "left_wrong_right_correct": right_only,
            "both_wrong": both_wrong,
        },
        "discordant": discordant,
        "chi_square_continuity_corrected": chi_square,
        "chi_square_approx_two_sided_p_value": float(chi2.sf(chi_square, 1)) if discordant else 1.0,
        "exact_two_sided_p_value": exact_p,
        "left_accuracy": float(sum(a == y for y, a in zip(y_true, left)) / len(y_true)) if y_true else 0.0,
        "right_accuracy": float(sum(b == y for y, b in zip(y_true, right)) / len(y_true)) if y_true else 0.0,
        "method": "McNemar exact binomial plus continuity-corrected chi-square",
        "interpretation": "Not a direct test of F1 macro differences; repeated observations within groups limit independence.",
    }


def train_models(
    x_train: list[str], y_train: list[str], groups: list[str], x_test: list[str], y_test: list[str], labels: list[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    results: dict[str, Any] = {}
    fitted_models: dict[str, Any] = {}
    predictions: dict[str, list[str]] = {}
    for name in ("dummy", "logistic_regression", "random_forest"):
        cv = grouped_cv(groups)
        cv_evidence = validate_cv_splits(x_train, y_train, groups)
        search = build_search(name, cv)
        started = time.perf_counter()
        search.fit(x_train, y_train, groups=groups)
        metrics = evaluate_model(search.best_estimator_, x_test, y_test, labels)
        metrics.update(
            {
                "best_params": search.best_params_,
                "cv_f1_macro_mean": float(search.best_score_),
                "cv_folds": cv_evidence,
                "fit_duration_seconds": time.perf_counter() - started,
                "artifact_size_bytes": len(pickle.dumps(search.best_estimator_)),
            }
        )
        results[name] = metrics
        fitted_models[name] = search.best_estimator_
        predictions[name] = metrics.pop("predictions")
    results["mcnemar_logistic_vs_random_forest"] = mcnemar(
        y_test, predictions["logistic_regression"], predictions["random_forest"]
    )
    return results, fitted_models
