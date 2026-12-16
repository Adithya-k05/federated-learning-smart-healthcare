/**
 * app.js — Main Overview Dashboard Logic
 */

async function loadDashboard() {
    hideAlert("dashboardAlert");
    try {
        const data = await apiFetch("/api/dashboard/summary");

        document.getElementById("kpiTotalHospitals").textContent = data.totalHospitals ?? 0;
        document.getElementById("kpiApprovedHospitals").textContent = data.approvedHospitals ?? 0;
        document.getElementById("kpiPendingHospitals").textContent = data.pendingHospitals ?? 0;
        document.getElementById("kpiOnlineHospitals").textContent = data.onlineHospitals ?? 0;
        document.getElementById("kpiCurrentRound").textContent = data.currentTrainingRound ?? 0;

        const latest = data.latestGlobalMetrics;
        const badge = document.getElementById("globalModelBadge");
        if (latest && latest.status === "COMPLETED") {
            badge.textContent = "Round #" + latest.roundNumber + " (" + latest.aggregationAlgorithm + " • " + latest.totalSamples + " Samples)";
            badge.className = "badge badge-completed";
            document.getElementById("metricAccuracy").textContent = formatPct(latest.accuracy);
            document.getElementById("metricPrecision").textContent = formatPct(latest.precisionScore);
            document.getElementById("metricRecall").textContent = formatPct(latest.recallScore);
            document.getElementById("metricF1").textContent = formatPct(latest.f1Score);
            document.getElementById("metricLoss").textContent = formatNum(latest.loss, 4);
        } else {
            badge.textContent = "No Completed Round Yet";
            badge.className = "badge badge-pending";
        }

        const tbody = document.getElementById("dashboardHospitalsBody");
        const hospitals = data.hospitals || [];
        if (hospitals.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8">No hospitals registered.</td></tr>';
            return;
        }

        tbody.innerHTML = hospitals.map(h => {
            const appClass = h.approvalStatus === "APPROVED" ? "badge-approved"
                : h.approvalStatus === "PENDING" ? "badge-pending" : "badge-rejected";
            const connClass = h.connectionStatus === "ONLINE" ? "badge-online" : "badge-offline";
            const connText = h.connectionStatus === "ONLINE"
                ? `ONLINE (Port ${h.clientPort}${h.clientPid ? ", PID " + h.clientPid : ""})`
                : `OFFLINE (Port ${h.clientPort})`;
            const selBadge = h.selectedForRound
                ? '<span class="badge badge-info">SELECTED</span>'
                : '<span class="badge badge-pending">UNSELECTED</span>';

            return `
                <tr>
                    <td><strong>${h.hospitalCode}</strong></td>
                    <td>${h.hospitalName}</td>
                    <td>${h.location}</td>
                    <td><span class="badge ${appClass}">${h.approvalStatus}</span></td>
                    <td><span class="badge ${connClass}">${connText}</span></td>
                    <td><code>${h.datasetPath}</code></td>
                    <td>${h.localSampleCount}</td>
                    <td>${selBadge}</td>
                </tr>
            `;
        }).join("");

    } catch (err) {
        showAlert("dashboardAlert", "Failed to load dashboard: " + err.message, "error");
    }
}

document.addEventListener("DOMContentLoaded", loadDashboard);
