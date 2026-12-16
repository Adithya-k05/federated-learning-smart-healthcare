"""
fl_server.py — Central Flower Federated Learning Coordinator & FedAvg Aggregator
================================================================================
Coordinates multi-round Federated Learning across administrator-selected hospitals:

Mandatory Rules Enforced:
1. Approval alone does not enable participation.
2. Only APPROVED, CONNECTED (live running client process + verified local dataset),
   and Administrator-SELECTED hospitals may participate in a training round.
3. Unselected or suspended hospitals are strictly excluded and never contacted.
4. Performs genuine Federated Averaging (FedAvg) weighted by local sample counts.
5. Redistributes the aggregated global model back to participating hospitals.
6. Evaluates the global model on the separate held-out test dataset (`data/test/test_data.csv`).
7. Persists global model parameters and round evaluation history to `fl_engine/models/global_model.json`.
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
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ml_compat import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    ZERO_IMPUTE_COLUMNS,
    SklearnLogisticRegression,
    compute_classification_metrics,
    fedavg_aggregate,
)

BASE_DIR = Path(__file__).resolve().parent.parent
TEST_CSV = BASE_DIR / "data" / "test" / "test_data.csv"
MODELS_DIR = Path(__file__).resolve().parent / "models"
GLOBAL_MODEL_PATH = MODELS_DIR / "global_model.json"


def http_json_request(
    url: str, method: str = "GET", payload: Optional[Dict[str, Any]] = None, timeout: float = 10.0
) -> Dict[str, Any]:
    data_bytes = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data_bytes = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify_hospital_client_online(host: str, port: int) -> Tuple[bool, Dict[str, Any]]:
    """Verify that the hospital's Flower client process is genuinely running and dataset-ready."""
    try:
        info = http_json_request(f"http://{host}:{port}/health", method="GET", timeout=3.0)
        is_ok = (
            info.get("status") == "ONLINE"
            and bool(info.get("datasetVerified"))
            and int(info.get("localSampleCount", 0)) > 0
        )
        return is_ok, info
    except Exception as exc:
        return False, {"error": str(exc)}


def evaluate_global_parameters_on_test_set(
    parameters: List[np.ndarray], test_csv_path: Path = TEST_CSV
) -> Dict[str, Any]:
    """
    Evaluate aggregated global model parameters on the separate held-out test dataset.
    Uses ONLY the aggregated training medians and scaler statistics from `parameters`
    to prevent any data leakage from the test set.
    """
    if not test_csv_path.exists():
        raise FileNotFoundError(f"Global test dataset not found at {test_csv_path}")

    df = pd.read_csv(test_csv_path)
    features_df = df[FEATURE_COLUMNS].astype(np.float64).copy()
    y_test = df[TARGET_COLUMN].to_numpy(dtype=np.int64)

    coef = np.asarray(parameters[0], dtype=np.float64).reshape(1, len(FEATURE_COLUMNS))
    intercept = np.asarray(parameters[1], dtype=np.float64).reshape(1)
    mean_vec = np.asarray(parameters[2], dtype=np.float64).reshape(len(FEATURE_COLUMNS))
    var_vec = np.asarray(parameters[3], dtype=np.float64).reshape(len(FEATURE_COLUMNS))
    medians_vec = np.asarray(parameters[4], dtype=np.float64).reshape(
        len(ZERO_IMPUTE_COLUMNS)
    )

    for idx, col in enumerate(ZERO_IMPUTE_COLUMNS):
        features_df.loc[features_df[col] <= 0, col] = float(medians_vec[idx])

    X_test_clean = features_df.to_numpy(dtype=np.float64)
    scale = np.sqrt(np.maximum(var_vec, 1e-12))
    scale[scale == 0.0] = 1.0
    X_test_scaled = (X_test_clean - mean_vec) / scale

    model = SklearnLogisticRegression()
    model.classes_ = np.array([0, 1], dtype=np.int64)
    model.coef_ = coef
    model.intercept_ = intercept

    y_prob = model.predict_proba(X_test_scaled)[:, 1]
    y_pred = model.predict(X_test_scaled)
    metrics = compute_classification_metrics(y_test, y_pred, y_prob)
    return metrics


def load_existing_global_parameters() -> Optional[List[np.ndarray]]:
    if not GLOBAL_MODEL_PATH.exists():
        return None
    try:
        data = json.loads(GLOBAL_MODEL_PATH.read_text(encoding="utf-8"))
        raw_params = data.get("rawParameters")
        if raw_params and len(raw_params) == 5:
            return [np.asarray(p, dtype=np.float64) for p in raw_params]
    except Exception:
        pass
    return None


def run_federated_training_session(
    round_number: int,
    num_sub_rounds: int,
    local_epochs: int,
    selected_hospitals: List[Dict[str, Any]],
    c_reg: float = 1.0,
    reset_weights: bool = False,
) -> Dict[str, Any]:
    start_time = time.time()

    if not selected_hospitals:
        raise ValueError("No hospitals were selected for the training round.")

    verified_clients: List[Dict[str, Any]] = []
    for hosp in selected_hospitals:
        code = hosp.get("hospitalCode", "UNKNOWN")
        approval = hosp.get("approvalStatus", "")
        selected = bool(hosp.get("selected", False))
        host = hosp.get("host", "127.0.0.1")
        port = int(hosp.get("port", 0))

        if approval != "APPROVED":
            raise PermissionError(
                f"Coordinator rejected {code}: hospital status is '{approval}' (must be APPROVED)."
            )
        if not selected:
            raise PermissionError(
                f"Coordinator rejected {code}: hospital was not selected by administrator."
            )
        is_online, health_info = verify_hospital_client_online(host, port)
        if not is_online:
            raise ConnectionError(
                f"Coordinator rejected {code}: Flower client process at {host}:{port} is OFFLINE "
                f"or local dataset is unavailable ({health_info.get('error', 'unreachable')})."
            )
        verified_clients.append(
            {
                "hospitalCode": code,
                "hospitalName": hosp.get("hospitalName", code),
                "host": host,
                "port": port,
                "localSamples": int(health_info["localSampleCount"]),
                "datasetFile": health_info.get("datasetFileName", ""),
            }
        )

    global_params: List[np.ndarray] = []
    if not reset_weights:
        loaded = load_existing_global_parameters()
        if loaded is not None:
            global_params = loaded

    sub_round_history: List[Dict[str, Any]] = []
    client_round_metrics: Dict[str, Dict[str, Any]] = {}

    for sub_r in range(1, max(1, num_sub_rounds) + 1):
        fit_results: List[Tuple[List[np.ndarray], int, Dict[str, Any]]] = []

        for client_meta in verified_clients:
            host = client_meta["host"]
            port = client_meta["port"]
            code = client_meta["hospitalCode"]

            resp = http_json_request(
                f"http://{host}:{port}/fl/fit",
                method="POST",
                payload={
                    "parameters": [p.tolist() for p in global_params],
                    "config": {
                        "server_round": round_number,
                        "sub_round": sub_r,
                        "local_epochs": local_epochs,
                        "c_reg": c_reg,
                    },
                },
                timeout=15.0,
            )

            client_params = [
                np.asarray(arr, dtype=np.float64) for arr in resp["parameters"]
            ]
            num_samples = int(resp["numSamples"])
            metrics = resp["metrics"]
            fit_results.append((client_params, num_samples, metrics))
            client_round_metrics[code] = {
                "hospitalCode": code,
                "hospitalName": client_meta["hospitalName"],
                "localSamples": num_samples,
                "localAccuracy": metrics["train_accuracy"],
                "localPrecision": metrics["train_precision"],
                "localRecall": metrics["train_recall"],
                "localF1": metrics["train_f1"],
                "localLoss": metrics["train_loss"],
            }

        global_params, agg_summary = fedavg_aggregate(fit_results)

        for client_meta in verified_clients:
            http_json_request(
                f"http://{client_meta['host']}:{client_meta['port']}/fl/set_global",
                method="POST",
                payload={"parameters": [p.tolist() for p in global_params]},
                timeout=10.0,
            )

        eval_metrics = evaluate_global_parameters_on_test_set(global_params)
        sub_round_history.append(
            {
                "subRound": sub_r,
                "globalTestMetrics": eval_metrics,
                "aggregationSummary": agg_summary,
            }
        )

    final_test_metrics = sub_round_history[-1]["globalTestMetrics"]
    final_agg_summary = sub_round_history[-1]["aggregationSummary"]
    duration_sec = round(time.time() - start_time, 3)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    coef_list = global_params[0].ravel().tolist()
    intercept_val = float(global_params[1].ravel()[0])
    mean_list = global_params[2].ravel().tolist()
    var_list = global_params[3].ravel().tolist()
    scale_list = np.sqrt(np.maximum(global_params[3].ravel(), 1e-12)).tolist()
    medians_list = global_params[4].ravel().tolist()

    model_artifact = {
        "modelType": "Federated Logistic Regression (FedAvg)",
        "framework": "Flower (flwr) + Scikit-Learn",
        "roundNumber": round_number,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "featureNames": FEATURE_COLUMNS,
        "zeroImputeColumns": ZERO_IMPUTE_COLUMNS,
        "coefficients": {
            feat: round(float(w), 6) for feat, w in zip(FEATURE_COLUMNS, coef_list)
        },
        "intercept": round(intercept_val, 6),
        "scalerMean": [round(float(x), 6) for x in mean_list],
        "scalerVar": [round(float(x), 6) for x in var_list],
        "scalerScale": [round(float(x), 6) for x in scale_list],
        "imputeMedians": {
            col: round(float(m), 4)
            for col, m in zip(ZERO_IMPUTE_COLUMNS, medians_list)
        },
        "rawParameters": [p.tolist() for p in global_params],
        "participatingHospitals": [c["hospitalCode"] for c in verified_clients],
        "totalTrainingSamples": final_agg_summary["totalSamples"],
        "evaluationMetrics": final_test_metrics,
    }
    GLOBAL_MODEL_PATH.write_text(
        json.dumps(model_artifact, indent=2), encoding="utf-8"
    )

    return {
        "status": "COMPLETED",
        "roundNumber": round_number,
        "aggregationAlgorithm": "FedAvg",
        "durationSeconds": duration_sec,
        "participatingHospitals": [c["hospitalCode"] for c in verified_clients],
        "hospitalDetails": list(client_round_metrics.values()),
        "totalSamplesAggregated": final_agg_summary["totalSamples"],
        "weightedLocalTrainLoss": final_agg_summary["weightedTrainLoss"],
        "weightedLocalTrainAccuracy": final_agg_summary["weightedTrainAccuracy"],
        "globalMetrics": final_test_metrics,
        "modelWeights": {
            "coefficients": model_artifact["coefficients"],
            "intercept": model_artifact["intercept"],
        },
        "completedAt": model_artifact["updatedAt"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Flower FedAvg Training Round Coordinator"
    )
    parser.add_argument(
        "--config-json",
        required=True,
        help="JSON string or path to JSON file specifying round configuration and selected hospitals",
    )
    args = parser.parse_args()

    cfg_arg = args.config_json.strip()
    if cfg_arg.startswith("{"):
        cfg = json.loads(cfg_arg)
    else:
        cfg = json.loads(Path(cfg_arg).read_text(encoding="utf-8"))

    try:
        result = run_federated_training_session(
            round_number=int(cfg.get("roundNumber", 1)),
            num_sub_rounds=int(cfg.get("numSubRounds", 3)),
            local_epochs=int(cfg.get("localEpochs", 2)),
            selected_hospitals=cfg.get("selectedHospitals", []),
            c_reg=float(cfg.get("cReg", 1.0)),
            reset_weights=bool(cfg.get("resetWeights", False)),
        )
        print(json.dumps(result))
    except Exception as exc:
        err_payload = {
            "status": "FAILED",
            "error": str(exc),
        }
        print(json.dumps(err_payload))
        sys.exit(1)


if __name__ == "__main__":
    main()
