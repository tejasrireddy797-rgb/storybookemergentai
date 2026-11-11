import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, formatApiErrorDetail } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import PasswordInput from "@/components/PasswordInput";
import { Label } from "@/components/ui/label";
import { BookHeart } from "lucide-react";
import { toast } from "sonner";

export default function AdminLogin() {
    const { login, logout } = useAuth();
    const navigate = useNavigate();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [loading, setLoading] = useState(false);

    const submit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            const user = await login(email, password);
            const isAdmin = String(user?.role || "").toLowerCase() === "admin" || user?.is_admin || user?.isAdmin || user?.admin;
            if (!isAdmin) {
                await logout();
                toast.error("Admin access required.");
                return;
            }
            toast.success("Welcome, Admin!");
            navigate("/admin");
        } catch (err) {
            toast.error(formatApiErrorDetail(err) || "Could not sign in.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-brand-bg p-8">
            <div className="w-full max-w-md">
                <div className="mb-10 text-center">
                    <div className="flex justify-center mb-4">
                        <BookHeart className="w-10 h-10 text-brand-sand" strokeWidth={1.75} />
                    </div>
                    <h1 className="font-serif text-3xl font-medium text-brand-ink mb-2">Admin Portal</h1>
                    <p className="text-brand-ink2">Stories We Wrote Management</p>
                </div>
                <div className="bg-white rounded-2xl p-8 shadow-sm border border-black/5">
                    <form onSubmit={submit} className="space-y-5">
                        <div className="space-y-2">
                            <Label htmlFor="admin-email" className="font-semibold">Email</Label>
                            <Input id="admin-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="h-11" data-testid="admin-login-email" />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="admin-password" className="font-semibold">Password</Label>
                            <PasswordInput id="admin-password" required value={password} onChange={(e) => setPassword(e.target.value)} data-testid="admin-login-password" />
                        </div>
                        <Button type="submit" disabled={loading} className="w-full h-11 bg-brand-sand text-white hover:bg-brand-sandDark font-semibold rounded-full mt-6" data-testid="admin-login-submit">
                            {loading ? "Signing in..." : "Sign In to Admin"}
                        </Button>
                    </form>
                    <p className="mt-6 text-center text-sm text-brand-ink2">
                        For admin access only.<br />
                        <Link to="/" className="text-brand-sand hover:text-brand-sandDark font-semibold">Back to home</Link>
                    </p>
                </div>
            </div>
        </div>
    );
}
