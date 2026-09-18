import axios from "axios";

const badValue = (v) => !v || ["undefined", "null"].includes(String(v).trim().toLowerCase());

export function resolveBackendUrl() {
    const raw = process.env.REACT_APP_BACKEND_URL || process.env.REACT_APP_API_URL || "";
    if (!badValue(raw)) return raw.replace(/\/+$/, "");
    if (typeof window !== "undefined") {
        const host = window.location.hostname;
        if (host === "localhost" || host === "127.0.0.1") return "http://localhost:8000";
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
    if (detail == null) return "Something went wrong. Please try again.";
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail))
        return detail
            .map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e)))
            .filter(Boolean)
            .join(" ");
    if (detail && typeof detail.msg === "string") return detail.msg;
    return String(detail);
}

export default api;
