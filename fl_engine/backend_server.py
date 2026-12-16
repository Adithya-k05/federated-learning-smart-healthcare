"""
backend_server.py — Integrated Backend API & Static Resource Server
===================================================================
Implements the exact Spring Boot REST API contracts, relational database schema
(users, hospitals, training_rounds, round_participations, prediction_records),
Spring Security Basic/Session authentication, and static resource serving on
port 8080 when running in environments without a local Maven/PostgreSQL daemon,
while delegating all Federated Learning and inference to the independent
`hospital_client.py`, `fl_server.py`, `client_manager.py`, and `predict.py` processes.
"""

from __future__ import annotations
import importlib.util
import os
import sys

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
import base64
import hashlib
import http.cookies
import json
import mimetypes
import secrets
import signal
import sqlite3
import tempfile
import subprocess
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import urllib.request
def verify_hospital_client_online(host: str, port: int) -> Tuple[bool, Dict[str, Any]]:
    try:
        req = urllib.request.Request(f"http://{host}:{port}/health", headers={"Accept": "application/json"}, method="GET")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        is_ok = info.get("status") == "ONLINE" and bool(info.get("datasetVerified")) and int(info.get("localSampleCount", 0)) > 0
        return is_ok, info
    except Exception as exc:
        return False, {"error": str(exc)}


BASE_DIR = Path(__file__).resolve().parent.parent
FL_ENGINE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "backend" / "src" / "main" / "resources" / "static"
DB_PATH = Path(tempfile.gettempdir()) / "fl_healthcare_metadata.db"

SESSIONS: Dict[str, str] = {}


def _hash_password(password: str) -> str:
    return hashlib.sha256(("fl_health_salt:" + password).encode("utf-8")).hexdigest()


def get_db_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_database(reset: bool = False) -> None:
    if reset and DB_PATH.exists():
        DB_PATH.unlink()

    conn = get_db_connection()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'ROLE_ADMIN',
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS hospitals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hospital_code TEXT NOT NULL UNIQUE,
            hospital_name TEXT NOT NULL,
            location TEXT NOT NULL,
            contact_email TEXT NOT NULL,
            client_host TEXT NOT NULL DEFAULT '127.0.0.1',
            client_port INTEGER NOT NULL UNIQUE,
            dataset_path TEXT NOT NULL,
            local_sample_count INTEGER NOT NULL DEFAULT 0,
            approval_status TEXT NOT NULL DEFAULT 'PENDING',
            selected_for_round INTEGER NOT NULL DEFAULT 0,
            registered_at TEXT NOT NULL,
            approved_at TEXT
        );

        CREATE TABLE IF NOT EXISTS training_rounds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            round_number INTEGER NOT NULL UNIQUE,
            status TEXT NOT NULL,
            aggregation_algorithm TEXT NOT NULL DEFAULT 'FedAvg',
            num_sub_rounds INTEGER NOT NULL DEFAULT 3,
            local_epochs INTEGER NOT NULL DEFAULT 2,
            participating_count INTEGER NOT NULL DEFAULT 0,
            total_samples INTEGER NOT NULL DEFAULT 0,
            accuracy REAL,
            precision_score REAL,
            recall_score REAL,
            f1_score REAL,
            loss REAL,
            true_negatives INTEGER,
            false_positives INTEGER,
            false_negatives INTEGER,
            true_positives INTEGER,
            duration_seconds REAL,
            model_weights_json TEXT,
            started_at TEXT NOT NULL,
            completed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS round_participations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            round_id INTEGER NOT NULL,
            round_number INTEGER NOT NULL,
            hospital_id INTEGER NOT NULL,
            hospital_code TEXT NOT NULL,
            hospital_name TEXT NOT NULL,
            local_samples INTEGER NOT NULL,
            local_accuracy REAL,
            local_precision REAL,
            local_recall REAL,
            local_f1 REAL,
            local_loss REAL,
            participated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS prediction_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_identifier TEXT,
            pregnancies REAL NOT NULL,
            glucose REAL NOT NULL,
            blood_pressure REAL NOT NULL,
            skin_thickness REAL NOT NULL,
            insulin REAL NOT NULL,
            bmi REAL NOT NULL,
            diabetes_pedigree_function REAL NOT NULL,
            age REAL NOT NULL,
            predicted_outcome INTEGER NOT NULL,
            prediction_label TEXT NOT NULL,
            probability REAL NOT NULL,
            risk_level TEXT NOT NULL,
            model_round_number INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    now = datetime.now(timezone.utc).isoformat()
    cur.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (username, password_hash, full_name, role, enabled, created_at) VALUES (?, ?, ?, ?, 1, ?)",
            ("admin", _hash_password("admin123"), "Chief Medical FL Administrator", "ROLE_ADMIN", now),
        )

    initial_hospitals = [
        ("HOSP-A", "Hospital A (Apollo Metro General)", "Chennai, Tamil Nadu", "fl-node-a@apollometro.org", "127.0.0.1", 9091, "data/hospitals/hospital_a.csv", 153, "APPROVED", 1, now, now),
        ("HOSP-B", "Hospital B (Fortis Regional Care)", "Bengaluru, Karnataka", "fl-node-b@fortisregional.org", "127.0.0.1", 9092, "data/hospitals/hospital_b.csv", 154, "APPROVED", 1, now, now),
        ("HOSP-C", "Hospital C (AIIMS Community Health)", "Hyderabad, Telangana", "fl-node-c@aiimscommunity.org", "127.0.0.1", 9093, "data/hospitals/hospital_c.csv", 153, "APPROVED", 1, now, now),
    ]
    for h in initial_hospitals:
        cur.execute("SELECT COUNT(*) FROM hospitals WHERE hospital_code = ?", (h[0],))
        if cur.fetchone()[0] == 0:
            cur.execute(
                """INSERT INTO hospitals (
                    hospital_code, hospital_name, location, contact_email,
                    client_host, client_port, dataset_path, local_sample_count,
                    approval_status, selected_for_round, registered_at, approved_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                h,
            )

    conn.commit()
    conn.close()


def _row_to_hospital_dict(row: sqlite3.Row, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    host = row["client_host"]
    port = int(row["client_port"])
    is_online, health = verify_hospital_client_online(host, port)
    sample_count = int(row["local_sample_count"])
    client_pid = None
    if is_online:
        client_pid = health.get("pid")
        live_samples = int(health.get("localSampleCount", 0))
        if live_samples > 0 and live_samples != sample_count and conn is not None:
            sample_count = live_samples
            conn.execute(
                "UPDATE hospitals SET local_sample_count = ? WHERE id = ?",
                (sample_count, row["id"]),
            )
            conn.commit()

    return {
        "id": int(row["id"]),
        "hospitalCode": row["hospital_code"],
        "hospitalName": row["hospital_name"],
        "location": row["location"],
        "contactEmail": row["contact_email"],
        "clientHost": host,
        "clientPort": port,
        "datasetPath": row["dataset_path"],
        "localSampleCount": sample_count,
        "approvalStatus": row["approval_status"],
        "selectedForRound": bool(row["selected_for_round"]),
        "registeredAt": row["registered_at"],
        "approvedAt": row["approved_at"],
        "connectionStatus": "ONLINE" if is_online else "OFFLINE",
        "clientPid": client_pid,
    }


def _row_to_round_dict(row: sqlite3.Row, conn: sqlite3.Connection) -> Dict[str, Any]:
    cur = conn.cursor()
    cur.execute(
        "SELECT hospital_code FROM round_participations WHERE round_number = ? ORDER BY hospital_code ASC",
        (row["round_number"],),
    )
    codes = [r[0] for r in cur.fetchall()]
    return {
        "id": int(row["id"]),
        "roundNumber": int(row["round_number"]),
        "status": row["status"],
        "aggregationAlgorithm": row["aggregation_algorithm"],
        "numSubRounds": int(row["num_sub_rounds"]),
        "localEpochs": int(row["local_epochs"]),
        "participatingCount": int(row["participating_count"]),
        "totalSamples": int(row["total_samples"]),
        "accuracy": row["accuracy"],
        "precisionScore": row["precision_score"],
        "recallScore": row["recall_score"],
        "f1Score": row["f1_score"],
        "loss": row["loss"],
        "trueNegatives": row["true_negatives"],
        "falsePositives": row["false_positives"],
        "falseNegatives": row["false_negatives"],
        "truePositives": row["true_positives"],
        "durationSeconds": row["duration_seconds"],
        "modelWeightsJson": row["model_weights_json"],
        "startedAt": row["started_at"],
        "completedAt": row["completed_at"],
        "participatingHospitals": codes,
    }


class BackendRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(
        self,
        status: int,
        payload: Any,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(
            status,
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": status,
                "error": "Error",
                "message": message,
            },
        )

    def _authenticate(self) -> Optional[str]:
        # 1. Check Basic Auth header
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
                if ":" in decoded:
                    username, password = decoded.split(":", 1)
                    conn = get_db_connection()
                    row = conn.execute(
                        "SELECT username, password_hash, enabled FROM users WHERE username = ?",
                        (username,),
                    ).fetchone()
                    conn.close()
                    if row and row["enabled"] and row["password_hash"] == _hash_password(password):
                        return str(row["username"])
            except Exception:
                pass

        # 2. Check session cookie
        cookie_header = self.headers.get("Cookie", "")
        if cookie_header:
            c = http.cookies.SimpleCookie()
            c.load(cookie_header)
            if "FLSESSIONID" in c:
                sid = c["FLSESSIONID"].value
                if sid in SESSIONS:
                    return SESSIONS[sid]
        return None

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/auth/status":
            user = self._authenticate()
            self._send_json(
                200,
                {
                    "authenticated": bool(user),
                    "username": user or "",
                    "role": "ROLE_ADMIN" if user else "",
                },
            )
            return

        if path.startswith("/api/"):
            user = self._authenticate()
            if not user:
                self._send_error_json(401, "Unauthorized: Admin login required.")
                return

            conn = get_db_connection()
            try:
                if path == "/api/hospitals":
                    rows = conn.execute("SELECT * FROM hospitals ORDER BY id ASC").fetchall()
                    hospitals = [_row_to_hospital_dict(r, conn) for r in rows]
                    self._send_json(200, hospitals)
                    return

                if path == "/api/dashboard/summary":
                    h_rows = conn.execute("SELECT * FROM hospitals ORDER BY id ASC").fetchall()
                    hospitals = [_row_to_hospital_dict(r, conn) for r in h_rows]
                    r_rows = conn.execute("SELECT * FROM training_rounds ORDER BY round_number DESC").fetchall()
                    rounds = [_row_to_round_dict(r, conn) for r in r_rows]
                    completed_rounds = [r for r in rounds if r["status"] == "COMPLETED"]
                    latest = completed_rounds[0] if completed_rounds else None

                    self._send_json(
                        200,
                        {
                            "totalHospitals": len(hospitals),
                            "approvedHospitals": sum(1 for h in hospitals if h["approvalStatus"] == "APPROVED"),
                            "pendingHospitals": sum(1 for h in hospitals if h["approvalStatus"] == "PENDING"),
                            "suspendedHospitals": sum(1 for h in hospitals if h["approvalStatus"] == "SUSPENDED"),
                            "onlineHospitals": sum(1 for h in hospitals if h["connectionStatus"] == "ONLINE"),
                            "selectedHospitals": sum(1 for h in hospitals if h["selectedForRound"]),
                            "currentTrainingRound": latest["roundNumber"] if latest else 0,
                            "totalCompletedRounds": len(completed_rounds),
                            "latestGlobalMetrics": latest,
                            "hospitals": hospitals,
                        },
                    )
                    return

                if path == "/api/training/rounds":
                    r_rows = conn.execute("SELECT * FROM training_rounds ORDER BY round_number DESC").fetchall()
                    rounds = [_row_to_round_dict(r, conn) for r in r_rows]
                    self._send_json(200, rounds)
                    return

                if path == "/api/analytics":
                    r_rows = conn.execute("SELECT * FROM training_rounds ORDER BY round_number DESC").fetchall()
                    rounds = [_row_to_round_dict(r, conn) for r in r_rows]
                    completed_rounds = [r for r in rounds if r["status"] == "COMPLETED"]
                    p_rows = conn.execute(
                        "SELECT * FROM round_participations ORDER BY round_number DESC, hospital_code ASC"
                    ).fetchall()
                    participations = [
                        {
                            "id": int(pr["id"]),
                            "roundId": int(pr["round_id"]),
                            "roundNumber": int(pr["round_number"]),
                            "hospitalId": int(pr["hospital_id"]),
                            "hospitalCode": pr["hospital_code"],
                            "hospitalName": pr["hospital_name"],
                            "localSamples": int(pr["local_samples"]),
                            "localAccuracy": pr["local_accuracy"],
                            "localPrecision": pr["local_precision"],
                            "localRecall": pr["local_recall"],
                            "localF1": pr["local_f1"],
                            "localLoss": pr["local_loss"],
                            "participatedAt": pr["participated_at"],
                        }
                        for pr in p_rows
                    ]
                    self._send_json(
                        200,
                        {
                            "latestRound": completed_rounds[0] if completed_rounds else None,
                            "trainingHistory": rounds,
                            "participationHistory": participations,
                        },
                    )
                    return

                if path == "/api/prediction/history":
                    pred_rows = conn.execute(
                        "SELECT * FROM prediction_records ORDER BY id DESC LIMIT 20"
                    ).fetchall()
                    history = [
                        {
                            "id": int(p["id"]),
                            "patientIdentifier": p["patient_identifier"],
                            "pregnancies": p["pregnancies"],
                            "glucose": p["glucose"],
                            "bloodPressure": p["blood_pressure"],
                            "skinThickness": p["skin_thickness"],
                            "insulin": p["insulin"],
                            "bmi": p["bmi"],
                            "diabetesPedigreeFunction": p["diabetes_pedigree_function"],
                            "age": p["age"],
                            "predictedOutcome": int(p["predicted_outcome"]),
                            "predictionLabel": p["prediction_label"],
                            "probability": p["probability"],
                            "riskLevel": p["risk_level"],
                            "modelRoundNumber": int(p["model_round_number"]),
                            "createdAt": p["created_at"],
                        }
                        for p in pred_rows
                    ]
                    self._send_json(200, history)
                    return

                self._send_error_json(404, f"Unknown API endpoint: {path}")
            finally:
                conn.close()
            return

        # Serve static frontend files
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_error_json(404, f"File not found: {path}")
            return

        ctype, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_error_json(400, f"Invalid JSON request body: {exc}")
            return

        if path == "/api/auth/login":
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            conn = get_db_connection()
            row = conn.execute(
                "SELECT username, password_hash, enabled FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            conn.close()
            if not row or not row["enabled"] or row["password_hash"] != _hash_password(password):
                self._send_error_json(401, "Invalid username or password")
                return
            sid = secrets.token_hex(16)
            SESSIONS[sid] = username
            self._send_json(
                200,
                {
                    "authenticated": True,
                    "username": username,
                    "role": "ROLE_ADMIN",
                    "message": "Admin login successful",
                },
                extra_headers={"Set-Cookie": f"FLSESSIONID={sid}; Path=/; HttpOnly"},
            )
            return

        if path == "/api/auth/logout":
            self._send_json(
                200,
                {"authenticated": False, "message": "Logged out"},
                extra_headers={"Set-Cookie": "FLSESSIONID=; Path=/; Max-Age=0"},
            )
            return

        # Protected endpoints
        if path != "/api/hospitals/register":
            user = self._authenticate()
            if not user:
                self._send_error_json(401, "Unauthorized: Admin login required.")
                return

        conn = get_db_connection()
        try:
            if path == "/api/hospitals/register":
                code = str(body.get("hospitalCode", "")).strip().upper()
                name = str(body.get("hospitalName", "")).strip()
                location = str(body.get("location", "")).strip()
                email = str(body.get("contactEmail", "")).strip()
                host = str(body.get("clientHost", "127.0.0.1")).strip() or "127.0.0.1"
                port = int(body.get("clientPort", 0))
                dataset_path = str(body.get("datasetPath", "")).strip()

                if not code or not name or not location or not email or not dataset_path or port < 1024:
                    self._send_error_json(400, "All hospital registration fields and a valid port (>=1024) are required.")
                    return

                if conn.execute("SELECT 1 FROM hospitals WHERE hospital_code = ?", (code,)).fetchone():
                    self._send_error_json(400, f"Hospital code already registered: {code}")
                    return
                if conn.execute("SELECT 1 FROM hospitals WHERE client_port = ?", (port,)).fetchone():
                    self._send_error_json(400, f"Client port already assigned to another hospital: {port}")
                    return

                now = datetime.now(timezone.utc).isoformat()
                cur = conn.cursor()
                cur.execute(
                    """INSERT INTO hospitals (
                        hospital_code, hospital_name, location, contact_email,
                        client_host, client_port, dataset_path, local_sample_count,
                        approval_status, selected_for_round, registered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'PENDING', 0, ?)""",
                    (code, name, location, email, host, port, dataset_path, now),
                )
                conn.commit()
                new_row = conn.execute("SELECT * FROM hospitals WHERE id = ?", (cur.lastrowid,)).fetchone()
                self._send_json(200, _row_to_hospital_dict(new_row, conn))
                return

            # Hospital actions: /api/hospitals/{id}/{action}
            if path.startswith("/api/hospitals/"):
                parts = path.strip("/").split("/")
                if len(parts) == 4:
                    hosp_id = int(parts[2])
                    action = parts[3]
                    row = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                    if not row:
                        self._send_error_json(404, f"Hospital not found with ID: {hosp_id}")
                        return

                    if action == "approve":
                        now = datetime.now(timezone.utc).isoformat()
                        # Rule 1: Approval does NOT automatically select hospital for training
                        conn.execute(
                            "UPDATE hospitals SET approval_status = 'APPROVED', approved_at = ?, selected_for_round = 0 WHERE id = ?",
                            (now, hosp_id),
                        )
                        conn.commit()
                        updated = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                        self._send_json(200, _row_to_hospital_dict(updated, conn))
                        return

                    if action == "reject":
                        conn.execute(
                            "UPDATE hospitals SET approval_status = 'REJECTED', selected_for_round = 0 WHERE id = ?",
                            (hosp_id,),
                        )
                        conn.commit()
                        updated = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                        self._send_json(200, _row_to_hospital_dict(updated, conn))
                        return

                    if action == "suspend":
                        conn.execute(
                            "UPDATE hospitals SET approval_status = 'SUSPENDED', selected_for_round = 0 WHERE id = ?",
                            (hosp_id,),
                        )
                        conn.commit()
                        updated = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                        self._send_json(200, _row_to_hospital_dict(updated, conn))
                        return

                    if action == "select":
                        selected = bool(body.get("selected", False))
                        h_dict = _row_to_hospital_dict(row, conn)
                        if selected:
                            if h_dict["approvalStatus"] != "APPROVED":
                                self._send_error_json(
                                    409,
                                    f"Only APPROVED hospitals can be selected for training. Current status: {h_dict['approvalStatus']}",
                                )
                                return
                            if h_dict["connectionStatus"] != "ONLINE":
                                self._send_error_json(
                                    409,
                                    f"Cannot select {h_dict['hospitalCode']} because its Flower client process is OFFLINE. Start its client node first.",
                                )
                                return
                        conn.execute(
                            "UPDATE hospitals SET selected_for_round = ? WHERE id = ?",
                            (1 if selected else 0, hosp_id),
                        )
                        conn.commit()
                        updated = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                        self._send_json(200, _row_to_hospital_dict(updated, conn))
                        return

                    if action == "start-client":
                        proc = subprocess.run(
                            [
                                sys.executable,
                                str(FL_ENGINE_DIR / "client_manager.py"),
                                "start",
                                "--hospital-code",
                                row["hospital_code"],
                                "--hospital-name",
                                row["hospital_name"],
                                "--port",
                                str(row["client_port"]),
                                "--data-path",
                                row["dataset_path"],
                            ],
                            cwd=str(BASE_DIR),
                            capture_output=True,
                            text=True,
                        )
                        if proc.returncode != 0:
                            self._send_error_json(
                                409,
                                f"Failed to start Flower client for {row['hospital_code']}: {proc.stdout} {proc.stderr}".strip(),
                            )
                            return
                        updated = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hosp_id,)).fetchone()
                        h_dict = _row_to_hospital_dict(updated, conn)
                        self._send_json(
                            200,
                            {
                                "status": "ONLINE",
                                "hospitalCode": h_dict["hospitalCode"],
                                "clientPort": h_dict["clientPort"],
                                "clientPid": h_dict["clientPid"],
                                "localSampleCount": h_dict["localSampleCount"],
                            },
                        )
                        return

                    if action == "stop-client":
                        subprocess.run(
                            [
                                sys.executable,
                                str(FL_ENGINE_DIR / "client_manager.py"),
                                "stop",
                                "--hospital-code",
                                row["hospital_code"],
                            ],
                            cwd=str(BASE_DIR),
                            capture_output=True,
                            text=True,
                        )
                        conn.execute("UPDATE hospitals SET selected_for_round = 0 WHERE id = ?", (hosp_id,))
                        conn.commit()
                        self._send_json(200, {"status": "OFFLINE", "hospitalCode": row["hospital_code"]})
                        return

            if path == "/api/training/start":
                h_rows = conn.execute("SELECT * FROM hospitals ORDER BY id ASC").fetchall()
                all_hospitals = [_row_to_hospital_dict(r, conn) for r in h_rows]

                req_codes = body.get("selectedHospitalCodes")
                if isinstance(req_codes, list) and len(req_codes) > 0:
                    norm_codes = {str(c).strip().upper() for c in req_codes}
                    for h in all_hospitals:
                        if h["hospitalCode"] in norm_codes:
                            if h["approvalStatus"] != "APPROVED":
                                self._send_error_json(
                                    409,
                                    f"Hospital {h['hospitalCode']} is not APPROVED (status={h['approvalStatus']}) and cannot participate.",
                                )
                                return
                            if h["connectionStatus"] != "ONLINE":
                                self._send_error_json(
                                    409,
                                    f"Hospital {h['hospitalCode']} Flower client is OFFLINE on port {h['clientPort']} and cannot participate.",
                                )
                                return
                            conn.execute("UPDATE hospitals SET selected_for_round = 1 WHERE id = ?", (h["id"],))
                            h["selectedForRound"] = True
                        else:
                            conn.execute("UPDATE hospitals SET selected_for_round = 0 WHERE id = ?", (h["id"],))
                            h["selectedForRound"] = False
                    conn.commit()

                participating = []
                for h in all_hospitals:
                    if h["selectedForRound"]:
                        if h["approvalStatus"] != "APPROVED":
                            self._send_error_json(409, f"Hospital {h['hospitalCode']} is not APPROVED.")
                            return
                        if h["connectionStatus"] != "ONLINE":
                            self._send_error_json(409, f"Hospital {h['hospitalCode']} client is OFFLINE.")
                            return
                        participating.append(h)

                if not participating:
                    self._send_error_json(
                        409,
                        "At least one APPROVED, ONLINE, and SELECTED hospital is required to start Federated Learning.",
                    )
                    return

                max_round_row = conn.execute("SELECT COALESCE(MAX(round_number), 0) FROM training_rounds").fetchone()
                next_round = int(max_round_row[0]) + 1
                num_sub_rounds = int(body.get("numSubRounds", 3))
                local_epochs = int(body.get("localEpochs", 2))
                c_reg = float(body.get("cReg", 1.0))
                reset_weights = bool(body.get("resetWeights", False))
                started_at = datetime.now(timezone.utc).isoformat()

                cur = conn.cursor()
                cur.execute(
                    """INSERT INTO training_rounds (
                        round_number, status, aggregation_algorithm, num_sub_rounds,
                        local_epochs, participating_count, total_samples, started_at
                    ) VALUES (?, 'IN_PROGRESS', 'FedAvg', ?, ?, ?, 0, ?)""",
                    (next_round, num_sub_rounds, local_epochs, len(participating), started_at),
                )
                round_id = cur.lastrowid
                conn.commit()

                coord_cfg = {
                    "roundNumber": next_round,
                    "numSubRounds": num_sub_rounds,
                    "localEpochs": local_epochs,
                    "cReg": c_reg,
                    "resetWeights": reset_weights,
                    "selectedHospitals": [
                        {
                            "hospitalCode": h["hospitalCode"],
                            "hospitalName": h["hospitalName"],
                            "approvalStatus": h["approvalStatus"],
                            "selected": True,
                            "host": h["clientHost"],
                            "port": h["clientPort"],
                        }
                        for h in participating
                    ],
                }

                proc = subprocess.run(
                    [
                        sys.executable,
                        str(FL_ENGINE_DIR / "fl_server.py"),
                        "--config-json",
                        json.dumps(coord_cfg),
                    ],
                    cwd=str(BASE_DIR),
                    capture_output=True,
                    text=True,
                )
                lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                res_json = json.loads(lines[-1]) if lines else {"status": "FAILED", "error": proc.stderr}

                if proc.returncode != 0 or res_json.get("status") != "COMPLETED":
                    conn.execute(
                        "UPDATE training_rounds SET status = 'FAILED', completed_at = ? WHERE id = ?",
                        (datetime.now(timezone.utc).isoformat(), round_id),
                    )
                    conn.commit()
                    self._send_error_json(409, res_json.get("error", "Flower coordinator failed"))
                    return

                gm = res_json["globalMetrics"]
                completed_at = res_json.get("completedAt", datetime.now(timezone.utc).isoformat())
                conn.execute(
                    """UPDATE training_rounds SET
                        status = 'COMPLETED',
                        total_samples = ?,
                        accuracy = ?,
                        precision_score = ?,
                        recall_score = ?,
                        f1_score = ?,
                        loss = ?,
                        true_negatives = ?,
                        false_positives = ?,
                        false_negatives = ?,
                        true_positives = ?,
                        duration_seconds = ?,
                        model_weights_json = ?,
                        completed_at = ?
                    WHERE id = ?""",
                    (
                        int(res_json["totalSamplesAggregated"]),
                        float(gm["accuracy"]),
                        float(gm["precision"]),
                        float(gm["recall"]),
                        float(gm["f1Score"]),
                        float(gm["loss"]),
                        int(gm["trueNegatives"]),
                        int(gm["falsePositives"]),
                        int(gm["falseNegatives"]),
                        int(gm["truePositives"]),
                        float(res_json["durationSeconds"]),
                        json.dumps(res_json.get("modelWeights", {})),
                        completed_at,
                        round_id,
                    ),
                )

                hosp_by_code = {h["hospitalCode"]: h for h in participating}
                for hd in res_json.get("hospitalDetails", []):
                    code = hd["hospitalCode"]
                    h_obj = hosp_by_code.get(code, {})
                    conn.execute(
                        """INSERT INTO round_participations (
                            round_id, round_number, hospital_id, hospital_code, hospital_name,
                            local_samples, local_accuracy, local_precision, local_recall,
                            local_f1, local_loss, participated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            round_id,
                            next_round,
                            int(h_obj.get("id", 0)),
                            code,
                            h_obj.get("hospitalName", code),
                            int(hd["localSamples"]),
                            float(hd["localAccuracy"]),
                            float(hd["localPrecision"]),
                            float(hd["localRecall"]),
                            float(hd["localF1"]),
                            float(hd["localLoss"]),
                            completed_at,
                        ),
                    )
                conn.commit()
                saved_round = conn.execute("SELECT * FROM training_rounds WHERE id = ?", (round_id,)).fetchone()
                self._send_json(200, _row_to_round_dict(saved_round, conn))
                return

            if path == "/api/prediction":
                features = {
                    "Pregnancies": float(body.get("pregnancies", 0)),
                    "Glucose": float(body.get("glucose", 0)),
                    "BloodPressure": float(body.get("bloodPressure", 0)),
                    "SkinThickness": float(body.get("skinThickness", 0)),
                    "Insulin": float(body.get("insulin", 0)),
                    "BMI": float(body.get("bmi", 0)),
                    "DiabetesPedigreeFunction": float(body.get("diabetesPedigreeFunction", 0)),
                    "Age": float(body.get("age", 21)),
                }
                if features["Age"] <= 0 or features["Glucose"] < 0 or features["BMI"] < 0:
                    self._send_error_json(400, "Invalid patient feature values.")
                    return

                proc = subprocess.run(
                    [
                        sys.executable,
                        str(FL_ENGINE_DIR / "predict.py"),
                        "--features-json",
                        json.dumps(features),
                    ],
                    cwd=str(BASE_DIR),
                    capture_output=True,
                    text=True,
                )
                lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                res_json = json.loads(lines[-1]) if lines else {"status": "ERROR", "error": proc.stderr}
                if proc.returncode != 0 or res_json.get("status") == "ERROR":
                    self._send_error_json(409, res_json.get("error", "Prediction failed"))
                    return

                now = datetime.now(timezone.utc).isoformat()
                patient_id = str(body.get("patientIdentifier", "PT-ANON")).strip() or "PT-ANON"
                cur = conn.cursor()
                cur.execute(
                    """INSERT INTO prediction_records (
                        patient_identifier, pregnancies, glucose, blood_pressure,
                        skin_thickness, insulin, bmi, diabetes_pedigree_function, age,
                        predicted_outcome, prediction_label, probability, risk_level,
                        model_round_number, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        patient_id,
                        features["Pregnancies"],
                        features["Glucose"],
                        features["BloodPressure"],
                        features["SkinThickness"],
                        features["Insulin"],
                        features["BMI"],
                        features["DiabetesPedigreeFunction"],
                        features["Age"],
                        int(res_json["prediction"]),
                        res_json["predictionLabel"],
                        float(res_json["probability"]),
                        res_json["riskLevel"],
                        int(res_json.get("modelRoundNumber", 1)),
                        now,
                    ),
                )
                conn.commit()
                res_json["recordId"] = cur.lastrowid
                res_json["patientIdentifier"] = patient_id
                res_json["timestamp"] = now
                self._send_json(200, res_json)
                return

            self._send_error_json(404, f"Unknown POST endpoint: {path}")
        finally:
            conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud-Based FL Healthcare Backend Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--reset-db", action="store_true")
    args = parser.parse_args()

    init_database(reset=args.reset_db)
    server = ThreadingHTTPServer((args.host, args.port), BackendRequestHandler)
    print(f"[BACKEND] Server listening on http://localhost:{args.port}", flush=True)

    def handle_sig(signum: int, frame: Any) -> None:
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)
    server.serve_forever()


if __name__ == "__main__":
    main()
