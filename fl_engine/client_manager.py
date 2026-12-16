"""
client_manager.py — Simulated Hospital Client Process Manager
=============================================================
Manages the lifecycle of independent simulated hospital Flower client OS processes
(Hospital A, Hospital B, Hospital C, and dynamically onboarded hospitals such as Hospital D).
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
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
import urllib.request
def verify_hospital_client_online(host: str, port: int):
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
PIDS_FILE = FL_ENGINE_DIR / "models" / "hospital_pids.json"
LOGS_DIR = BASE_DIR / "logs"

DEFAULT_HOSPITALS = {
    "HOSP-A": {
        "hospitalCode": "HOSP-A",
        "hospitalName": "Hospital A (Apollo Metro General)",
        "port": 9091,
        "dataPath": str(BASE_DIR / "data" / "hospitals" / "hospital_a.csv"),
    },
    "HOSP-B": {
        "hospitalCode": "HOSP-B",
        "hospitalName": "Hospital B (Fortis Regional Care)",
        "port": 9092,
        "dataPath": str(BASE_DIR / "data" / "hospitals" / "hospital_b.csv"),
    },
    "HOSP-C": {
        "hospitalCode": "HOSP-C",
        "hospitalName": "Hospital C (AIIMS Community Health)",
        "port": 9093,
        "dataPath": str(BASE_DIR / "data" / "hospitals" / "hospital_c.csv"),
    },
    "HOSP-D": {
        "hospitalCode": "HOSP-D",
        "hospitalName": "Hospital D (Narayana Smart Clinic)",
        "port": 9094,
        "dataPath": str(BASE_DIR / "data" / "hospitals" / "hospital_d.csv"),
    },
}


def _load_pids() -> Dict[str, Any]:
    if PIDS_FILE.exists():
        try:
            return json.loads(PIDS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_pids(pids: Dict[str, Any]) -> None:
    PIDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PIDS_FILE.write_text(json.dumps(pids, indent=2), encoding="utf-8")


def start_hospital_process(
    hospital_code: str,
    hospital_name: str,
    port: int,
    data_path: str,
    host: str = "127.0.0.1",
) -> Dict[str, Any]:
    is_online, info = verify_hospital_client_online(host, port)
    if is_online:
        pids = _load_pids()
        if info.get("pid"):
            pids[hospital_code] = {
                "pid": int(info["pid"]),
                "port": port,
                "host": host,
                "dataPath": str(data_path),
            }
            _save_pids(pids)
        return {
            "status": "ALREADY_ONLINE",
            "hospitalCode": hospital_code,
            "port": port,
            "pid": info.get("pid"),
            "health": info,
        }

    resolved_data = Path(data_path)
    if not resolved_data.is_absolute():
        resolved_data = (BASE_DIR / resolved_data).resolve()
    if not resolved_data.exists():
        raise FileNotFoundError(
            f"Cannot start Flower client for {hospital_code}: local dataset missing at {resolved_data}"
        )

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / f"client_{hospital_code.lower()}.log"
    out_handle = open(log_file, "a", encoding="utf-8")

    cmd = [
        sys.executable,
        str(FL_ENGINE_DIR / "hospital_client.py"),
        "--hospital-code",
        hospital_code,
        "--hospital-name",
        hospital_name,
        "--data-path",
        str(resolved_data),
        "--host",
        host,
        "--port",
        str(port),
    ]

    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=out_handle,
        stderr=subprocess.STDOUT,
        cwd=str(BASE_DIR),
        close_fds=True,
        start_new_session=(os.name != "nt"),
        creationflags=creationflags,
    )
    out_handle.close()

    for _ in range(100):
        time.sleep(0.2)
        online, health = verify_hospital_client_online(host, port)
        if online:
            pids = _load_pids()
            pids[hospital_code] = {
                "pid": proc.pid,
                "port": port,
                "host": host,
                "dataPath": str(resolved_data),
            }
            _save_pids(pids)
            return {
                "status": "STARTED",
                "hospitalCode": hospital_code,
                "port": port,
                "pid": proc.pid,
                "health": health,
            }

    raise RuntimeError(
        f"Hospital client process {hospital_code} failed to start on port {port}. Check {log_file}."
    )


def stop_hospital_process(hospital_code: str) -> Dict[str, Any]:
    pids = _load_pids()
    entry = pids.get(hospital_code)
    stopped = False
    if entry and "pid" in entry:
        pid = int(entry["pid"])
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                os.kill(pid, signal.SIGTERM)
            stopped = True
        except Exception:
            pass
        pids.pop(hospital_code, None)
        _save_pids(pids)
    return {"status": "STOPPED" if stopped else "NOT_RUNNING", "hospitalCode": hospital_code}


def stop_all_hospitals() -> Dict[str, Any]:
    pids = _load_pids()
    results = {}
    for code in list(pids.keys()):
        results[code] = stop_hospital_process(code)
    return {"status": "ALL_STOPPED", "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage Hospital Flower Client Processes")
    parser.add_argument(
        "action",
        choices=["start-initial", "start", "stop", "stop-all", "status"],
        help="Lifecycle action",
    )
    parser.add_argument("--hospital-code", default="", help="Hospital code (e.g. HOSP-D)")
    parser.add_argument("--hospital-name", default="", help="Hospital name")
    parser.add_argument("--port", type=int, default=0, help="Client port")
    parser.add_argument("--data-path", default="", help="Dataset path")
    args = parser.parse_args()

    if args.action == "start-initial":
        out = {}
        for code in ["HOSP-A", "HOSP-B", "HOSP-C"]:
            spec = DEFAULT_HOSPITALS[code]
            out[code] = start_hospital_process(
                hospital_code=spec["hospitalCode"],
                hospital_name=spec["hospitalName"],
                port=int(spec["port"]),
                data_path=spec["dataPath"],
            )
        print(json.dumps({"status": "INITIAL_HOSPITALS_ONLINE", "hospitals": out}))
    elif args.action == "start":
        code = args.hospital_code.upper()
        spec = DEFAULT_HOSPITALS.get(code, {})
        name = args.hospital_name or spec.get("hospitalName", f"Hospital {code}")
        port = args.port or int(spec.get("port", 9094))
        dpath = args.data_path or spec.get(
            "dataPath", str(BASE_DIR / "data" / "hospitals" / "hospital_d.csv")
        )
        res = start_hospital_process(code, name, port, dpath)
        print(json.dumps(res))
    elif args.action == "stop":
        print(json.dumps(stop_hospital_process(args.hospital_code.upper())))
    elif args.action == "stop-all":
        print(json.dumps(stop_all_hospitals()))
    elif args.action == "status":
        status_map = {}
        for code, spec in DEFAULT_HOSPITALS.items():
            online, info = verify_hospital_client_online("127.0.0.1", int(spec["port"]))
            status_map[code] = {"online": online, "port": spec["port"], "details": info}
        print(json.dumps(status_map))


if __name__ == "__main__":
    main()
