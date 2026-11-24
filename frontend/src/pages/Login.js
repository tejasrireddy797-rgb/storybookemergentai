import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, formatApiErrorDetail } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import PasswordInput from "@/components/PasswordInput";
import { Label } from "@/components/ui/label";
import { BookHeart, Loader2 } from "lucide-react";
import { toast } from "sonner";

const GRAIN =
    "data:image/svg+xml," +
    encodeURIComponent(
        `<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><filter id="n"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2"/></filter><rect width="120" height="120" filter="url(#n)" opacity="0.5"/></svg>`
    );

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
            toast.error(formatApiErrorDetail(err) || "Could not sign in.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen grid grid-cols-1 lg:grid-cols-2 bg-brand-bg">
            {/* Left: storybook illustration in an arched window frame */}
            <div className="hidden lg:flex flex-col justify-center p-12 relative">
                <div
                    className="pointer-events-none absolute inset-0 opacity-5 mix-blend-multiply"
                    style={{ backgroundImage: `url("${GRAIN}")` }}
                />
                <div className="relative w-full max-h-[86vh] rounded-t-full rounded-b-3xl overflow-hidden shadow-2xl shadow-brand-ink/10 border border-brand-sand/40">
                    <img
                        src="/auth-illustration.jpg"
                        alt="A glowing storybook lifting castles and paper boats into a starry night sky"
                        className="w-full h-full object-cover auth-illustration-breathe"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-brand-ink/25 via-transparent to-transparent" />
                    <div className="absolute bottom-8 left-0 right-0 text-center px-10">
                        <p className="font-serif text-2xl text-white/95 italic drop-shadow">
                            "Start children off on the way they should go."
                        </p>
                    </div>
                </div>
            </div>

            {/* Right: form */}
            <div className="flex flex-col justify-center px-8 sm:px-16 lg:px-24 py-12 w-full max-w-2xl mx-auto">
                <div className="w-full max-w-md animate-fade-up">
                    <Link to="/" className="inline-flex items-center gap-2.5 mb-12" data-testid="login-home-link">
                        <BookHeart className="w-7 h-7 text-brand-sageDark" strokeWidth={1.75} />
                        <span className="font-serif text-3xl font-medium text-brand-ink">Stories We Wrote</span>
                    </Link>

                    <h1 className="font-serif text-4xl sm:text-5xl font-medium text-brand-ink">Welcome back</h1>
                    <p className="text-brand-ink2 mt-3 text-base">
                        Sign in to continue your storybooks.
                    </p>

                    <form onSubmit={submit} className="mt-10 space-y-6" data-testid="login-form">
                        <div className="space-y-2">
                            <Label htmlFor="email" className="text-brand-ink">Email</Label>
                            <Input
                                id="email" type="email" required value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                placeholder="you@example.com"
                                className="h-12 bg-white/70 border-brand-sand text-brand-ink placeholder:text-brand-ink2/60 focus-visible:ring-2 focus-visible:ring-brand-sageDark focus-visible:border-brand-sageDark transition-colors"
                                data-testid="login-email"
                            />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="password" className="text-brand-ink">Password</Label>
                            <PasswordInput
                                id="password" required value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                testId="login-password"
                                className="h-12 bg-white/70 border-brand-sand text-brand-ink focus-visible:ring-2 focus-visible:ring-brand-sageDark focus-visible:border-brand-sageDark transition-colors"
                            />
                        </div>
                        <Button
                            type="submit" disabled={loading}
                            className="w-full h-12 rounded-full bg-brand-sageDark text-brand-bg hover:bg-brand-sageDark/90 hover:-translate-y-0.5 hover:shadow-lg transition-[background-color,transform,box-shadow] duration-200"
                            data-testid="login-submit"
                        >
                            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : "Sign in"}
                        </Button>
                    </form>

                    <p className="mt-8 text-sm text-brand-ink2">
                        New here?{" "}
                        <Link to="/register" className="text-brand-sageDark font-medium hover:text-brand-ink transition-colors" data-testid="to-register">
                            Create an account
                        </Link>
                    </p>
                </div>
            </div>
        </div>
    );
}
