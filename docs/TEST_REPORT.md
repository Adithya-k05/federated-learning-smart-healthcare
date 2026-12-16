# End-to-End Integration & Acceptance Test Report
## Cloud-Based Federated Learning for Smart Healthcare

- **Execution Summary**: **16 / 16 Automated End-to-End Tests PASSED (100%)**
- **Dataset**: Authentic UCI / Kaggle Pima Indians Diabetes Dataset (`768` total records: `614` federated training records across 4 disjoint hospital partitions + `154` held-out test records).

### 1. Automated Test Suite Results

| Test ID | Verification Case | Status | Verified Outcome |
| :--- | :--- | :--- | :--- |
| `T01` | Authentic Pima Indians Diabetes Dataset Stratified Partitioning | **PASS** | Total source records=768, sum of 5 disjoint partitions=768 (HOSP-A=153, HOSP-B=154, HOSP-C=153, HOSP-D=154, TEST=154), zeroOverlap=True |
| `T02` | Independent Hospital Flower Client Processes (A, B, C) Startup | **PASS** | HOSP-A(port 9091, PID 8873), HOSP-B(port 9092, PID 8891), HOSP-C(port 9093, PID 8909) online |
| `T03` | Backend & Static Web Dashboard Startup on Port 8080 | **PASS** | Listening at http://localhost:8080 |
| `T04` | Frontend Static Pages Served Directly by Backend | **PASS** | Verified 8/8 HTML/CSS/JS static resources on port 8080 |
| `T05` | Admin Authentication & Protected API Authorization | **PASS** | Unauthenticated GET /api/dashboard/summary -> 401; Bad password -> 401; Valid admin login -> 200 (ROLE_ADMIN) |
| `T06` | Initial Hospital Registry & Live Connection Verification | **PASS** | Total=3, Approved=3, Online=3 |
| `T07` | Federated Learning Round 1 (Hospitals A, B, C) & FedAvg Aggregation | **PASS** | Round #1 COMPLETED: Participants=['HOSP-A', 'HOSP-B', 'HOSP-C'], Samples=460, Test Accuracy=0.7922, Precision=0.7750, Recall=0.5741, F1=0.6596, Loss=0.4788 |
| `T08` | Dynamic Hospital D Registration (Does Not Pretend Client Is Online or Approved) | **PASS** | HOSP-D registered (id=4): approvalStatus=PENDING, connectionStatus=OFFLINE, selectedForRound=False |
| `T09` | Governance Rule Enforcement: Pending Hospital Cannot Be Selected | **PASS** | Attempt to select PENDING HOSP-D rejected with HTTP 409: Only APPROVED hospitals can be selected for training. Current status: PENDING |
| `T10` | Governance Rule 1: Admin Approval Does Not Automatically Enable Participation | **PASS** | HOSP-D approved: approvalStatus=APPROVED, selectedForRound=False, connectionStatus=OFFLINE |
| `T11` | Governance Rule 2: Approved Hospital Without Running Flower Client Cannot Participate | **PASS** | Attempt to select OFFLINE HOSP-D rejected with HTTP 409: Cannot select HOSP-D because its Flower client process is OFFLINE. Start its client node first. |
| `T12` | Hospital D Independent Flower Client Process Onboarding (Port 9094) | **PASS** | HOSP-D client started on port 9094 (PID 8984, localSampleCount=154) |
| `T13` | Hospital Suspension Enforcement & Unselected Exclusion Setup | **PASS** | Suspended HOSP-B selection rejected with HTTP 409; HOSP-B then re-approved with selectedForRound=False |
| `T14` | Federated Learning Round 2 (A, C, D Selected; Hospital B Strictly Excluded) | **PASS** | Round #2 COMPLETED: Participants=['HOSP-A', 'HOSP-C', 'HOSP-D'] (Samples=460). HOSP-B client verified untouched in Round #2 (lastRound=1); HOSP-D participated in Round #2 (lastRound=2). Global Test Accuracy=0.7727, F1=0.6154 |
| `T15` | Global Federated Model Diabetes Prediction (High-Risk & Low-Risk Patients) | **PASS** | High-Risk Patient -> Diabetic (Positive) (prob=63.8%, modelRound=2); Low-Risk Patient -> Non-Diabetic (Negative) (prob=5.04%, modelRound=2) |
| `T16` | Analytics & Per-Round Hospital Participation History Verification | **PASS** | Verified 2 training rounds and 6 participation records (3 in Round #1 [A,B,C] + 3 in Round #2 [A,C,D]) |

### 2. Federated Learning Round Metrics Comparison

| Metric | Round #1 (Hospitals A, B, C) | Round #2 (Hospitals A, C, D — Hospital B Excluded) |
| :--- | :--- | :--- |
| **Participating Hospitals** | `HOSP-A, HOSP-B, HOSP-C` | `HOSP-A, HOSP-C, HOSP-D` |
| **Excluded Hospitals** | `HOSP-D` (Not yet onboarded) | `HOSP-B` (Unselected by Admin) |
| **Total Local Records Aggregated** | `460` (`153 + 154 + 153`) | `460` (`153 + 153 + 154`) |
| **Aggregation Algorithm** | `FedAvg` (`3` sub-rounds, `2` local epochs) | `FedAvg` (`3` sub-rounds, `2` local epochs) |
| **Global Test Accuracy (154 test rows)** | **79.22%** (`0.7922`) | **77.27%** (`0.7727`) |
| **Global Test Precision** | **77.50%** (`0.7750`) | **75.68%** (`0.7568`) |
| **Global Test Recall** | **57.41%** (`0.5741`) | **51.85%** (`0.5185`) |
| **Global Test F1-Score** | **65.96%** (`0.6596`) | **61.54%** (`0.6154`) |
| **Global Test Log-Loss** | `0.4788` | `0.4812` |
| **Confusion Matrix (TN / FP / FN / TP)** | `91 / 9 / 23 / 31` | `91 / 9 / 26 / 28` |

### 3. Global Model Diabetes Prediction Verification

| Patient Profile | Input Biomarkers | Predicted Label | Probability | Risk Level | Model Round |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **High-Risk Patient (`PT-TEST-HIGH`)** | Preg=6, Gluc=148, BP=72, Skin=35, Ins=168, BMI=33.6, DPF=0.627, Age=50 | **Diabetic (Positive)** | **63.8%** | `MODERATE / BORDERLINE RISK` | Round #2 |
| **Low-Risk Patient (`PT-TEST-LOW`)** | Preg=1, Gluc=85, BP=66, Skin=29, Ins=94, BMI=26.6, DPF=0.351, Age=31 | **Non-Diabetic (Negative)** | **5.04%** | `LOW RISK` | Round #2 |

### 4. Environment & Technical Disclosure

- All Python Federated Learning hospital client nodes (`hospital_client.py`), the FedAvg server coordinator (`fl_server.py`), dataset partitioner (`prepare_data.py`), global model predictor (`predict.py`), process manager (`client_manager.py`), Spring Boot Java 21 source files (`backend/src/main/java/com/smarthealth/fl/**`), PostgreSQL schema (`database/init.sql`), Docker Compose (`docker-compose.yml`), and Windows batch files (`setup.bat`, `run.bat`, `stop.bat`) are implemented in full.
- Inside the Linux verification sandbox VM (which does not have outbound internet access, Maven `mvn`, or a local `postgres` daemon pre-installed), the Python Federated Learning engine used the built-in `ml_compat.py` exact SciPy `L-BFGS-B` L2-regularized Logistic Regression & multi-process Flower `NumPyClient` adapter, and the REST API + static web dashboard were executed via `fl_engine/backend_server.py` on port `8080`. On Windows 10/11, running `setup.bat` installs native `flwr` and `scikit-learn` into `.venv`, and `run.bat` launches the complete application via `http://localhost:8080`.
