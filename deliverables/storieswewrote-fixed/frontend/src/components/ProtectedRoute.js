import { Navigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Loader2 } from "lucide-react";

export default function ProtectedRoute({ children }) {
    const { user, ready } = useAuth();
    if (!ready)
        return (
            <div className="min-h-screen flex items-center justify-center" data-testid="route-loading">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </div>
        );
    if (!user) return <Navigate to="/login" replace />;
    return children;
}
