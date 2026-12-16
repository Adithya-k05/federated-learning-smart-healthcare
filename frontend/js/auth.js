/**
 * auth.js — Authentication & Fetch API Wrapper
 * Handles session & HTTP Basic authentication with the Spring Boot backend.
 */

const AUTH_STORAGE_KEY = "fl_healthcare_admin_auth";

function getStoredAuth() {
    try {
        const raw = localStorage.getItem(AUTH_STORAGE_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch (e) {
        return null;
    }
}

function setStoredAuth(username, password) {
    const token = btoa(username + ":" + password);
    localStorage.setItem(
        AUTH_STORAGE_KEY,
        JSON.stringify({ username, token, loggedInAt: new Date().toISOString() })
    );
}

function clearStoredAuth() {
    localStorage.removeItem(AUTH_STORAGE_KEY);
}

async function apiFetch(url, options = {}) {
    const stored = getStoredAuth();
    const headers = Object.assign(
        { "Accept": "application/json" },
        options.headers || {}
    );
    if (options.body && typeof options.body === "object" && !(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(options.body);
    }
    if (stored && stored.token) {
        headers["Authorization"] = "Basic " + stored.token;
    }

    const response = await fetch(url, Object.assign({}, options, {
        headers,
        credentials: "same-origin"
    }));

    if (response.status === 401 && !window.location.pathname.endsWith("login.html")) {
        clearStoredAuth();
        window.location.href = "/login.html";
        throw new Error("Session expired or unauthorized. Please log in.");
    }

    const text = await response.text();
    let data = {};
    try {
        data = text ? JSON.parse(text) : {};
    } catch (e) {
        data = { message: text };
    }

    if (!response.ok) {
        throw new Error(data.message || data.error || ("Request failed with status " + response.status));
    }
    return data;
}

function showAlert(elementId, message, type = "info") {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.className = "alert show alert-" + type;
    el.textContent = message;
}

function hideAlert(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.className = "alert";
    el.textContent = "";
}

async function requireAuthOnPage() {
    if (window.location.pathname.endsWith("login.html")) {
        return;
    }
    const stored = getStoredAuth();
    if (!stored) {
        try {
            const st = await fetch("/api/auth/status", { credentials: "same-origin" }).then(r => r.json());
            if (!st.authenticated) {
                window.location.href = "/login.html";
                return;
            }
        } catch (e) {
            window.location.href = "/login.html";
            return;
        }
    }
    const userSpan = document.getElementById("navUsername");
    if (userSpan && stored) {
        userSpan.textContent = "Admin: " + stored.username;
    }
}

async function logoutAdmin() {
    try {
        await apiFetch("/api/auth/logout", { method: "POST" });
    } catch (e) {
        // Ignore network error on logout
    }
    clearStoredAuth();
    window.location.href = "/login.html";
}

function formatPct(val) {
    if (val === null || val === undefined || isNaN(val)) return "—";
    return (Number(val) * 100).toFixed(2) + "%";
}

function formatNum(val, digits = 4) {
    if (val === null || val === undefined || isNaN(val)) return "—";
    return Number(val).toFixed(digits);
}

// Login form handler when on login.html
document.addEventListener("DOMContentLoaded", () => {
    const loginForm = document.getElementById("loginForm");
    if (loginForm) {
        loginForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            hideAlert("loginAlert");
            const username = document.getElementById("username").value.trim();
            const password = document.getElementById("password").value;
            const btn = document.getElementById("loginBtn");
            btn.disabled = true;
            btn.textContent = "Signing in...";
            try {
                setStoredAuth(username, password);
                await apiFetch("/api/auth/login", {
                    method: "POST",
                    body: { username, password }
                });
                window.location.href = "/index.html";
            } catch (err) {
                clearStoredAuth();
                showAlert("loginAlert", err.message || "Invalid credentials", "error");
            } finally {
                btn.disabled = false;
                btn.textContent = "Sign In to FL Coordinator";
            }
        });
    } else {
        requireAuthOnPage();
    }
});
