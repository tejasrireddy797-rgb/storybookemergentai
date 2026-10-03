import axios from "axios";

const badValue = (v) => !v || ["undefined", "null"].includes(String(v).trim().toLowerCase());
const defaultApiError = "Something went wrong. Please try again.";
const htmlLike = (value) =>
    typeof value === "string" && /<(?:!doctype|html|body|head)\b/i.test(value);
const deployedBackendByHost = {
    "storieswewrote.com": "https://storieswewrote-backend.onrender.com",
    "www.storieswewrote.com": "https://storieswewrote-backend.onrender.com",
};

function normalizeUrl(raw) {
    if (badValue(raw)) return "";
    return String(raw).trim().replace(/\/+$/, "");
}

function formatDetailValue(detail) {
    if (detail == null) return "";
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail))
        return detail
            .map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e)))
            .filter(Boolean)
            .join(" ");
    if (detail && typeof detail.msg === "string") return detail.msg;
    if (detail && typeof detail.detail === "string") return detail.detail;
    if (detail && typeof detail.error === "string") return detail.error;
    if (detail && typeof detail.message === "string") return detail.message;
    if (detail && typeof detail === "object") {
        try {
            return Object.keys(detail).length ? JSON.stringify(detail) : "";
        } catch (_) {
            return "";
        }
    }
    return String(detail);
}

export function resolveBackendUrl() {
    const configured = normalizeUrl(process.env.REACT_APP_BACKEND_URL || process.env.REACT_APP_API_URL || "");
    if (configured) return configured;
    if (typeof window !== "undefined") {
        const host = String(window.location.hostname || "").toLowerCase();
        if (host === "localhost" || host === "127.0.0.1") return "http://localhost:8000";
        if (deployedBackendByHost[host]) return deployedBackendByHost[host];
        if (host.includes("backend") && host.endsWith(".onrender.com")) return normalizeUrl(window.location.origin);
    }
    return "";
}

const BACKEND_URL = resolveBackendUrl();
export const API = BACKEND_URL ? `${BACKEND_URL}/api` : "/api";

const api = axios.create({ baseURL: API, withCredentials: true });

api.interceptors.request.use((config) => {
    const token = localStorage.getItem("fs_token");
    if (token) config.headers.Authorization = "Bearer " + token;
    return config;
});

export function formatApiErrorDetail(detail) {
    if (detail == null) return defaultApiError;
    if (typeof detail === "string" || Array.isArray(detail)) return formatDetailValue(detail) || defaultApiError;

    const response = detail.response;
    if (response) {
        if (htmlLike(response?.data)) {
            return "The backend returned an unexpected HTML response. Verify your backend URL and deployment routing.";
        }
        const responseDetail = formatDetailValue(response?.data?.detail ?? response?.data);
        if (responseDetail) return responseDetail;
        if (response.status === 404) {
            return "The backend route was not found. Verify REACT_APP_BACKEND_URL and keep SPA rewrites on the frontend only.";
        }
        if (response.status >= 500) {
            return "The server is temporarily unavailable. Please try again shortly.";
        }
        return defaultApiError;
    }

    if (detail.code === "ERR_NETWORK" || String(detail.message || "").toLowerCase() === "network error") {
        return "Cannot reach the backend. Verify REACT_APP_BACKEND_URL, backend availability, and CORS origins.";
    }

    return formatDetailValue(detail) || defaultApiError;
}

export default api;
