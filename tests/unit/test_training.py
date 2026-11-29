from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentimentops.training.evaluate import build_search, evaluate_model, train_models


def training_rows():
    labels = [label for label in ("negative", "neutral", "positive") for _ in range(5)]
    texts = [f"{label} flight message {index}" for index, label in enumerate(labels)]
    return texts, labels


def test_search_builders_and_evaluation_return_valid_metrics():
    texts, labels = training_rows()
    model = Pipeline([("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(max_iter=500))])
    model.fit(texts, labels)
    result = evaluate_model(model, texts[:6], labels[:6], ["negative", "neutral", "positive"])
    assert 0 <= result["accuracy"] <= 1
    assert result["confusion_matrix"]
    assert result["local_inference_latency_ms_per_row"] >= 0
    assert build_search("dummy", object()).param_grid == {}
    assert "classifier__C" in build_search("logistic_regression", object()).param_grid
    assert "classifier__max_depth" in build_search("random_forest", object()).param_grid


def test_training_pipeline_emits_cv_and_paired_evidence():
    texts, labels = training_rows()
    results, fitted = train_models(texts, labels, texts, texts[:6], labels[:6], ["negative", "neutral", "positive"])
    assert set(fitted) == {"dummy", "logistic_regression", "random_forest"}
    assert all(len(results[name]["cv_folds"]) == 5 for name in fitted)
    assert sum(results["mcnemar_logistic_vs_random_forest"]["contingency"].values()) == 6
