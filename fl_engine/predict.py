"""
predict.py — Global Federated Model Diabetes Prediction Engine
==============================================================
Performs real diabetes risk prediction using the aggregated global Federated
Learning Logistic Regression model stored in `fl_engine/models/global_model.json`.
"""

from __future__ import annotations
import importlib.util, os, sys
class _LocalModuleFinder:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        if "." in fullname:
            return None
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), fullname + ".py")
        if os.path.isfile(p):
            return importlib.util.spec_from_file_location(fullname, p)
        return None
if _LocalModuleFinder not in sys.meta_path:
    sys.meta_path.insert(0, _LocalModuleFinder)
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict
import numpy as np
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ml_compat import FEATURE_COLUMNS, ZERO_IMPUTE_COLUMNS

GLOBAL_MODEL_PATH = Path(__file__).resolve().parent / "models" / "global_model.json"


def predict_diabetes(patient_features: Dict[str, Any]) -> Dict[str, Any]:
    if not GLOBAL_MODEL_PATH.exists():
        raise FileNotFoundError(
            "Global Federated Learning model has not been trained yet. "
            "Please complete at least one Federated Learning training round first."
        )

    artifact = json.loads(GLOBAL_MODEL_PATH.read_text(encoding="utf-8"))
    raw_params = artifact["rawParameters"]
    coef = np.asarray(raw_params[0], dtype=np.float64).reshape(-1)
    intercept = float(np.asarray(raw_params[1], dtype=np.float64).ravel()[0])
    mean_vec = np.asarray(raw_params[2], dtype=np.float64).reshape(-1)
    var_vec = np.asarray(raw_params[3], dtype=np.float64).reshape(-1)
    medians_vec = np.asarray(raw_params[4], dtype=np.float64).reshape(-1)

    impute_map = dict(zip(ZERO_IMPUTE_COLUMNS, medians_vec.tolist()))

    raw_vector = []
    imputed_vector = []
    for feat in FEATURE_COLUMNS:
        if feat not in patient_features:
            raise ValueError(f"Missing required patient feature: {feat}")
        val = float(patient_features[feat])
        raw_vector.append(val)
        if feat in impute_map and val <= 0.0:
            imputed_vector.append(float(impute_map[feat]))
        else:
            imputed_vector.append(val)

    x_arr = np.array(imputed_vector, dtype=np.float64)
    scale = np.sqrt(np.maximum(var_vec, 1e-12))
    scale[scale == 0.0] = 1.0
    x_scaled = (x_arr - mean_vec) / scale

    logit = float(np.dot(x_scaled, coef) + intercept)
    probability = float(expit(logit))
    prediction = 1 if probability >= 0.5 else 0

    if probability >= 0.70:
        risk_level = "HIGH RISK"
        clinical_note = (
            "Elevated diabetes probability detected by the Global Federated Model. "
            "Recommend confirmatory HbA1c and fasting plasma glucose evaluation."
        )
    elif probability >= 0.40:
        risk_level = "MODERATE / BORDERLINE RISK"
        clinical_note = (
            "Borderline metabolic risk profile. Recommend lifestyle monitoring and "
            "follow-up oral glucose tolerance testing."
        )
    else:
        risk_level = "LOW RISK"
        clinical_note = (
            "Low predicted probability of diabetes onset based on current clinical biomarkers."
        )

    contributions = {}
    for feat, s_val, w_val in zip(FEATURE_COLUMNS, x_scaled.tolist(), coef.tolist()):
        contributions[feat] = round(float(s_val * w_val), 4)

    return {
        "prediction": prediction,
        "predictionLabel": "Diabetic (Positive)" if prediction == 1 else "Non-Diabetic (Negative)",
        "probability": round(probability, 4),
        "probabilityPercent": round(probability * 100.0, 2),
        "riskLevel": risk_level,
        "clinicalRecommendation": clinical_note,
        "modelRoundNumber": int(artifact.get("roundNumber", 1)),
        "modelUpdatedAt": artifact.get("updatedAt"),
        "participatingHospitalsInModel": artifact.get("participatingHospitals", []),
        "featureContributions": contributions,
        "inputFeatures": {feat: raw_vector[i] for i, feat in enumerate(FEATURE_COLUMNS)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Global Federated Model Diabetes Predictor")
    parser.add_argument("--features-json", required=True, help="JSON string of 8 patient features")
    args = parser.parse_args()

    try:
        features = json.loads(args.features_json)
        res = predict_diabetes(features)
        print(json.dumps(res))
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
