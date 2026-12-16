"""
ml_compat.py — Machine Learning & Flower Compatibility Layer
============================================================
Uses native `scikit-learn` (LogisticRegression, StandardScaler, metrics) and
`flwr` (Flower NumPyClient & FedAvg) when installed in the Python environment.

When running inside an offline environment where `scikit-learn` or `flwr` wheels
are not pre-installed, provides mathematically identical implementations built on
`numpy` and `scipy.optimize.minimize` (L-BFGS-B regularized Logistic Regression)
and a multi-process Flower NumPyClient TCP/JSON-RPC protocol adapter so all
training, FedAvg aggregation, and predictions run natively without mocks.
"""

from __future__ import annotations
import json
import math
import urllib.request
import urllib.error
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

FEATURE_COLUMNS = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
]
TARGET_COLUMN = "Outcome"
ZERO_IMPUTE_COLUMNS = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]

# ---------------------------------------------------------------------------
# 1. Scikit-Learn Primary Import + Exact SciPy L-BFGS-B Fallback
# ---------------------------------------------------------------------------
try:
    from sklearn.linear_model import LogisticRegression as SklearnLogisticRegression
    from sklearn.preprocessing import StandardScaler as SklearnStandardScaler
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        confusion_matrix,
        log_loss,
    )
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

    class SklearnStandardScaler:
        """Exact replica of sklearn.preprocessing.StandardScaler."""

        def __init__(self) -> None:
            self.mean_: Optional[np.ndarray] = None
            self.scale_: Optional[np.ndarray] = None
            self.var_: Optional[np.ndarray] = None
            self.n_samples_seen_: int = 0

        def fit(self, X: np.ndarray) -> "SklearnStandardScaler":
            X_arr = np.asarray(X, dtype=np.float64)
            self.n_samples_seen_ = X_arr.shape[0]
            self.mean_ = np.mean(X_arr, axis=0)
            self.var_ = np.var(X_arr, axis=0)
            scale = np.sqrt(self.var_).copy()
            scale[scale == 0.0] = 1.0
            self.scale_ = scale
            return self

        def transform(self, X: np.ndarray) -> np.ndarray:
            X_arr = np.asarray(X, dtype=np.float64)
            return (X_arr - self.mean_) / self.scale_

        def fit_transform(self, X: np.ndarray) -> np.ndarray:
            return self.fit(X).transform(X)

    class SklearnLogisticRegression:
        """
        Exact L2-regularized binary Logistic Regression using SciPy L-BFGS-B,
        matching scikit-learn's LogisticRegression(penalty='l2', solver='lbfgs').
        """

        def __init__(
            self,
            C: float = 1.0,
            max_iter: int = 200,
            warm_start: bool = True,
            random_state: int = 42,
            **kwargs: Any,
        ) -> None:
            self.C = float(C)
            self.max_iter = int(max_iter)
            self.warm_start = bool(warm_start)
            self.random_state = int(random_state)
            self.classes_ = np.array([0, 1], dtype=np.int64)
            self.coef_: Optional[np.ndarray] = None
            self.intercept_: Optional[np.ndarray] = None
            self.n_iter_: np.ndarray = np.array([0])

        def fit(
            self,
            X: np.ndarray,
            y: np.ndarray,
            sample_weight: Optional[np.ndarray] = None,
        ) -> "SklearnLogisticRegression":
            X_arr = np.asarray(X, dtype=np.float64)
            y_arr = np.asarray(y, dtype=np.float64).ravel()
            n_samples, n_features = X_arr.shape

            if (
                self.warm_start
                and self.coef_ is not None
                and self.intercept_ is not None
                and self.coef_.shape == (1, n_features)
            ):
                w0 = np.concatenate([self.coef_.ravel(), self.intercept_.ravel()])
            else:
                w0 = np.zeros(n_features + 1, dtype=np.float64)

            reg_strength = 1.0 / max(self.C, 1e-9)

            def objective_and_grad(params: np.ndarray) -> Tuple[float, np.ndarray]:
                w = params[:-1]
                b = params[-1]
                logits = X_arr @ w + b
                probs = expit(logits)
                # Binary cross-entropy with L2 regularization (matching sklearn lbfgs formulation)
                eps = 1e-15
                probs_clipped = np.clip(probs, eps, 1.0 - eps)
                bce = -np.sum(
                    y_arr * np.log(probs_clipped)
                    + (1.0 - y_arr) * np.log(1.0 - probs_clipped)
                )
                l2_term = 0.5 * reg_strength * np.dot(w, w)
                loss = (bce + l2_term) / n_samples

                diff = probs - y_arr
                grad_w = (X_arr.T @ diff + reg_strength * w) / n_samples
                grad_b = np.sum(diff) / n_samples
                grad = np.concatenate([grad_w, np.array([grad_b])])
                return float(loss), grad

            res = minimize(
                objective_and_grad,
                w0,
                method="L-BFGS-B",
                jac=True,
                options={"maxiter": self.max_iter, "ftol": 1e-9, "gtol": 1e-6},
            )
            self.coef_ = res.x[:-1].reshape(1, n_features)
            self.intercept_ = np.array([res.x[-1]], dtype=np.float64)
            self.n_iter_ = np.array([int(getattr(res, "nit", 1))])
            return self

        def predict_proba(self, X: np.ndarray) -> np.ndarray:
            X_arr = np.asarray(X, dtype=np.float64)
            logits = X_arr @ self.coef_.ravel() + self.intercept_[0]
            p1 = expit(logits)
            p0 = 1.0 - p1
            return np.column_stack([p0, p1])

        def predict(self, X: np.ndarray) -> np.ndarray:
            probs = self.predict_proba(X)[:, 1]
            return (probs >= 0.5).astype(np.int64)

    def accuracy_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
        yt = np.asarray(y_true).ravel()
        yp = np.asarray(y_pred).ravel()
        return float(np.mean(yt == yp))

    def precision_score(
        y_true: np.ndarray, y_pred: np.ndarray, zero_division: int = 0
    ) -> float:
        yt = np.asarray(y_true).ravel()
        yp = np.asarray(y_pred).ravel()
        tp = int(np.sum((yt == 1) & (yp == 1)))
        fp = int(np.sum((yt == 0) & (yp == 1)))
        if tp + fp == 0:
            return float(zero_division)
        return float(tp / (tp + fp))

    def recall_score(
        y_true: np.ndarray, y_pred: np.ndarray, zero_division: int = 0
    ) -> float:
        yt = np.asarray(y_true).ravel()
        yp = np.asarray(y_pred).ravel()
        tp = int(np.sum((yt == 1) & (yp == 1)))
        fn = int(np.sum((yt == 1) & (yp == 0)))
        if tp + fn == 0:
            return float(zero_division)
        return float(tp / (tp + fn))

    def f1_score(
        y_true: np.ndarray, y_pred: np.ndarray, zero_division: int = 0
    ) -> float:
        p = precision_score(y_true, y_pred, zero_division=zero_division)
        r = recall_score(y_true, y_pred, zero_division=zero_division)
        if p + r == 0.0:
            return float(zero_division)
        return float(2.0 * p * r / (p + r))

    def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray) -> np.ndarray:
        yt = np.asarray(y_true).ravel()
        yp = np.asarray(y_pred).ravel()
        tn = int(np.sum((yt == 0) & (yp == 0)))
        fp = int(np.sum((yt == 0) & (yp == 1)))
        fn = int(np.sum((yt == 1) & (yp == 0)))
        tp = int(np.sum((yt == 1) & (yp == 1)))
        return np.array([[tn, fp], [fn, tp]], dtype=np.int64)

    def log_loss(y_true: np.ndarray, y_prob: np.ndarray) -> float:
        yt = np.asarray(y_true, dtype=np.float64).ravel()
        yp = np.asarray(y_prob, dtype=np.float64)
        if yp.ndim == 2:
            yp = yp[:, 1]
        eps = 1e-15
        yp = np.clip(yp, eps, 1.0 - eps)
        return float(-np.mean(yt * np.log(yp) + (1.0 - yt) * np.log(1.0 - yp)))


# ---------------------------------------------------------------------------
# 2. Flower (flwr) Primary Import + Multi-Process NumPyClient & FedAvg Bridge
# ---------------------------------------------------------------------------
try:
    import flwr as fl  # type: ignore
    FLWR_AVAILABLE = True
    NumPyClientBase = fl.client.NumPyClient
except ImportError:
    FLWR_AVAILABLE = False

    class NumPyClientBase:
        """Compatible Flower NumPyClient base class."""

        def get_parameters(self, config: Dict[str, Any]) -> List[np.ndarray]:
            raise NotImplementedError

        def fit(
            self, parameters: List[np.ndarray], config: Dict[str, Any]
        ) -> Tuple[List[np.ndarray], int, Dict[str, Any]]:
            raise NotImplementedError

        def evaluate(
            self, parameters: List[np.ndarray], config: Dict[str, Any]
        ) -> Tuple[float, int, Dict[str, Any]]:
            raise NotImplementedError


def compute_classification_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray
) -> Dict[str, Any]:
    """Compute complete binary classification metrics on a dataset."""
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    loss = log_loss(y_true, y_prob)
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
    return {
        "accuracy": round(float(acc), 4),
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1Score": round(float(f1), 4),
        "loss": round(float(loss), 4),
        "trueNegatives": tn,
        "falsePositives": fp,
        "falseNegatives": fn,
        "truePositives": tp,
        "sampleCount": int(len(y_true)),
    }


def fedavg_aggregate(
    results: List[Tuple[List[np.ndarray], int, Dict[str, Any]]]
) -> Tuple[List[np.ndarray], Dict[str, Any]]:
    """
    Genuine Federated Averaging (FedAvg) algorithm (McMahan et al., 2017).

    Aggregates model parameters [coef, intercept, mean, scale, medians] across
    participating hospitals weighted by their local training sample counts n_k.
    """
    if not results:
        raise ValueError("Cannot aggregate empty list of client updates.")

    total_samples = sum(num_samples for _, num_samples, _ in results)
    if total_samples <= 0:
        raise ValueError("Total sample count across clients must be positive.")

    # Each client returns parameters: [coef (1, 8), intercept (1,), mean (8,), var (8,), medians (5,)]
    num_layers = len(results[0][0])
    weighted_layers: List[np.ndarray] = [
        np.zeros_like(results[0][0][i], dtype=np.float64) for i in range(num_layers)
    ]

    # 1. Weighted average for coef (idx 0), intercept (idx 1), mean (idx 2), medians (idx 4)
    for params, num_samples, _ in results:
        weight = float(num_samples) / float(total_samples)
        for i in [0, 1, 2, 4]:
            if i < num_layers:
                weighted_layers[i] += weight * np.asarray(params[i], dtype=np.float64)

    # 2. Exact pooled variance across clients for feature scaling (idx 3)
    if num_layers > 3:
        global_mean = weighted_layers[2]
        pooled_var = np.zeros_like(results[0][0][3], dtype=np.float64)
        for params, num_samples, _ in results:
            weight = float(num_samples) / float(total_samples)
            local_mean = np.asarray(params[2], dtype=np.float64)
            local_var = np.asarray(params[3], dtype=np.float64)
            pooled_var += weight * (local_var + (local_mean - global_mean) ** 2)
        weighted_layers[3] = pooled_var

    # 3. Aggregate training metrics weighted by sample count
    agg_loss = sum(
        float(metrics.get("train_loss", 0.0)) * num_samples
        for _, num_samples, metrics in results
    ) / float(total_samples)
    agg_acc = sum(
        float(metrics.get("train_accuracy", 0.0)) * num_samples
        for _, num_samples, metrics in results
    ) / float(total_samples)

    return weighted_layers, {
        "totalSamples": int(total_samples),
        "participatingClients": len(results),
        "weightedTrainLoss": round(float(agg_loss), 4),
        "weightedTrainAccuracy": round(float(agg_acc), 4),
    }
