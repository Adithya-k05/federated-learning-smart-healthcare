/**
 * training.js — Hospital Selection & Flower FedAvg Round Execution
 */

let currentHospitals = [];

async function loadTrainingPage() {
    try {
        const [hospitals, rounds] = await Promise.all([
            apiFetch("/api/hospitals"),
            apiFetch("/api/training/rounds")
        ]);
        currentHospitals = hospitals || [];
        renderSelectionTable();
        renderRoundsTable(rounds || []);
    } catch (err) {
        showAlert("trainingAlert", "Failed to load training coordinator data: " + err.message, "error");
    }
}

function renderSelectionTable() {
    const tbody = document.getElementById("selectionTableBody");
    if (currentHospitals.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5">No hospitals registered.</td></tr>';
        return;
    }

    tbody.innerHTML = currentHospitals.map(h => {
        const eligible = h.approvalStatus === "APPROVED" && h.connectionStatus === "ONLINE";
        const appBadge = h.approvalStatus === "APPROVED" ? "badge-approved"
            : h.approvalStatus === "PENDING" ? "badge-pending" : "badge-rejected";
        const connBadge = h.connectionStatus === "ONLINE" ? "badge-online" : "badge-offline";

        return `
            <tr>
                <td>
                    <input type="checkbox"
                           class="hosp-select-cb"
                           data-id="${h.id}"
                           data-code="${h.hospitalCode}"
                           ${h.selectedForRound && eligible ? "checked" : ""}
                           ${!eligible ? "disabled" : ""}
                           onchange="toggleHospitalSelection(${h.id}, this.checked)">
                </td>
                <td>
                    <strong>${h.hospitalCode}</strong><br>
                    <span style="font-size:0.8rem;color:#64748b;">${h.hospitalName}</span>
                </td>
                <td><span class="badge ${appBadge}">${h.approvalStatus}</span></td>
                <td><span class="badge ${connBadge}">${h.connectionStatus} (Port ${h.clientPort})</span></td>
                <td>${h.localSampleCount}</td>
            </tr>
        `;
    }).join("");

    updateSelectedCohortBanner();
}

function updateSelectedCohortBanner() {
    const checked = Array.from(document.querySelectorAll(".hosp-select-cb:checked"))
        .map(cb => cb.getAttribute("data-code"));
    const span = document.getElementById("selectedCohortText");
    span.textContent = checked.length > 0 ? checked.join(", ") : "None selected";
}

async function toggleHospitalSelection(id, selected) {
    hideAlert("trainingAlert");
    try {
        await apiFetch(`/api/hospitals/${id}/select`, {
            method: "POST",
            body: { selected }
        });
        await loadTrainingPage();
    } catch (err) {
        showAlert("trainingAlert", err.message, "error");
        await loadTrainingPage();
    }
}

async function selectPreset(codes) {
    hideAlert("trainingAlert");
    try {
        for (const h of currentHospitals) {
            const wantSelect = codes.includes(h.hospitalCode);
            if (wantSelect && (h.approvalStatus !== "APPROVED" || h.connectionStatus !== "ONLINE")) {
                throw new Error(
                    `Cannot select ${h.hospitalCode} in preset because its approvalStatus=${h.approvalStatus} and connectionStatus=${h.connectionStatus}. Approve and start its Flower client on the Hospitals page first.`
                );
            }
            if (h.selectedForRound !== wantSelect) {
                if (wantSelect || h.approvalStatus === "APPROVED") {
                    await apiFetch(`/api/hospitals/${h.id}/select`, {
                        method: "POST",
                        body: { selected: wantSelect }
                    });
                }
            }
        }
        await loadTrainingPage();
        showAlert("trainingAlert", "Selected cohort updated to: " + codes.join(", "), "info");
    } catch (err) {
        showAlert("trainingAlert", err.message, "error");
    }
}

function renderRoundsTable(rounds) {
    const tbody = document.getElementById("trainingRoundsBody");
    if (rounds.length === 0) {
        tbody.innerHTML = '<tr><td colspan="10">No training rounds executed yet. Select hospitals above and start Round 1.</td></tr>';
        return;
    }

    tbody.innerHTML = rounds.map(r => {
        const stClass = r.status === "COMPLETED" ? "badge-completed" : "badge-failed";
        const participants = (r.participatingHospitals || []).join(", ") || "—";
        return `
            <tr>
                <td><strong>Round #${r.roundNumber}</strong></td>
                <td><span class="badge ${stClass}">${r.status}</span></td>
                <td>${r.aggregationAlgorithm} (${r.numSubRounds} sub-rounds)</td>
                <td><strong>${participants}</strong></td>
                <td>${r.totalSamples}</td>
                <td><strong>${formatPct(r.accuracy)}</strong></td>
                <td>${formatPct(r.precisionScore)}</td>
                <td>${formatPct(r.recallScore)}</td>
                <td>${formatPct(r.f1Score)}</td>
                <td>${r.durationSeconds ? r.durationSeconds + "s" : "—"}</td>
            </tr>
        `;
    }).join("");
}

document.addEventListener("DOMContentLoaded", () => {
    loadTrainingPage();
    const form = document.getElementById("startTrainingForm");
    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            hideAlert("trainingAlert");

            const selectedCodes = Array.from(document.querySelectorAll(".hosp-select-cb:checked"))
                .map(cb => cb.getAttribute("data-code"));

            if (selectedCodes.length === 0) {
                showAlert("trainingAlert", "Please select at least one approved and online hospital before starting training.", "error");
                return;
            }

            const btn = document.getElementById("startRoundBtn");
            btn.disabled = true;
            btn.textContent = "Running Flower FedAvg Aggregation Across " + selectedCodes.join(", ") + "...";

            try {
                const payload = {
                    selectedHospitalCodes: selectedCodes,
                    numSubRounds: parseInt(document.getElementById("numSubRounds").value, 10),
                    localEpochs: parseInt(document.getElementById("localEpochs").value, 10),
                    cReg: parseFloat(document.getElementById("cReg").value)
                };

                const round = await apiFetch("/api/training/start", {
                    method: "POST",
                    body: payload
                });

                const excluded = currentHospitals
                    .map(h => h.hospitalCode)
                    .filter(c => !round.participatingHospitals.includes(c));

                showAlert(
                    "trainingAlert",
                    `Round #${round.roundNumber} COMPLETED! Participating hospitals: ${round.participatingHospitals.join(", ")} (Excluded: ${excluded.join(", ") || "None"}). Global Test Accuracy: ${formatPct(round.accuracy)}.`,
                    "success"
                );

                const resBox = document.getElementById("roundResultBox");
                const resContent = document.getElementById("roundResultContent");
                resBox.style.display = "block";
                resContent.innerHTML = `
                    <div><strong>Round Number:</strong> #${round.roundNumber} (${round.aggregationAlgorithm})</div>
                    <div><strong>Participating Hospitals:</strong> ${round.participatingHospitals.join(", ")}</div>
                    <div><strong>Excluded Hospitals:</strong> ${excluded.join(", ") || "None"}</div>
                    <div><strong>Total Local Patient Records Aggregated:</strong> ${round.totalSamples}</div>
                    <div><strong>Global Test Metrics:</strong> Accuracy: <strong>${formatPct(round.accuracy)}</strong> | Precision: <strong>${formatPct(round.precisionScore)}</strong> | Recall: <strong>${formatPct(round.recallScore)}</strong> | F1: <strong>${formatPct(round.f1Score)}</strong> | Loss: <strong>${formatNum(round.loss, 4)}</strong></div>
                `;

                await loadTrainingPage();
            } catch (err) {
                showAlert("trainingAlert", "Training round failed: " + err.message, "error");
            } finally {
                btn.disabled = false;
                btn.textContent = "Start Federated Learning Training Round";
            }
        });
    }
});
