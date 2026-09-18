import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, formatApiErrorDetail } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import PasswordInput from "@/components/PasswordInput";
import { Label } from "@/components/ui/label";
import { BookHeart, Loader2 } from "lucide-react";
import { toast } from "sonner";

export default function Login() {
    const { login } = useAuth();
    const navigate = useNavigate();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [loading, setLoading] = useState(false);

    const submit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            const user = await login(email, password);
            toast.success("Welcome back.");
            navigate((String(user?.role || "").toLowerCase() === "admin" || user?.is_admin || user?.isAdmin || user?.admin) ? "/admin" : "/dashboard");
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not sign in.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen grid lg:grid-cols-2">
            <div className="hidden lg:block relative overflow-hidden bg-brand-sageDark">
                <img
                    src="https://images.unsplash.com/photo-1758687126981-417a59c589a9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA3MDR8MHwxfHNlYXJjaHwzfHxmYW1pbHklMjByZWFkaW5nJTIwYm9vayUyMHRvZ2V0aGVyfGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85"
                    alt="Family reading together"
                    className="absolute inset-0 w-full h-full object-cover opacity-80"
                />
                <div className="absolute inset-0 bg-brand-sandDark/40" />
                <div className="absolute bottom-12 left-12 right-12 z-10">
                    <p className="font-serif text-4xl text-white leading-tight italic">
                        "Start children off on the way they should go."
                    </p>
                    <p className="mt-3 text-white/80 text-sm tracking-[0.2em] uppercase">Living Pages</p>
                </div>
            </div>

            <div className="flex items-center justify-center p-8 bg-brand-bg">
                <div className="w-full max-w-sm animate-fade-up">
                    <Link to="/" className="flex items-center gap-2.5 mb-10">
                        <BookHeart className="w-7 h-7 text-brand-sand" strokeWidth={1.75} />
                        <span className="font-serif text-2xl font-medium">Living Pages</span>
                    </Link>
                    <h1 className="font-serif text-4xl font-medium text-brand-ink">Welcome back</h1>
                    <p className="text-brand-ink2 mt-2">Sign in to continue your storybooks.</p>

                    <form onSubmit={submit} className="mt-8 space-y-5" data-testid="login-form">
                        <div className="space-y-2">
                            <Label htmlFor="email">Email</Label>
                            <Input id="email" type="email" required value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                className="h-11 bg-white" data-testid="login-email" />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="password">Password</Label>
                            <PasswordInput id="password" required value={password}
                                onChange={(e) => setPassword(e.target.value)} testId="login-password" />
                        </div>
                        <Button type="submit" disabled={loading}
                            className="w-full h-11 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full"
                            data-testid="login-submit">
                            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : "Sign in"}
                        </Button>
                    </form>
                    <p className="mt-6 text-sm text-brand-ink2">
                        New here?{" "}
                        <Link to="/register" className="text-brand-sand font-medium hover:underline" data-testid="to-register">
                            Create an account
                        </Link>
                    </p>
                </div>
            </div>
        </div>
    );
}
