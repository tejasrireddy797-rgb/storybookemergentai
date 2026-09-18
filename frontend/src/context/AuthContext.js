import { createContext, useContext, useEffect, useState } from "react";
import api, { formatApiErrorDetail } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null); // null = checking, false = anon, obj = user
    const [ready, setReady] = useState(false);

    useEffect(() => {
        let active = true;
        const token = localStorage.getItem("fs_token");
        if (!token) {
            setUser(false);
            setReady(true);
            return undefined;
        }

        api
            .get("/auth/me")
            .then(({ data }) => {
                if (!active) return;
                setUser(data.user);
            })
            .catch(() => {
                localStorage.removeItem("fs_token");
                if (active) setUser(false);
            })
            .finally(() => {
                if (active) setReady(true);
            });
        return () => {
            active = false;
        };
    }, []);

    const login = async (email, password) => {
        const { data } = await api.post("/auth/login", { email, password });
        localStorage.setItem("fs_token", data.token);
        setUser(data.user);
        return data.user;
    };

    const register = async (name, email, password) => {
        const { data } = await api.post("/auth/register", { name, email, password });
        localStorage.setItem("fs_token", data.token);
        setUser(data.user);
        return data.user;
    };

    const logout = async () => {
        try {
            await api.post("/auth/logout");
        } catch (_) {}
        localStorage.removeItem("fs_token");
        setUser(false);
    };

    return (
        <AuthContext.Provider value={{ user, ready, login, register, logout }}>
            {children}
        </AuthContext.Provider>
    );
}

export const useAuth = () => useContext(AuthContext);
export { formatApiErrorDetail };
