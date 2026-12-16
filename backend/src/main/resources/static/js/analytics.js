/**
 * analytics.js — Global Metrics Visualization & Hospital Participation History
 */

async function loadAnalytics() {
    hideAlert("analyticsAlert");
    try {
        const data = await apiFetch("/api/analytics");
        const latest = data.latestRound;
        const rounds = (data.trainingHistory || []).slice().reverse();
        const participations = data.participationHistory || [];

        if (latest) {
            document.getElementById("anAccuracy").textContent = formatPct(latest.accuracy);
            document.getElementById("anPrecision").textContent = formatPct(latest.precisionScore);
            document.getElementById("anRecall").textContent = formatPct(latest.recallScore);
            document.getElementById("anF1").textContent = formatPct(latest.f1Score);
            document.getElementById("anConfusion").textContent =
                `TN:${latest.trueNegatives} | FP:${latest.falsePositives} | FN:${latest.falseNegatives} | TP:${latest.truePositives}`;
        }

        drawMetricsChart(rounds);
        renderParticipationTable(participations);
    } catch (err) {
        showAlert("analyticsAlert", "Failed to load analytics: " + err.message, "error");
    }
}

function drawMetricsChart(rounds) {
    const canvas = document.getElementById("metricsCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const completed = rounds.filter(r => r.status === "COMPLETED");
    if (completed.length === 0) {
        ctx.fillStyle = "#64748b";
        ctx.font = "16px Segoe UI, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("Complete at least one Federated Learning round to view performance charts.", w / 2, h / 2);
        return;
    }

    const padLeft = 70, padRight = 40, padTop = 35, padBottom = 45;
    const plotW = w - padLeft - padRight;
    const plotH = h - padTop - padBottom;

    // Draw horizontal grid lines (0.40 to 1.00)
    ctx.strokeStyle = "#e2e8f0";
    ctx.lineWidth = 1;
    ctx.font = "12px Segoe UI, sans-serif";
    ctx.fillStyle = "#475569";
    ctx.textAlign = "right";

    for (let v = 0.4; v <= 1.001; v += 0.15) {
        const y = padTop + plotH * (1 - (v - 0.4) / 0.6);
        ctx.beginPath();
        ctx.moveTo(padLeft, y);
        ctx.lineTo(w - padRight, y);
        ctx.stroke();
        ctx.fillText((v * 100).toFixed(0) + "%", padLeft - 10, y + 4);
    }

    const series = [
        { key: "accuracy", label: "Accuracy", color: "#0284c7" },
        { key: "precisionScore", label: "Precision", color: "#15803d" },
        { key: "recallScore", label: "Recall", color: "#b45309" },
        { key: "f1Score", label: "F1-Score", color: "#7c3aed" }
    ];

    // Legend
    let lx = padLeft;
    ctx.textAlign = "left";
    series.forEach(s => {
        ctx.fillStyle = s.color;
        ctx.fillRect(lx, 10, 14, 14);
        ctx.fillStyle = "#0f172a";
        ctx.font = "600 12px Segoe UI, sans-serif";
        ctx.fillText(s.label, lx + 20, 21);
        lx += 115;
    });

    completed.forEach((r, idx) => {
        const x = completed.length === 1
            ? padLeft + plotW / 2
            : padLeft + (idx / (completed.length - 1)) * plotW;
        ctx.fillStyle = "#334155";
        ctx.textAlign = "center";
        ctx.font = "600 12px Segoe UI, sans-serif";
        const label = `Round #${r.roundNumber} [${(r.participatingHospitals || []).join(",")}]`;
        ctx.fillText(label, x, h - 14);
    });

    series.forEach((s, sIdx) => {
        ctx.strokeStyle = s.color;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        completed.forEach((r, idx) => {
            const val = Math.max(0.4, Math.min(1.0, Number(r[s.key] || 0)));
            const x = completed.length === 1
                ? padLeft + plotW / 2 + (sIdx - 1.5) * 28
                : padLeft + (idx / (completed.length - 1)) * plotW;
            const y = padTop + plotH * (1 - (val - 0.4) / 0.6);
            if (idx === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.stroke();

        completed.forEach((r, idx) => {
            const val = Math.max(0.4, Math.min(1.0, Number(r[s.key] || 0)));
            const x = completed.length === 1
                ? padLeft + plotW / 2 + (sIdx - 1.5) * 28
                : padLeft + (idx / (completed.length - 1)) * plotW;
            const y = padTop + plotH * (1 - (val - 0.4) / 0.6);
            ctx.fillStyle = s.color;
            ctx.beginPath();
            ctx.arc(x, y, 5, 0, Math.PI * 2);
            ctx.fill();
        });
    });
}

function renderParticipationTable(participations) {
    const tbody = document.getElementById("participationHistoryBody");
    if (!participations || participations.length === 0) {
        tbody.innerHTML = '<tr><td colspan="10">No hospital participation records yet.</td></tr>';
        return;
    }

    tbody.innerHTML = participations.map(p => `
        <tr>
            <td><strong>Round #${p.roundNumber}</strong></td>
            <td><span class="badge badge-info">${p.hospitalCode}</span></td>
            <td>${p.hospitalName}</td>
            <td>${p.localSamples}</td>
            <td>${formatPct(p.localAccuracy)}</td>
            <td>${formatPct(p.localPrecision)}</td>
            <td>${formatPct(p.localRecall)}</td>
            <td>${formatPct(p.localF1)}</td>
            <td>${formatNum(p.localLoss, 4)}</td>
            <td style="font-size:0.8rem;color:#64748b;">${p.participatedAt ? new Date(p.participatedAt).toLocaleString() : "—"}</td>
        </tr>
    `).join("");
}

document.addEventListener("DOMContentLoaded", loadAnalytics);
