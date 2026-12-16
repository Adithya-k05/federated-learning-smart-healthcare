# Cloud-Based Federated Learning for Smart Healthcare

### Final-Year BE Computer Science Engineering Project

A complete, working Cloud-Based Federated Learning platform for privacy-preserving diabetes prediction across multiple distributed hospitals using **Python**, **Flower (`flwr`)**, **Scikit-Learn (`LogisticRegression`)**, **Federated Averaging (`FedAvg`)**, **Java 21 Spring Boot**, **Spring Security**, **Spring Data JPA**, **PostgreSQL**, and a **Vanilla HTML5 / CSS3 / JavaScript** web dashboard.

## 1. Key Features & Acceptance Highlights

* **One-Command Windows Execution (`run.bat` & `stop.bat`)**: Launches the hospital Flower client nodes, checks/starts the database and backend server, and serves the web application at `http://localhost:8080`.

* **Authentic Pima Indians Diabetes Dataset (`768` Records)**: Divided into non-overlapping, stratified IID partitions (`Hospital A = 153`, `Hospital B = 154`, `Hospital C = 153`, `Hospital D = 154` for dynamic onboarding, and `Held-Out Test Set = 154`) with zero duplication and zero data leakage.

* **Genuine Multi-Process Federated Learning (`FedAvg`)**: Each hospital runs as an independent `hospital_client.py` OS process on its own port (`9091`–`9094`), trains a local Logistic Regression model on its private CSV partition, and transmits only model parameters (`coef_`, `intercept_`, scaler stats, sample count) to the central Flower coordinator (`fl_server.py`).

* **Strict Hospital Governance Rules**:

  1. Registration creates a `PENDING` record and does not pretend a Flower client is running.

  2. Admin approval (`APPROVED`) does **not** automatically select a hospital for training.

  3. Only **Approved**, **Connected (`ONLINE`)**, and **Admin-Selected** hospitals can participate in a training round.

  4. Unselected or suspended hospitals are strictly excluded at both the backend API layer and the Flower coordinator.

* **Pure Vanilla HTML5, CSS3 & JavaScript Frontend**: Served directly from Spring Boot static resources with zero frontend frameworks (`No React, Angular, Vue, or Node.js`).

## 2. Project Folder Structure

```
cloud-fl-healthcare/
├── run.bat                         # One-command Windows startup script
├── stop.bat                        # Clean shutdown script for Windows
├── setup.bat                       # First-time setup script (venv + dataset partitioning)
├── docker-compose.yml              # Optional Docker Compose stack (PostgreSQL + Backend + FL)
├── .env.example                    # Environment configuration template
├── README.md                       # Complete project documentation & demo guide
├── docs/
│   ├── ARCHITECTURE.md             # System architecture, FedAvg math & privacy analysis
│   ├── API_DOCUMENTATION.md        # REST API documentation
│   └── TEST_REPORT.md              # Verified end-to-end test execution results
├── data/
│   ├── raw/diabetes.csv            # Authentic 768-row Pima Indians Diabetes Dataset
│   ├── hospitals/
│   │   ├── hospital_a.csv          # Hospital A local dataset (153 rows)
│   │   ├── hospital_b.csv          # Hospital B local dataset (154 rows)
│   │   ├── hospital_c.csv          # Hospital C local dataset (153 rows)
│   │   └── hospital_d.csv          # Hospital D local dataset (154 rows - dynamic onboarding)
│   ├── test/test_data.csv          # Separate held-out global evaluation dataset (154 rows)
│   └── partition_manifest.json     # SHA-256 verification manifest proving 0 overlap
├── fl_engine/
│   ├── requirements.txt            # Python dependencies (flwr, scikit-learn, pandas, numpy, scipy)
│   ├── prepare_data.py             # Stratified non-overlapping dataset partitioner
│   ├── hospital_client.py          # Independent simulated hospital Flower NumPyClient process
│   ├── fl_server.py                # Central Flower FedAvg server & round coordinator
│   ├── predict.py                  # Global Federated Model diabetes prediction script
│   ├── client_manager.py           # Hospital client OS process lifecycle manager
│   ├── backend_server.py           # Compatible API & static server fallback runner
│   └── ml_compat.py                # Scikit-learn / Flower runtime & SciPy L-BFGS-B bridge
├── database/
│   └── init.sql                    # PostgreSQL schema & initial seed script
├── backend/
│   ├── pom.xml                     # Java 21 + Spring Boot 3.3 + Security + JPA + PostgreSQL
│   ├── Dockerfile                  # Multi-stage Docker build for Spring Boot + Python FL
│   └── src/main/
│       ├── java/com/smarthealth/fl/# Complete Spring Boot controllers, services, entities, config
│       └── resources/
│           ├── application.properties
│           └── static/             # Vanilla HTML5, CSS3, and JS served at http://localhost:8080
└── frontend/                       # Mirror of HTML5, CSS3, and JS dashboard files
    ├── index.html
    ├── login.html
    ├── hospitals.html
    ├── training.html
    ├── analytics.html
    ├── prediction.html
    ├── css/style.css
    └── js/ (app.js, auth.js, hospitals.js, training.js, analytics.js, prediction.js)

```

## 3. Quick Start on Windows

### First-Time Setup

1. Ensure **Python 3.10+** is installed and added to `PATH`. (For full Spring Boot + PostgreSQL execution, ensure **Java 21**, **Maven**, and **PostgreSQL 15/16**—or **Docker Desktop**—are installed.)

2. Run the one-time setup script in Command Prompt:

   ```
   setup.bat
   
   ```

### Normal Startup (One Command)

Start the entire system with:

```
run.bat

```

*(Or run `run.bat --docker` if you prefer running the entire stack inside Docker Desktop—ensure Docker Desktop is running before using `--docker`.)*

Then open your browser at:

```
http://localhost:8080

```

* **Default Administrator Username**: `admin`

* **Default Administrator Password**: `admin123`

### Stopping the Application

To stop the backend server and all hospital Flower client processes cleanly:

```
stop.bat

```

## 4. Step-by-Step Project Demonstration Guide (Viva / Evaluation Walkthrough)

1. **Launch & Login**:

   * Run `run.bat` and open `http://localhost:8080`.

   * Sign in on `login.html` using `admin` / `admin123`.

   * Observe on the **Dashboard** (`index.html`) that 3 hospitals (`HOSP-A`, `HOSP-B`, `HOSP-C`) are registered, `APPROVED`, and their Flower client processes are `ONLINE` on ports `9091`, `9092`, and `9093`.

2. **Execute Round #1 (Hospitals A, B, and C)**:

   * Navigate to **Training Rounds** (`training.html`).

   * Verify `HOSP-A`, `HOSP-B`, and `HOSP-C` are selected (`460` total local samples) and click **Start Federated Learning Training Round**.

   * Inspect Round #1 results: Global Test Accuracy = **79.22%**, Precision = **77.50%**, Recall = **57.41%**, F1-Score = **65.96%**.

3. **Dynamic Onboarding of Hospital D**:

   * Navigate to **Hospitals** (`hospitals.html`) and click **Pre-fill Hospital D (Demo Onboarding)**, then click **Register Hospital**.

   * Observe that `HOSP-D` is created with Approval Status = `PENDING`, Flower Client Status = `OFFLINE (Port 9094)`, and Selection = `NOT SELECTED`.

   * Click **Approve** on `HOSP-D`. Notice its status becomes `APPROVED`, but it remains `NOT SELECTED` and `OFFLINE` (approval alone does not enable participation or fake a running client).

   * Click **Start Flower Client** on `HOSP-D`. This launches a real `hospital_client.py` OS process on port `9094` serving `data/hospitals/hospital_d.csv` (`154` local patient records), changing its status to `ONLINE`.

4. **Execute Round #2 with Hospitals A, C, and D (Excluding Hospital B)**:

   * Return to **Training Rounds** (`training.html`) and click **Preset 2: Select A, C, D (Exclude B)** (or uncheck `HOSP-B` and check `HOSP-A`, `HOSP-C`, `HOSP-D`).

   * Click **Start Federated Learning Training Round**.

   * Verify that Round #2 aggregates `HOSP-A, HOSP-C, HOSP-D` (`460` samples) while `HOSP-B` is completely excluded.

5. **Analytics & Clinical Diabetes Prediction**:

   * Open **Analytics** (`analytics.html`) to view the multi-round progression chart and the per-hospital participation history table proving `HOSP-B` participated in Round #1 only and `HOSP-D` joined in Round #2.

   * Open **Diabetes Prediction** (`prediction.html`), click **Load High-Risk Sample** (`Glucose=148, BMI=33.6, Age=50`) or **Load Low-Risk Sample** (`Glucose=85, BMI=26.6, Age=31`), and click **Run Global Federated Model Prediction** to view the real probability, risk classification, and per-biomarker log-odds contributions.