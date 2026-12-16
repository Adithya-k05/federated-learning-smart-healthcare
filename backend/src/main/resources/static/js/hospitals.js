/**
 * hospitals.js — Hospital Registration, Governance, and Flower Client Node Control
 */

function prefillHospitalD() {
    document.getElementById("hospitalCode").value = "HOSP-D";
    document.getElementById("hospitalName").value = "Hospital D (Narayana Smart Clinic)";
    document.getElementById("location").value = "Coimbatore, Tamil Nadu";
    document.getElementById("contactEmail").value = "fl-node-d@narayanaclinic.org";
    document.getElementById("clientPort").value = "9094";
    document.getElementById("datasetPath").value = "data/hospitals/hospital_d.csv";
}

async function loadHospitals() {
    try {
        const hospitals = await apiFetch("/api/hospitals");
        const tbody = document.getElementById("hospitalsTableBody");
        if (!hospitals || hospitals.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7">No hospitals found.</td></tr>';
            return;
        }

        tbody.innerHTML = hospitals.map(h => {
            const appClass = h.approvalStatus === "APPROVED" ? "badge-approved"
                : h.approvalStatus === "PENDING" ? "badge-pending" : "badge-rejected";
            const connClass = h.connectionStatus === "ONLINE" ? "badge-online" : "badge-offline";
            const connLabel = h.connectionStatus === "ONLINE"
                ? `ONLINE (Port ${h.clientPort}${h.clientPid ? ", PID " + h.clientPid : ""})`
                : `OFFLINE (Port ${h.clientPort})`;

            const clientBtn = h.connectionStatus === "ONLINE"
                ? `<button class="btn btn-outline btn-sm" onclick="stopClientNode(${h.id}, '${h.hospitalCode}')">Stop Client</button>`
                : `<button class="btn btn-primary btn-sm" onclick="startClientNode(${h.id}, '${h.hospitalCode}')">Start Flower Client</button>`;

            return `
                <tr>
                    <td><strong>${h.hospitalCode}</strong></td>
                    <td>
                        <div><strong>${h.hospitalName}</strong></div>
                        <div style="font-size:0.8rem;color:#64748b;">${h.location} &bull; ${h.contactEmail}</div>
                    </td>
                    <td><span class="badge ${appClass}">${h.approvalStatus}</span></td>
                    <td><span class="badge ${connClass}">${connLabel}</span></td>
                    <td>
                        <div><code>${h.datasetPath}</code></div>
                        <div style="font-size:0.8rem;color:#475569;">${h.localSampleCount} local patient records</div>
                    </td>
                    <td>
                        ${h.selectedForRound
                            ? '<span class="badge badge-info">SELECTED</span>'
                            : '<span class="badge badge-pending">NOT SELECTED</span>'}
                    </td>
                    <td>
                        <div class="action-group">
                            <button class="btn btn-success btn-sm" onclick="hospitalAction(${h.id}, 'approve')" ${h.approvalStatus === 'APPROVED' ? 'disabled' : ''}>Approve</button>
                            <button class="btn btn-warning btn-sm" onclick="hospitalAction(${h.id}, 'suspend')" ${h.approvalStatus === 'SUSPENDED' ? 'disabled' : ''}>Suspend</button>
                            <button class="btn btn-danger btn-sm" onclick="hospitalAction(${h.id}, 'reject')" ${h.approvalStatus === 'REJECTED' ? 'disabled' : ''}>Reject</button>
                            ${clientBtn}
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    } catch (err) {
        showAlert("hospitalAlert", "Failed to load hospitals: " + err.message, "error");
    }
}

async function hospitalAction(id, action) {
    hideAlert("hospitalAlert");
    try {
        const updated = await apiFetch(`/api/hospitals/${id}/${action}`, { method: "POST" });
        showAlert(
            "hospitalAlert",
            `Hospital ${updated.hospitalCode} status updated to ${updated.approvalStatus}. (Note: Approval does not automatically select the hospital for training.)`,
            "success"
        );
        await loadHospitals();
    } catch (err) {
        showAlert("hospitalAlert", err.message, "error");
    }
}

async function startClientNode(id, code) {
    hideAlert("hospitalAlert");
    showAlert("hospitalAlert", `Starting Flower NumPyClient process for ${code}...`, "info");
    try {
        const res = await apiFetch(`/api/hospitals/${id}/start-client`, { method: "POST" });
        showAlert(
            "hospitalAlert",
            `Flower client process for ${code} is now ONLINE on port ${res.clientPort} (PID ${res.clientPid}, ${res.localSampleCount} local records).`,
            "success"
        );
        await loadHospitals();
    } catch (err) {
        showAlert("hospitalAlert", `Failed to start client for ${code}: ` + err.message, "error");
    }
}

async function stopClientNode(id, code) {
    hideAlert("hospitalAlert");
    try {
        await apiFetch(`/api/hospitals/${id}/stop-client`, { method: "POST" });
        showAlert("hospitalAlert", `Flower client process for ${code} stopped.`, "info");
        await loadHospitals();
    } catch (err) {
        showAlert("hospitalAlert", `Failed to stop client for ${code}: ` + err.message, "error");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    loadHospitals();
    const form = document.getElementById("registerHospitalForm");
    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            hideAlert("hospitalAlert");
            const payload = {
                hospitalCode: document.getElementById("hospitalCode").value.trim(),
                hospitalName: document.getElementById("hospitalName").value.trim(),
                location: document.getElementById("location").value.trim(),
                contactEmail: document.getElementById("contactEmail").value.trim(),
                clientHost: "127.0.0.1",
                clientPort: parseInt(document.getElementById("clientPort").value, 10),
                datasetPath: document.getElementById("datasetPath").value.trim()
            };
            try {
                const created = await apiFetch("/api/hospitals/register", {
                    method: "POST",
                    body: payload
                });
                showAlert(
                    "hospitalAlert",
                    `Registered ${created.hospitalCode} (${created.hospitalName}) with status PENDING. Approve the hospital and start its Flower client process before selecting it for a round.`,
                    "success"
                );
                form.reset();
                await loadHospitals();
            } catch (err) {
                showAlert("hospitalAlert", err.message, "error");
            }
        });
    }
});
