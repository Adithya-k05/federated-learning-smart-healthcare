# System Architecture & Federated Learning Design
## Cloud-Based Federated Learning for Smart Healthcare

### 1. Architectural Overview

```text
+-------------------------------------------------------------------------+
|                   SIMULATED HOSPITAL EDGE NODES                         |
|                                                                         |
|  +-----------------------+  +-----------------------+                   |
|  | Hospital A (Port 9091)|  | Hospital B (Port 9092)|                   |
|  | Local CSV: 153 rows   |  | Local CSV: 154 rows   |                   |
|  | Flower NumPyClient    |  | Flower NumPyClient    |                   |
|  | Logistic Regression   |  | Logistic Regression   |                   |
|  +-----------+-----------+  +-----------+-----------+                   |
|              |                          |                               |
|  +-----------+-----------+  +-----------+-----------+                   |
|  | Hospital C (Port 9093)|  | Hospital D (Port 9094)|                   |
|  | Local CSV: 153 rows   |  | Local CSV: 154 rows   |                   |
|  | Flower NumPyClient    |  | Dynamic Onboarding    |                   |
|  +-----------+-----------+  +-----------+-----------+                   |
+--------------|--------------------------|-------------------------------+
               |  ONLY Model Weights      |  (Raw Patient Records NEVER
               |  (coef, intercept, n_k)  |   Leave Hospital Edge Nodes)
               v                          v
+-------------------------------------------------------------------------+
|             CENTRAL FLOWER FEDAVG COORDINATOR (fl_server.py)            |
|  1. Enforces Governance: Approved + Connected (ONLINE) + Selected       |
|  2. Aggregates local parameters via sample-weighted FedAvg              |
|  3. Redistributes global model back to participating hospitals          |
|  4. Evaluates global model on separate held-out Test Set (154 rows)     |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|               SPRING BOOT BACKEND (Java 21, Port 8080)                  |
|  - Spring Security (Admin Authentication & ROLE_ADMIN Authorization)    |
|  - Hospital Governance Service (Register, Approve, Reject, Suspend)     |
|  - Training Round Coordinator & Participation Audit Service             |
|  - Global Model Diabetes Prediction Service                             |
|  - Serves Vanilla HTML5 / CSS3 / JS Frontend Static Resources           |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                   POSTGRESQL RELATIONAL DATABASE                        |
|  Tables: users, hospitals, training_rounds,                             |
|          round_participations, prediction_records                       |
|  (Stores metadata & evaluation metrics ONLY — zero patient datasets)    |
+-------------------------------------------------------------------------+
```

### 2. Federated Averaging (FedAvg) Mathematical Formulation

Let $S_t$ denote the subset of hospitals that are **APPROVED**, **ONLINE** (active Flower client process), and explicitly **SELECTED** by the administrator for training round $t$. Each participating hospital $k \in S_t$ holds $n_k$ private patient records $(X_k, y_k)$ and trains a local L2-regularized binary Logistic Regression model:

$$\mathcal{L}_k(w, b) = -rac{1}{n_k} \sum_{i=1}^{n_k} \left[ y_{k,i} \log \sigma(x_{k,i}^	op w + b) + (1 - y_{k,i}) \log(1 - \sigma(x_{k,i}^	op w + b)) ight] + rac{1}{2 C n_k} \|w\|_2^2$$

After local training, hospital $k$ transmits only its parameter vector $(w_k^{(t)}, b_k^{(t)})$, local standardization statistics $(\mu_k, \sigma_k^2)$, and sample count $n_k$ to the central coordinator. The central coordinator computes the global FedAvg update weighted by sample count $N_t = \sum_{k \in S_t} n_k$:

$$w_{	ext{global}}^{(t)} = \sum_{k \in S_t} rac{n_k}{N_t} w_k^{(t)}, \qquad b_{	ext{global}}^{(t)} = \sum_{k \in S_t} rac{n_k}{N_t} b_k^{(t)}$$

$$\mu_{	ext{global}} = \sum_{k \in S_t} rac{n_k}{N_t} \mu_k, \qquad \sigma_{	ext{global}}^2 = \sum_{k \in S_t} rac{n_k}{N_t} \left( \sigma_k^2 + (\mu_k - \mu_{	ext{global}})^2 ight)$$

### 3. Dataset Partitioning & Data Leakage Prevention

- **Source Dataset**: Authentic UCI / Kaggle Pima Indians Diabetes Database (`768` records, `8` clinical biomarkers + binary `Outcome`: `500` negative, `268` positive).
- **Disjoint Stratified Split**:
  - `data/test/test_data.csv`: `154` records (`20%` held-out test set, `54` positive, `100` negative).
  - `data/hospitals/hospital_a.csv`: `153` records (`53` positive, `100` negative).
  - `data/hospitals/hospital_b.csv`: `154` records (`54` positive, `100` negative).
  - `data/hospitals/hospital_c.csv`: `153` records (`53` positive, `100` negative).
  - `data/hospitals/hospital_d.csv`: `154` records (`54` positive, `100` negative — reserved for dynamic onboarding).
- **Zero Data Leakage**: Biologically invalid `0` values in `Glucose`, `BloodPressure`, `SkinThickness`, `Insulin`, and `BMI` are imputed inside each hospital using only that hospital's local medians. Test data is transformed using only the federated training statistics $(\mu_{	ext{global}}, \sigma_{	ext{global}})$ and never influences training or imputation.

### 4. Privacy & Security Considerations

1. **Local Data Isolation**: Raw patient records never leave `hospital_client.py` and are never stored in PostgreSQL.
2. **Role-Based Access Control**: Administrative endpoints require `ROLE_ADMIN` authentication.
3. **Important Privacy Limitation Disclosure**: Standard Federated Learning (`FedAvg`) prevents direct sharing of raw records, but model parameter updates can still be susceptible to gradient inversion or membership inference attacks. Production clinical deployments should pair Federated Learning with **Differential Privacy (DP-SGD)** and **Cryptographic Secure Aggregation (SecAgg)**. This academic system does not claim automatic HIPAA or GDPR compliance.
