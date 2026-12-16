# Cloud-Based Federated Learning for Smart Healthcare
## Demo Script and Viva Preparation for Adithya

**Presentation:** 17 December 2026, 9:00 am–1:00 pm  
**Venue:** 17201 PTC

---

## 1. Before you enter the room

Carry and check:

- Laptop and charger
- Project ZIP and extracted project folder
- PPT file
- This demo/viva preparation file
- Python installed and added to PATH
- Browser working
- Backup copy of the PPT and project in Google Drive or a pen drive, if available

Before your turn:

1. Extract `healthcare-clean.zip`.
2. Open the extracted project folder.
3. Run `setup.bat` only if this is the first time on that laptop.
4. Run `run.bat`.
5. Open the URL printed by `run.bat`. In the current project, `run.bat` prints **http://localhost:8081**.
6. Login with username `admin` and password `admin123`.
7. Confirm Hospitals A, B and C show **APPROVED** and **ONLINE**.
8. Keep the PPT and browser open in separate tabs/windows.

Do not wait until your name is called to start the project. Start and test it before your turn.

---

## 2. Thirty-second project introduction

Say this first:

> Good morning everyone. My final-year project is **Cloud-Based Federated Learning for Smart Healthcare**. The main aim is to train a diabetes prediction model across multiple hospitals without sharing raw patient records. Each hospital trains a local logistic regression model using its own private data. Only model parameters are sent to the central coordinator, where they are combined using Federated Averaging, or FedAvg. The resulting global model is used for diabetes risk prediction. I used Python, Flower and scikit-learn for federated learning, Java Spring Boot for the backend, PostgreSQL for metadata, and HTML, CSS and JavaScript for the dashboard.

---

## 3. Recommended presentation order

### Step 1: Present the PPT first

Explain in this order:

1. Problem statement
2. Proposed solution
3. System architecture
4. Dataset and privacy
5. FedAvg workflow
6. Technology stack
7. Demo flow
8. Results
9. Limitations and future work
10. Conclusion

Do not read every word on the slides. Explain the main point of each slide in your own words.

### Step 2: Show the live demo

Follow the demo flow below.

### Step 3: Show the code only if asked

If faculty/HR asks for code, show these files in order:

1. `fl_engine/hospital_client.py` — local hospital training
2. `fl_engine/fl_server.py` — FedAvg coordination
3. `fl_engine/prepare_data.py` — dataset partitioning
4. `backend/src/main/java/com/smarthealth/fl/controller/` — REST APIs
5. `backend/src/main/java/com/smarthealth/fl/service/` — business logic and governance
6. `frontend/js/` — dashboard behaviour
7. `docs/TEST_REPORT.md` — testing evidence

---

## 4. Five-minute live demo flow

### Demo 1: Login and dashboard

Action:

- Open the application.
- Login as `admin`.
- Show the dashboard.

Say:

> This is the administrator dashboard. Hospitals A, B and C are approved, online and selected for training. Each hospital runs as an independent client process with its own local dataset partition.

Point out:

- Hospital A: 153 records, port 9091
- Hospital B: 154 records, port 9092
- Hospital C: 153 records, port 9093

### Demo 2: Start Federated Learning Round 1

Action:

- Open **Training Rounds**.
- Confirm A, B and C are selected.
- Click **Start Federated Learning Training Round**.

Say:

> Each hospital trains locally. Raw patient records do not leave the hospital. The hospitals send only model coefficients, intercept, scaling statistics and sample count. The coordinator combines them using sample-weighted FedAvg and evaluates the global model on a separate held-out test set.

Expected Round 1 result:

- Participants: A, B, C
- Total samples: 460
- Accuracy: **79.22%**
- Precision: **77.50%**
- Recall: **57.41%**
- F1-score: **65.96%**
- Loss: **0.4788**

### Demo 3: Dynamic onboarding of Hospital D

Action:

- Open **Hospitals**.
- Use **Pre-fill Hospital D (Demo Onboarding)** if available.
- Register Hospital D.
- Show that it starts as `PENDING`, `OFFLINE` and `NOT SELECTED`.
- Approve Hospital D.
- Show that approval alone does not select it or start its client.
- Click **Start Flower Client**.
- Show Hospital D becoming `ONLINE` on port 9094.

Say:

> This demonstrates hospital governance. Registration does not automatically give training access. A hospital must be approved by the administrator, its client must be online, and the administrator must explicitly select it.

### Demo 4: Round 2 excluding Hospital B

Action:

- Open **Training Rounds**.
- Select A, C and D.
- Deselect B.
- Start the training round.

Say:

> In Round 2, Hospital B is excluded and newly onboarded Hospital D participates. This proves that the administrator controls participation and unselected hospitals are not included in aggregation.

Expected Round 2 result:

- Participants: A, C, D
- Excluded: B
- Total samples: 460
- Accuracy: **77.27%**
- Precision: **75.68%**
- Recall: **51.85%**
- F1-score: **61.54%**

### Demo 5: Analytics

Action:

- Open **Analytics**.
- Show round history and participation history.

Say:

> Analytics shows the metrics for each round and proves which hospitals participated. Hospital B participated in Round 1 only, while Hospital D joined in Round 2.

### Demo 6: Diabetes prediction

Action:

- Open **Diabetes Prediction**.
- Load the high-risk sample and run prediction.
- Load the low-risk sample and run prediction.

Say:

> The global federated model predicts diabetes probability from eight clinical features. This is a risk-prediction aid, not a replacement for medical diagnosis. A high-risk result should be confirmed through clinical tests such as HbA1c and fasting plasma glucose.

Documented Round 2 examples:

- High-risk sample: Diabetic/positive, 63.8% probability
- Low-risk sample: Non-diabetic/negative, 5.04% probability

Exact probabilities can differ if the model round or training selection differs, so explain the result shown on your screen rather than forcing the documented number.

---

## 5. Architecture explanation

Use this simple flow:

```text
Hospital A data -> local model --\
Hospital B data -> local model ----> FedAvg coordinator -> global model
Hospital C data -> local model --/              |
                                                v
                                      Spring Boot backend
                                                |
                                      Dashboard + prediction
```

Say:

> The system has four main layers. First, hospital edge nodes store private data and train local models. Second, the Flower coordinator performs FedAvg aggregation. Third, the Spring Boot backend handles authentication, hospital governance, training coordination and prediction APIs. Fourth, PostgreSQL stores hospital metadata, training rounds, participation records and prediction records. It does not store the raw hospital patient datasets. The frontend is built using HTML, CSS and JavaScript.

---

## 6. Dataset explanation

- Dataset: Pima Indians Diabetes Dataset
- Total records: 768
- Features: 8 clinical biomarkers
- Output: diabetic or non-diabetic
- Hospital A: 153 records
- Hospital B: 154 records
- Hospital C: 153 records
- Hospital D: 154 records
- Held-out test set: 154 records
- Partitions are stratified and non-overlapping.
- Invalid zero values in selected medical fields are handled using local hospital medians.
- Test data is not used for training.

Important sentence:

> The dataset is partitioned to simulate separate hospitals, so no hospital receives another hospital's patient records.

---

## 7. FedAvg explanation

Simple explanation:

> FedAvg means Federated Averaging. Each hospital trains its own model. The central server calculates a weighted average of the local model parameters. Hospitals with more samples receive slightly more weight. The combined parameters become the new global model.

Formula:

```text
Global model = sum((hospital samples / total samples) x hospital model)
```

Example:

```text
Round 1 samples = 153 + 154 + 153 = 460
Hospital A weight = 153 / 460
Hospital B weight = 154 / 460
Hospital C weight = 153 / 460
```

---

## 8. Likely viva questions and answers

### What is federated learning?

Federated learning is a machine-learning method where multiple clients train models on local data and share model updates instead of sharing raw data.

### Why did you choose healthcare?

Healthcare data is sensitive and hospitals cannot freely share patient records. Federated learning allows collaboration while keeping raw records inside each hospital.

### Why diabetes prediction?

Diabetes is a major health problem, and early risk identification can support timely clinical testing and lifestyle intervention. The Pima dataset also provides structured clinical features suitable for demonstrating federated learning.

### Why logistic regression?

It is simple, interpretable, works well for binary classification, and its coefficients can be averaged easily in FedAvg. It also allows feature-contribution explanation.

### Why Flower?

Flower provides a framework for federated learning clients and server coordination. It helps simulate distributed hospital nodes and model aggregation.

### What exactly is shared with the server?

Model coefficients, intercept, feature-scaling statistics and sample count. Raw patient records are not shared.

### Is federated learning completely private?

No. It prevents direct raw-data sharing, but model updates can still leak some information through attacks such as membership inference or gradient inversion. Production systems should add differential privacy and secure aggregation.

### Why is recall lower than accuracy?

The dataset is imbalanced, with more non-diabetic than diabetic records. Accuracy can look high even when some positive cases are missed. Recall shows how many actual diabetic cases were detected, so it is important in healthcare.

### Why did Round 2 accuracy decrease?

Round 2 used a different hospital combination: A, C and D instead of A, B and C. Different local data distributions produce a different global model. The purpose of Round 2 was also to demonstrate dynamic onboarding and exclusion governance, not only accuracy improvement.

### What is the role of Spring Boot?

Spring Boot provides REST APIs, authentication, hospital governance, training-round management, analytics and prediction services.

### What is stored in PostgreSQL?

Users, hospital metadata, training rounds, participation history and prediction records. Raw hospital datasets are not stored in PostgreSQL.

### How do you prevent an unapproved hospital from training?

The backend and coordinator check three conditions: the hospital must be `APPROVED`, its client must be `ONLINE`, and the administrator must select it.

### What happens if a hospital goes offline?

It cannot be selected for a new round until its client is started again. This prevents incomplete or false participation.

### How did you test the project?

The project has 16 documented end-to-end tests covering dataset partitioning, client startup, authentication, governance rules, two training rounds, prediction and analytics. All 16 passed in the test report.

### What are the limitations?

- Hospitals are simulated on one machine.
- The dataset is small and specific to the Pima population.
- Only logistic regression is used.
- FedAvg alone does not provide complete privacy.
- The model is not clinically validated and must not replace diagnosis.

### What is your future work?

- Differential privacy
- Secure aggregation
- Real hospital deployment
- Larger and more diverse datasets
- Non-IID data handling
- More advanced models
- Model monitoring and drift detection
- Doctor-facing explainability and audit reports

### What was your contribution?

Answer honestly according to your actual work. A safe structure is:

> I worked on understanding the federated-learning workflow, integrating the hospital clients and coordinator, connecting the backend and dashboard, testing the training rounds and prediction flow, and preparing the demonstration.

Do not claim work you cannot explain.

### Did you use AI tools?

If asked, answer honestly:

> I used AI as a development and learning assistant, but I reviewed the architecture, tested the application, verified the outputs and prepared to explain the complete workflow.

Follow your college/company rules about AI use.

---

## 9. If something fails during the demo

Stay calm. Say:

> The live service is taking time to start. Meanwhile, I will explain the architecture and show the verified test results.

Then:

1. Show the architecture slide.
2. Show `docs/TEST_REPORT.md`.
3. Show screenshots or previous results if available.
4. Check whether the browser URL matches the URL printed by `run.bat`.
5. Confirm Hospitals A, B and C are online.
6. Restart using `stop.bat`, then `run.bat`, only if necessary.

Do not spend the whole presentation debugging silently. Keep explaining while the system loads.

---

## 10. Closing statement

> To conclude, this project demonstrates that hospitals can collaboratively train a diabetes prediction model without directly sharing raw patient records. The system combines federated learning, hospital governance, a Spring Boot backend and a web dashboard. The global model achieved 79.22% accuracy in Round 1, and the project also demonstrates dynamic hospital onboarding and controlled participation. In future, differential privacy, secure aggregation and real-world clinical validation can make the system stronger. Thank you. I welcome your questions.

---

## 11. Final checklist before presenting

- [ ] PPT opens correctly
- [ ] Project starts with `run.bat`
- [ ] Correct localhost URL opened
- [ ] Login works
- [ ] Hospitals A, B and C are online
- [ ] Training Round 1 works
- [ ] Hospital D onboarding works
- [ ] Prediction page works
- [ ] Laptop charger connected
- [ ] Notifications muted
- [ ] Backup PPT/project available
