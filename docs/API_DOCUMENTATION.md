# REST API Reference
## Cloud-Based Federated Learning for Smart Healthcare

All administrative endpoints under `/api/**` (except `/api/auth/login`, `/api/auth/status`, and `/api/hospitals/register`) require `ROLE_ADMIN` authentication via HTTP Basic (`Authorization: Basic <base64(username:password)>`) or session cookie.

### 1. Authentication APIs

| Method | Endpoint | Description | Request Body |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Authenticate administrator | `{"username": "admin", "password": "admin123"}` |
| `POST` | `/api/auth/logout` | Invalidate current session | `{}` |
| `GET` | `/api/auth/status` | Check authentication state | — |

### 2. Dashboard Summary API

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/dashboard/summary` | Returns KPI counts (`totalHospitals`, `approvedHospitals`, `pendingHospitals`, `onlineHospitals`, `currentTrainingRound`), latest global model metrics, and live hospital node statuses. |

### 3. Hospital Governance & Client Node APIs

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/hospitals` | List all registered hospitals with live Flower client connection status (`ONLINE` / `OFFLINE`). |
| `POST` | `/api/hospitals/register` | Register a new hospital (initial status `PENDING`, `selectedForRound=false`, does not start a client process). |
| `POST` | `/api/hospitals/{id}/approve` | Approve hospital registration (`APPROVED`). Does **not** auto-select the hospital for training. |
| `POST` | `/api/hospitals/{id}/reject` | Reject hospital registration (`REJECTED`, `selectedForRound=false`). |
| `POST` | `/api/hospitals/{id}/suspend` | Suspend hospital (`SUSPENDED`, `selectedForRound=false`). |
| `POST` | `/api/hospitals/{id}/select` | Select or deselect hospital (`{"selected": true}`). Enforces `APPROVED` + `ONLINE` checks. |
| `POST` | `/api/hospitals/{id}/start-client` | Launch the hospital's independent `hospital_client.py` Flower node process on its assigned port. |
| `POST` | `/api/hospitals/{id}/stop-client` | Stop the hospital's Flower client process and deselect it. |

### 4. Federated Training Round APIs

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/training/rounds` | List all training rounds ordered by `roundNumber` descending. |
| `POST` | `/api/training/start` | Execute a Flower FedAvg training round across selected hospitals (`{"selectedHospitalCodes": ["HOSP-A","HOSP-C","HOSP-D"], "numSubRounds": 3, "localEpochs": 2, "cReg": 1.0}`). |

### 5. Analytics & Diabetes Prediction APIs

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/analytics` | Returns `latestRound`, `trainingHistory`, and per-hospital `participationHistory`. |
| `POST` | `/api/prediction` | Run diabetes prediction on the global FedAvg model (`{"patientIdentifier": "PT-101", "pregnancies": 6, "glucose": 148, "bloodPressure": 72, "skinThickness": 35, "insulin": 168, "bmi": 33.6, "diabetesPedigreeFunction": 0.627, "age": 50}`). |
| `GET` | `/api/prediction/history` | Retrieve recent global model clinical prediction logs. |
