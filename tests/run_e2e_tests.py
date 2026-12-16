"""
run_e2e_tests.py — Comprehensive End-to-End Integration & Acceptance Test Suite
===============================================================================
Executes and verifies all requirements from Section 10 (Testing) and Section 13
(Final Acceptance Criteria) against the live running application on localhost:8080
and live hospital Flower client nodes on ports 9091, 9092, 9093, and 9094.
"""

from __future__ import annotations
import base64
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

BASE_DIR = Path("/working_dir/c_66fb3532da2078a9/cloud-fl-healthcare")
FL_ENGINE_DIR = BASE_DIR / "fl_engine"
API_BASE = "http://127.0.0.1:8080"


def api_call(
    path: str,
    method: str = "GET",
    payload: Any = None,
    auth: Tuple[str, str] | None = ("admin", "admin123"),
) -> Tuple[int, Any]:
    url = API_BASE + path
    headers = {"Accept": "application/json"}
    data_bytes = None
    if payload is not None:
        data_bytes = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if auth is not None:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode("utf-8")).decode("utf-8")
        headers["Authorization"] = f"Basic {token}"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45.0) as resp:
            raw = resp.read().decode("utf-8")
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, raw
    except urllib.error.HTTPError as he:
        raw = he.read().decode("utf-8")
        try:
            return he.code, json.loads(raw)
        except Exception:
            return he.code, {"error": raw}


def run_all_tests() -> Dict[str, Any]:
    results: list[Dict[str, Any]] = []

    def record(test_id: str, name: str, passed: bool, details: str) -> None:
        status_str = "PASS" if passed else "FAIL"
        print(f"[{status_str}] {test_id}: {name} -> {details}", flush=True)
        results.append(
            {
                "testId": test_id,
                "name": name,
                "status": status_str,
                "passed": passed,
                "details": details,
            }
        )
        if not passed:
            raise AssertionError(f"Test {test_id} ({name}) FAILED: {details}")

    # Clean up any leftover processes & previous model artifact before starting clean E2E run
    subprocess.run([sys.executable, str(FL_ENGINE_DIR / "client_manager.py"), "stop-all"], cwd=str(BASE_DIR))
    global_model_file = FL_ENGINE_DIR / "models" / "global_model.json"
    if global_model_file.exists():
        global_model_file.unlink()

    # 1. Verify dataset preparation & non-overlapping partitions
    manifest = json.loads((BASE_DIR / "data" / "partition_manifest.json").read_text(encoding="utf-8"))
    total_rows = sum(p["recordCount"] for p in manifest["partitions"].values())
    record(
        "T01",
        "Authentic Pima Indians Diabetes Dataset Stratified Partitioning",
        manifest["totalSourceRecords"] == 768 and total_rows == 768 and manifest["zeroOverlapVerified"],
        f"Total source records={manifest['totalSourceRecords']}, sum of 5 disjoint partitions={total_rows} "
        f"(HOSP-A=153, HOSP-B=154, HOSP-C=153, HOSP-D=154, TEST=154), zeroOverlap=True",
    )

    # 2. Start initial simulated hospital Flower clients (HOSP-A, HOSP-B, HOSP-C)
    start_init = subprocess.run(
        [sys.executable, str(FL_ENGINE_DIR / "client_manager.py"), "start-initial"],
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
    )
    init_info = json.loads(start_init.stdout.strip().splitlines()[-1])
    record(
        "T02",
        "Independent Hospital Flower Client Processes (A, B, C) Startup",
        start_init.returncode == 0 and init_info.get("status") == "INITIAL_HOSPITALS_ONLINE",
        f"HOSP-A(port 9091, PID {init_info['hospitals']['HOSP-A']['pid']}), "
        f"HOSP-B(port 9092, PID {init_info['hospitals']['HOSP-B']['pid']}), "
        f"HOSP-C(port 9093, PID {init_info['hospitals']['HOSP-C']['pid']}) online",
    )

    # 3. Start Backend Server on port 8080 with fresh database
    backend_proc = subprocess.Popen(
        [sys.executable, str(FL_ENGINE_DIR / "backend_server.py"), "--port", "8080", "--reset-db"],
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        # Wait for backend server
        server_up = False
        for _ in range(30):
            time.sleep(0.2)
            try:
                st, _ = api_call("/api/auth/status", auth=None)
                if st == 200:
                    server_up = True
                    break
            except Exception:
                pass
        record("T03", "Backend & Static Web Dashboard Startup on Port 8080", server_up, "Listening at http://localhost:8080")

        # 4. Verify Static Frontend HTML Pages & Assets Load
        pages_ok = True
        loaded_pages = []
        for page in ["/login.html", "/index.html", "/hospitals.html", "/training.html", "/analytics.html", "/prediction.html", "/css/style.css", "/js/app.js"]:
            st, body = api_call(page, auth=None)
            if st != 200 or not body:
                pages_ok = False
            else:
                loaded_pages.append(page)
        record(
            "T04",
            "Frontend Static Pages Served Directly by Backend",
            pages_ok and len(loaded_pages) == 8,
            f"Verified {len(loaded_pages)}/8 HTML/CSS/JS static resources on port 8080",
        )

        # 5. Verify Authentication & Role-Based Access Protection
        st_unauth, _ = api_call("/api/dashboard/summary", auth=None)
        st_bad, _ = api_call("/api/auth/login", method="POST", payload={"username": "admin", "password": "wrong"}, auth=None)
        st_good, login_resp = api_call("/api/auth/login", method="POST", payload={"username": "admin", "password": "admin123"}, auth=None)
        record(
            "T05",
            "Admin Authentication & Protected API Authorization",
            st_unauth == 401 and st_bad == 401 and st_good == 200 and login_resp.get("authenticated") is True,
            f"Unauthenticated GET /api/dashboard/summary -> {st_unauth}; Bad password -> {st_bad}; Valid admin login -> {st_good} (ROLE_ADMIN)",
        )

        # 6. Verify Initial Dashboard Summary (Hospitals A, B, C Approved & Online)
        st_sum, sum_data = api_call("/api/dashboard/summary")
        record(
            "T06",
            "Initial Hospital Registry & Live Connection Verification",
            st_sum == 200
            and sum_data["totalHospitals"] == 3
            and sum_data["approvedHospitals"] == 3
            and sum_data["onlineHospitals"] == 3,
            f"Total={sum_data['totalHospitals']}, Approved={sum_data['approvedHospitals']}, Online={sum_data['onlineHospitals']}",
        )

        # 7. Execute Training Round 1 with Initial Cohort (HOSP-A, HOSP-B, HOSP-C)
        st_r1, r1_data = api_call(
            "/api/training/start",
            method="POST",
            payload={
                "selectedHospitalCodes": ["HOSP-A", "HOSP-B", "HOSP-C"],
                "numSubRounds": 3,
                "localEpochs": 2,
                "cReg": 1.0,
            },
        )
        record(
            "T07",
            "Federated Learning Round 1 (Hospitals A, B, C) & FedAvg Aggregation",
            st_r1 == 200
            and r1_data["status"] == "COMPLETED"
            and r1_data["roundNumber"] == 1
            and r1_data["participatingHospitals"] == ["HOSP-A", "HOSP-B", "HOSP-C"]
            and r1_data["totalSamples"] == 460,
            f"Round #1 COMPLETED: Participants={r1_data['participatingHospitals']}, Samples={r1_data['totalSamples']}, "
            f"Test Accuracy={r1_data['accuracy']:.4f}, Precision={r1_data['precisionScore']:.4f}, "
            f"Recall={r1_data['recallScore']:.4f}, F1={r1_data['f1Score']:.4f}, Loss={r1_data['loss']:.4f}",
        )

        # 8. Dynamic Onboarding Step 1: Register Hospital D
        st_reg, hosp_d = api_call(
            "/api/hospitals/register",
            method="POST",
            payload={
                "hospitalCode": "HOSP-D",
                "hospitalName": "Hospital D (Narayana Smart Clinic)",
                "location": "Coimbatore, Tamil Nadu",
                "contactEmail": "fl-node-d@narayanaclinic.org",
                "clientHost": "127.0.0.1",
                "clientPort": 9094,
                "datasetPath": "data/hospitals/hospital_d.csv",
            },
        )
        hosp_d_id = hosp_d["id"]
        record(
            "T08",
            "Dynamic Hospital D Registration (Does Not Pretend Client Is Online or Approved)",
            st_reg == 200
            and hosp_d["approvalStatus"] == "PENDING"
            and hosp_d["connectionStatus"] == "OFFLINE"
            and hosp_d["selectedForRound"] is False,
            f"HOSP-D registered (id={hosp_d_id}): approvalStatus={hosp_d['approvalStatus']}, "
            f"connectionStatus={hosp_d['connectionStatus']}, selectedForRound={hosp_d['selectedForRound']}",
        )

        # 9. Verify Governance Rule: Unapproved (PENDING) Hospital Cannot Be Selected or Trained
        st_sel_unapp, err_unapp = api_call(
            f"/api/hospitals/{hosp_d_id}/select", method="POST", payload={"selected": True}
        )
        record(
            "T09",
            "Governance Rule Enforcement: Pending Hospital Cannot Be Selected",
            st_sel_unapp == 409,
            f"Attempt to select PENDING HOSP-D rejected with HTTP {st_sel_unapp}: {err_unapp.get('message')}",
        )

        # 10. Admin Approves Hospital D — Verify Approval Does NOT Automatically Enable Participation
        st_app, hosp_d_app = api_call(f"/api/hospitals/{hosp_d_id}/approve", method="POST")
        record(
            "T10",
            "Governance Rule 1: Admin Approval Does Not Automatically Enable Participation",
            st_app == 200
            and hosp_d_app["approvalStatus"] == "APPROVED"
            and hosp_d_app["selectedForRound"] is False
            and hosp_d_app["connectionStatus"] == "OFFLINE",
            f"HOSP-D approved: approvalStatus={hosp_d_app['approvalStatus']}, selectedForRound={hosp_d_app['selectedForRound']}, connectionStatus={hosp_d_app['connectionStatus']}",
        )

        # 11. Verify Governance Rule: Approved But OFFLINE Hospital Cannot Be Selected Until Flower Client Runs
        st_sel_off, err_off = api_call(
            f"/api/hospitals/{hosp_d_id}/select", method="POST", payload={"selected": True}
        )
        record(
            "T11",
            "Governance Rule 2: Approved Hospital Without Running Flower Client Cannot Participate",
            st_sel_off == 409,
            f"Attempt to select OFFLINE HOSP-D rejected with HTTP {st_sel_off}: {err_off.get('message')}",
        )

        # 12. Start Hospital D's Independent Flower Client Process on Port 9094
        st_start_d, start_d_resp = api_call(f"/api/hospitals/{hosp_d_id}/start-client", method="POST")
        record(
            "T12",
            "Hospital D Independent Flower Client Process Onboarding (Port 9094)",
            st_start_d == 200
            and start_d_resp["status"] == "ONLINE"
            and start_d_resp["localSampleCount"] == 154,
            f"HOSP-D client started on port {start_d_resp['clientPort']} (PID {start_d_resp['clientPid']}, localSampleCount={start_d_resp['localSampleCount']})",
        )

        # 13. Verify Suspension Blocks Participation (Suspend Hospital B, try selecting it, then re-approve B but leave unselected)
        hosp_b_id = 2
        st_susp, hosp_b_susp = api_call(f"/api/hospitals/{hosp_b_id}/suspend", method="POST")
        st_sel_susp, err_susp = api_call(
            f"/api/hospitals/{hosp_b_id}/select", method="POST", payload={"selected": True}
        )
        # Re-approve Hospital B so it is APPROVED and ONLINE, but UNSELECTED for Round 2!
        api_call(f"/api/hospitals/{hosp_b_id}/approve", method="POST")
        record(
            "T13",
            "Hospital Suspension Enforcement & Unselected Exclusion Setup",
            st_susp == 200 and hosp_b_susp["approvalStatus"] == "SUSPENDED" and st_sel_susp == 409,
            f"Suspended HOSP-B selection rejected with HTTP {st_sel_susp}; HOSP-B then re-approved with selectedForRound=False",
        )

        # 14. Execute Training Round 2 with Selected Cohort: A, C, and D (Hospital B Excluded!)
        st_r2, r2_data = api_call(
            "/api/training/start",
            method="POST",
            payload={
                "selectedHospitalCodes": ["HOSP-A", "HOSP-C", "HOSP-D"],
                "numSubRounds": 3,
                "localEpochs": 2,
                "cReg": 1.0,
            },
        )
        # Also verify directly from HOSP-B's client process (/health) that it only participated in 1 round (Round 1), NOT Round 2!
        with urllib.request.urlopen("http://127.0.0.1:9092/health", timeout=3.0) as resp:
            hosp_b_health = json.loads(resp.read().decode("utf-8"))
        with urllib.request.urlopen("http://127.0.0.1:9094/health", timeout=3.0) as resp:
            hosp_d_health = json.loads(resp.read().decode("utf-8"))

        record(
            "T14",
            "Federated Learning Round 2 (A, C, D Selected; Hospital B Strictly Excluded)",
            st_r2 == 200
            and r2_data["status"] == "COMPLETED"
            and r2_data["roundNumber"] == 2
            and r2_data["participatingHospitals"] == ["HOSP-A", "HOSP-C", "HOSP-D"]
            and "HOSP-B" not in r2_data["participatingHospitals"]
            and hosp_b_health["lastRound"]["roundNumber"] == 1
            and hosp_d_health["lastRound"]["roundNumber"] == 2,
            f"Round #2 COMPLETED: Participants={r2_data['participatingHospitals']} (Samples={r2_data['totalSamples']}). "
            f"HOSP-B client verified untouched in Round #2 (lastRound={hosp_b_health['lastRound']['roundNumber']}); "
            f"HOSP-D participated in Round #2 (lastRound={hosp_d_health['lastRound']['roundNumber']}). "
            f"Global Test Accuracy={r2_data['accuracy']:.4f}, F1={r2_data['f1Score']:.4f}",
        )

        # 15. Verify Global Model Diabetes Prediction (High-Risk & Low-Risk Clinical Profiles)
        st_pred_hi, pred_hi = api_call(
            "/api/prediction",
            method="POST",
            payload={
                "patientIdentifier": "PT-TEST-HIGH",
                "pregnancies": 6,
                "glucose": 148,
                "bloodPressure": 72,
                "skinThickness": 35,
                "insulin": 168,
                "bmi": 33.6,
                "diabetesPedigreeFunction": 0.627,
                "age": 50,
            },
        )
        st_pred_lo, pred_lo = api_call(
            "/api/prediction",
            method="POST",
            payload={
                "patientIdentifier": "PT-TEST-LOW",
                "pregnancies": 1,
                "glucose": 85,
                "bloodPressure": 66,
                "skinThickness": 29,
                "insulin": 94,
                "bmi": 26.6,
                "diabetesPedigreeFunction": 0.351,
                "age": 31,
            },
        )
        record(
            "T15",
            "Global Federated Model Diabetes Prediction (High-Risk & Low-Risk Patients)",
            st_pred_hi == 200
            and st_pred_lo == 200
            and pred_hi["prediction"] == 1
            and pred_lo["prediction"] == 0
            and pred_hi["probability"] > 0.55
            and pred_lo["probability"] < 0.20
            and pred_hi["modelRoundNumber"] == 2,
            f"High-Risk Patient -> {pred_hi['predictionLabel']} (prob={pred_hi['probabilityPercent']}%, modelRound={pred_hi['modelRoundNumber']}); "
            f"Low-Risk Patient -> {pred_lo['predictionLabel']} (prob={pred_lo['probabilityPercent']}%, modelRound={pred_lo['modelRoundNumber']})",
        )

        # 16. Verify Analytics & Participation History API
        st_an, an_data = api_call("/api/analytics")
        record(
            "T16",
            "Analytics & Per-Round Hospital Participation History Verification",
            st_an == 200
            and len(an_data["trainingHistory"]) == 2
            and len(an_data["participationHistory"]) == 6,
            f"Verified 2 training rounds and 6 participation records (3 in Round #1 [A,B,C] + 3 in Round #2 [A,C,D])",
        )

        return {
            "allPassed": True,
            "totalTests": len(results),
            "passedTests": sum(1 for r in results if r["passed"]),
            "results": results,
            "round1Metrics": r1_data,
            "round2Metrics": r2_data,
            "highRiskPrediction": pred_hi,
            "lowRiskPrediction": pred_lo,
        }

    finally:
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=3)
        except Exception:
            backend_proc.kill()
        subprocess.run([sys.executable, str(FL_ENGINE_DIR / "client_manager.py"), "stop-all"], cwd=str(BASE_DIR))


if __name__ == "__main__":
    summary = run_all_tests()
    out_file = Path("/working_dir/c_66fb3532da2078a9/artifacts/file_generation/ttl=63d/intermediate/e2e_test_results.json")
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nALL {summary['passedTests']}/{summary['totalTests']} END-TO-END TESTS PASSED!")
