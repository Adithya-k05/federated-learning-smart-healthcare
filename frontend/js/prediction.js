/**
 * prediction.js — Global Federated Model Diabetes Prediction Client
 */

function fillPatientPreset(type) {
    if (type === "high") {
        document.getElementById("patientIdentifier").value = "PT-HIGH-101";
        document.getElementById("pregnancies").value = 6;
        document.getElementById("glucose").value = 148;
        document.getElementById("bloodPressure").value = 72;
        document.getElementById("skinThickness").value = 35;
        document.getElementById("insulin").value = 168;
        document.getElementById("bmi").value = 33.6;
        document.getElementById("diabetesPedigreeFunction").value = 0.627;
        document.getElementById("age").value = 50;
    } else if (type === "low") {
        document.getElementById("patientIdentifier").value = "PT-LOW-102";
        document.getElementById("pregnancies").value = 1;
        document.getElementById("glucose").value = 85;
        document.getElementById("bloodPressure").value = 66;
        document.getElementById("skinThickness").value = 29;
        document.getElementById("insulin").value = 94;
        document.getElementById("bmi").value = 26.6;
        document.getElementById("diabetesPedigreeFunction").value = 0.351;
        document.getElementById("age").value = 31;
    } else if (type === "borderline") {
        document.getElementById("patientIdentifier").value = "PT-MOD-103";
        document.getElementById("pregnancies").value = 3;
        document.getElementById("glucose").value = 126;
        document.getElementById("bloodPressure").value = 74;
        document.getElementById("skinThickness").value = 28;
        document.getElementById("insulin").value = 135;
        document.getElementById("bmi").value = 31.2;
        document.getElementById("diabetesPedigreeFunction").value = 0.452;
        document.getElementById("age").value = 36;
    }
}

async function loadPredictionHistory() {
    try {
        const list = await apiFetch("/api/prediction/history");
        const tbody = document.getElementById("predictionHistoryBody");
        if (!list || list.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9">No predictions recorded yet.</td></tr>';
            return;
        }
        tbody.innerHTML = list.map(item => {
            const badgeClass = item.predictedOutcome === 1 ? "badge-high" : "badge-low";
            return `
                <tr>
                    <td><strong>${item.patientIdentifier || "PT-ANON"}</strong></td>
                    <td>${item.glucose}</td>
                    <td>${item.bmi}</td>
                    <td>${item.age}</td>
                    <td>${item.diabetesPedigreeFunction}</td>
                    <td><span class="badge ${badgeClass}">${item.predictionLabel}</span></td>
                    <td><strong>${formatPct(item.probability)}</strong></td>
                    <td>${item.riskLevel}</td>
                    <td>Round #${item.modelRoundNumber}</td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        // Ignore initial history error
    }
}

document.addEventListener("DOMContentLoaded", () => {
    loadPredictionHistory();

    const form = document.getElementById("predictionForm");
    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            hideAlert("predictionAlert");

            const btn = document.getElementById("predictBtn");
            btn.disabled = true;
            btn.textContent = "Evaluating Global Federated Model...";

            const payload = {
                patientIdentifier: document.getElementById("patientIdentifier").value.trim(),
                pregnancies: parseFloat(document.getElementById("pregnancies").value),
                glucose: parseFloat(document.getElementById("glucose").value),
                bloodPressure: parseFloat(document.getElementById("bloodPressure").value),
                skinThickness: parseFloat(document.getElementById("skinThickness").value),
                insulin: parseFloat(document.getElementById("insulin").value),
                bmi: parseFloat(document.getElementById("bmi").value),
                diabetesPedigreeFunction: parseFloat(document.getElementById("diabetesPedigreeFunction").value),
                age: parseFloat(document.getElementById("age").value)
            };

            try {
                const res = await apiFetch("/api/prediction", {
                    method: "POST",
                    body: payload
                });

                document.getElementById("predictionResultPlaceholder").style.display = "none";
                document.getElementById("predictionResultPanel").style.display = "block";

                const outcomeEl = document.getElementById("resOutcomeLabel");
                outcomeEl.textContent = res.predictionLabel;
                outcomeEl.style.color = res.prediction === 1 ? "#b91c1c" : "#15803d";

                const riskBadge = document.getElementById("resRiskBadge");
                riskBadge.textContent = res.riskLevel;
                riskBadge.className = "badge " + (res.prediction === 1 ? "badge-high" : "badge-low");

                const pct = Number(res.probabilityPercent || (res.probability * 100)).toFixed(2);
                document.getElementById("resProbText").textContent = pct + "%";
                const bar = document.getElementById("resProbBar");
                bar.style.width = Math.min(100, Math.max(2, Number(pct))) + "%";
                bar.style.background = res.prediction === 1 ? "#b91c1c" : "#15803d";

                document.getElementById("resClinicalNote").textContent = res.clinicalRecommendation;
                document.getElementById("resModelRound").textContent = res.modelRoundNumber;
                document.getElementById("resModelHospitals").textContent =
                    (res.participatingHospitalsInModel || []).join(", ");

                const contribDiv = document.getElementById("resContributions");
                const contribs = res.featureContributions || {};
                contribDiv.innerHTML = Object.entries(contribs).map(([feat, val]) => {
                    const num = Number(val);
                    const sign = num >= 0 ? "+" : "";
                    const color = num >= 0 ? "#b91c1c" : "#15803d";
                    return `
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px dashed #e2e8f0;">
                            <span>${feat}</span>
                            <strong style="color:${color};">${sign}${num.toFixed(4)}</strong>
                        </div>
                    `;
                }).join("");

                await loadPredictionHistory();
            } catch (err) {
                showAlert("predictionAlert", err.message, "error");
            } finally {
                btn.disabled = false;
                btn.textContent = "Run Global Federated Model Prediction";
            }
        });
    }
});
