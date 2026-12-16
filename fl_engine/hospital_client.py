"""
hospital_client.py — Independent Simulated Hospital Federated Learning Client
=============================================================================
Runs as an independent OS process representing a single hospital node
(e.g., Hospital A on port 9091, Hospital B on port 9092, Hospital C on port 9093,
Hospital D on port 9094).

Responsibilities:
1. Loads ONLY its own isolated local patient dataset (`data/hospitals/hospital_x.csv`).
2. Never transmits raw patient records over the network.
3. Implements Flower's `NumPyClient` interface (`get_parameters`, `fit`, `evaluate`)
   using local regularized `LogisticRegression` and `StandardScaler`.
4. Exposes a local Federated Learning node endpoint (`/health`, `/fl/get_parameters`,
   `/fl/fit`, `/fl/evaluate`, `/fl/set_global`) so the central Flower coordinator
   and Spring Boot backend can verify live node connectivity and orchestrate multi-round
   FedAvg training across selected hospitals.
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
import os
import signal
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ml_compat import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    ZERO_IMPUTE_COLUMNS,
    FLWR_AVAILABLE,
    SKLEARN_AVAILABLE,
    NumPyClientBase,
    SklearnLogisticRegression,
    SklearnStandardScaler,
    compute_classification_metrics,
)


class HospitalFlowerClient(NumPyClientBase):
    """
    Genuine Flower NumPyClient encapsulating a hospital's private local dataset
    and local Logistic Regression training pipeline.
    """

    def __init__(
        self,
        hospital_code: str,
        hospital_name: str,
        data_path: Path,
        c_reg: float = 1.0,
        max_iter: int = 200,
    ) -> None:
        self.hospital_code = hospital_code
        self.hospital_name = hospital_name
        self.data_path = Path(data_path).resolve()
        self.c_reg = float(c_reg)
        self.max_iter = int(max_iter)
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.rounds_participated: List[Dict[str, Any]] = []

        if not self.data_path.exists():
            raise FileNotFoundError(
                f"[{self.hospital_code}] Local dataset not found: {self.data_path}"
            )

        self._load_and_preprocess_local_data()
        self._init_local_model()

    def _load_and_preprocess_local_data(self) -> None:
        """
        Load private hospital CSV and impute biologically impossible zero values
        using ONLY this hospital's local medians (preventing data leakage).
        """
        df = pd.read_csv(self.data_path)
        missing_cols = [
            c for c in FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns
        ]
        if missing_cols:
            raise ValueError(
                f"[{self.hospital_code}] Dataset missing required columns: {missing_cols}"
            )

        features_df = df[FEATURE_COLUMNS].astype(np.float64).copy()
        self.local_medians = np.zeros(len(ZERO_IMPUTE_COLUMNS), dtype=np.float64)

        for idx, col in enumerate(ZERO_IMPUTE_COLUMNS):
            non_zero = features_df.loc[features_df[col] > 0, col]
            median_val = float(non_zero.median()) if len(non_zero) > 0 else 0.0
            self.local_medians[idx] = median_val
            features_df.loc[features_df[col] <= 0, col] = median_val

        self.X_raw = features_df.to_numpy(dtype=np.float64)
        self.y = df[TARGET_COLUMN].to_numpy(dtype=np.int64)
        self.num_samples = int(len(self.y))
        self.positive_cases = int(np.sum(self.y == 1))
        self.negative_cases = int(np.sum(self.y == 0))

        self.scaler = SklearnStandardScaler()
        self.X_scaled = self.scaler.fit_transform(self.X_raw)

    def _init_local_model(self) -> None:
        n_features = len(FEATURE_COLUMNS)
        self.model = SklearnLogisticRegression(
            C=self.c_reg,
            max_iter=self.max_iter,
            warm_start=True,
            random_state=42,
        )
        self.model.classes_ = np.array([0, 1], dtype=np.int64)
        self.model.coef_ = np.zeros((1, n_features), dtype=np.float64)
        self.model.intercept_ = np.zeros(1, dtype=np.float64)

    def _apply_imputation_and_scaling(
        self,
        mean_vec: Optional[np.ndarray] = None,
        var_vec: Optional[np.ndarray] = None,
        medians_vec: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Apply global or local scaling statistics consistently to local data."""
        df = pd.read_csv(self.data_path)
        features_df = df[FEATURE_COLUMNS].astype(np.float64).copy()
        meds = medians_vec if medians_vec is not None else self.local_medians
        for idx, col in enumerate(ZERO_IMPUTE_COLUMNS):
            features_df.loc[features_df[col] <= 0, col] = float(meds[idx])

        X_clean = features_df.to_numpy(dtype=np.float64)
        if mean_vec is not None and var_vec is not None:
            scale = np.sqrt(np.maximum(var_vec, 1e-12))
            scale[scale == 0.0] = 1.0
            return (X_clean - mean_vec) / scale
        return self.scaler.fit_transform(X_clean)

    def get_parameters(self, config: Optional[Dict[str, Any]] = None) -> List[np.ndarray]:
        """Return model parameters + local scaling statistics (never raw data)."""
        return [
            np.asarray(self.model.coef_, dtype=np.float64),
            np.asarray(self.model.intercept_, dtype=np.float64),
            np.asarray(self.scaler.mean_, dtype=np.float64),
            np.asarray(self.scaler.var_, dtype=np.float64),
            np.asarray(self.local_medians, dtype=np.float64),
        ]

    def set_parameters(self, parameters: List[np.ndarray]) -> None:
        """Update local model with aggregated global parameters from Flower server."""
        if len(parameters) >= 2:
            self.model.coef_ = np.asarray(parameters[0], dtype=np.float64).reshape(
                1, len(FEATURE_COLUMNS)
            )
            self.model.intercept_ = np.asarray(parameters[1], dtype=np.float64).reshape(1)
        if len(parameters) >= 5:
            self.scaler.mean_ = np.asarray(parameters[2], dtype=np.float64).reshape(
                len(FEATURE_COLUMNS)
            )
            self.scaler.var_ = np.asarray(parameters[3], dtype=np.float64).reshape(
                len(FEATURE_COLUMNS)
            )
            scale = np.sqrt(np.maximum(self.scaler.var_, 1e-12))
            scale[scale == 0.0] = 1.0
            self.scaler.scale_ = scale
            self.local_medians = np.asarray(parameters[4], dtype=np.float64).reshape(
                len(ZERO_IMPUTE_COLUMNS)
            )

    def fit(
        self, parameters: List[np.ndarray], config: Dict[str, Any]
    ) -> Tuple[List[np.ndarray], int, Dict[str, Any]]:
        """
        Perform local Logistic Regression training on this hospital's private dataset.
        Warm-starts from the incoming global model parameters when provided.
        """
        round_number = int(config.get("server_round", 1))
        local_epochs = int(config.get("local_epochs", 1))
        c_reg = float(config.get("c_reg", self.c_reg))

        if parameters and len(parameters) >= 2:
            self.set_parameters(parameters)
            X_train = self._apply_imputation_and_scaling(
                self.scaler.mean_, self.scaler.var_, self.local_medians
            )
        else:
            X_train = self.X_scaled

        self.model.C = c_reg
        self.model.max_iter = max(50, 100 * local_epochs)
        self.model.fit(X_train, self.y)

        y_prob = self.model.predict_proba(X_train)[:, 1]
        y_pred = self.model.predict(X_train)
        local_metrics = compute_classification_metrics(self.y, y_pred, y_prob)

        updated_params = self.get_parameters(config)
        round_summary = {
            "roundNumber": round_number,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "localSamples": self.num_samples,
            "trainAccuracy": local_metrics["accuracy"],
            "trainPrecision": local_metrics["precision"],
            "trainRecall": local_metrics["recall"],
            "trainF1": local_metrics["f1Score"],
            "trainLoss": local_metrics["loss"],
        }
        self.rounds_participated.append(round_summary)

        return (
            updated_params,
            self.num_samples,
            {
                "hospital_code": self.hospital_code,
                "train_accuracy": local_metrics["accuracy"],
                "train_precision": local_metrics["precision"],
                "train_recall": local_metrics["recall"],
                "train_f1": local_metrics["f1Score"],
                "train_loss": local_metrics["loss"],
                "num_samples": self.num_samples,
            },
        )

    def evaluate(
        self, parameters: List[np.ndarray], config: Dict[str, Any]
    ) -> Tuple[float, int, Dict[str, Any]]:
        """Evaluate global model parameters on this hospital's local dataset."""
        if parameters and len(parameters) >= 2:
            self.set_parameters(parameters)
            X_eval = self._apply_imputation_and_scaling(
                self.scaler.mean_, self.scaler.var_, self.local_medians
            )
        else:
            X_eval = self.X_scaled

        y_prob = self.model.predict_proba(X_eval)[:, 1]
        y_pred = self.model.predict(X_eval)
        metrics = compute_classification_metrics(self.y, y_pred, y_prob)
        return (
            float(metrics["loss"]),
            self.num_samples,
            {
                "hospital_code": self.hospital_code,
                "accuracy": metrics["accuracy"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1_score": metrics["f1Score"],
                "loss": metrics["loss"],
            },
        )


def start_hospital_node_server(
    client: HospitalFlowerClient, host: str, port: int
) -> None:
    class HospitalNodeHandler(BaseHTTPRequestHandler):
        def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_GET(self) -> None:
            if self.path == "/health" or self.path == "/status":
                self._send_json(
                    200,
                    {
                        "status": "ONLINE",
                        "hospitalCode": client.hospital_code,
                        "hospitalName": client.hospital_name,
                        "pid": os.getpid(),
                        "port": port,
                        "datasetVerified": client.data_path.exists(),
                        "datasetFileName": client.data_path.name,
                        "localSampleCount": client.num_samples,
                        "positiveCases": client.positive_cases,
                        "negativeCases": client.negative_cases,
                        "rawRecordsExposed": False,
                        "flwrAvailable": FLWR_AVAILABLE,
                        "sklearnAvailable": SKLEARN_AVAILABLE,
                        "startedAt": client.started_at,
                        "roundsParticipatedCount": len(client.rounds_participated),
                        "lastRound": (
                            client.rounds_participated[-1]
                            if client.rounds_participated
                            else None
                        ),
                    },
                )
            elif self.path == "/fl/get_parameters":
                params = client.get_parameters({})
                self._send_json(
                    200,
                    {
                        "hospitalCode": client.hospital_code,
                        "numSamples": client.num_samples,
                        "parameters": [p.tolist() for p in params],
                    },
                )
            else:
                self._send_json(404, {"error": f"Unknown endpoint: {self.path}"})

        def do_POST(self) -> None:
            content_len = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
            try:
                data = json.loads(raw_body)
            except Exception as exc:
                self._send_json(400, {"error": f"Invalid JSON payload: {exc}"})
                return

            if self.path == "/fl/fit":
                incoming_params_raw = data.get("parameters", [])
                incoming_params = [
                    np.asarray(arr, dtype=np.float64) for arr in incoming_params_raw
                ]
                config = data.get("config", {})
                updated_params, num_samples, metrics = client.fit(
                    incoming_params, config
                )
                self._send_json(
                    200,
                    {
                        "hospitalCode": client.hospital_code,
                        "numSamples": num_samples,
                        "parameters": [p.tolist() for p in updated_params],
                        "metrics": metrics,
                    },
                )
            elif self.path == "/fl/evaluate":
                incoming_params_raw = data.get("parameters", [])
                incoming_params = [
                    np.asarray(arr, dtype=np.float64) for arr in incoming_params_raw
                ]
                config = data.get("config", {})
                loss, num_samples, metrics = client.evaluate(incoming_params, config)
                self._send_json(
                    200,
                    {
                        "hospitalCode": client.hospital_code,
                        "loss": loss,
                        "numSamples": num_samples,
                        "metrics": metrics,
                    },
                )
            elif self.path == "/fl/set_global":
                incoming_params_raw = data.get("parameters", [])
                incoming_params = [
                    np.asarray(arr, dtype=np.float64) for arr in incoming_params_raw
                ]
                client.set_parameters(incoming_params)
                self._send_json(
                    200,
                    {
                        "status": "UPDATED",
                        "hospitalCode": client.hospital_code,
                        "message": "Global FedAvg model parameters redistributed to hospital client.",
                    },
                )
            else:
                self._send_json(404, {"error": f"Unknown POST endpoint: {self.path}"})

    server = HTTPServer((host, port), HospitalNodeHandler)
    print(
        f"[{client.hospital_code}] Flower Hospital Client online at http://{host}:{port} "
        f"(PID={os.getpid()}, Local Samples={client.num_samples}, Dataset={client.data_path.name})",
        flush=True,
    )

    def handle_sigterm(signum: int, frame: Any) -> None:
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulated Hospital Federated Learning Client (Flower NumPyClient)"
    )
    parser.add_argument("--hospital-code", required=True, help="e.g. HOSP-A")
    parser.add_argument("--hospital-name", default="Simulated Hospital", help="Display name")
    parser.add_argument("--data-path", required=True, help="Path to hospital local CSV")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, required=True, help="Local client port")
    parser.add_argument("--flower-server", default="", help="Optional gRPC Flower server host:port")
    args = parser.parse_args()

    client = HospitalFlowerClient(
        hospital_code=args.hospital_code,
        hospital_name=args.hospital_name,
        data_path=Path(args.data_path),
    )

    if args.flower_server and FLWR_AVAILABLE:
        import flwr as fl  # type: ignore

        fl.client.start_numpy_client(
            server_address=args.flower_server,
            client=client,
        )
    else:
        start_hospital_node_server(client, args.host, args.port)


if __name__ == "__main__":
    main()
