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

export default function Register() {
    const { register } = useAuth();
    const navigate = useNavigate();
    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [loading, setLoading] = useState(false);

    const submit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            await register(name, email, password);
            toast.success("Your account is ready.");
            navigate("/create");
        } catch (err) {
            toast.error(formatApiErrorDetail(err) || "Could not register.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen grid grid-cols-1 lg:grid-cols-2 bg-brand-bg">
            {/* Left: form */}
            <div className="flex flex-col justify-center px-8 sm:px-16 lg:px-24 py-12 w-full max-w-2xl mx-auto order-2 lg:order-1">
                <div className="w-full max-w-md animate-fade-up">
                    <Link to="/" className="inline-flex items-center gap-2.5 mb-12" data-testid="register-home-link">
                        <BookHeart className="w-7 h-7 text-brand-sageDark" strokeWidth={1.75} />
                        <span className="font-serif text-3xl font-medium text-brand-ink">Stories We Wrote</span>
                    </Link>

                    <h1 className="font-serif text-4xl sm:text-5xl font-medium text-brand-ink">Create your account</h1>
                    <p className="text-brand-ink2 mt-3 text-base">
                        Begin crafting faith-filled keepsakes.
                    </p>

                    <form onSubmit={submit} className="mt-10 space-y-6" data-testid="register-form">
                        <div className="space-y-2">
                            <Label htmlFor="name" className="text-brand-ink">Name</Label>
                            <Input
                                id="name" required value={name}
                                onChange={(e) => setName(e.target.value)}
                                placeholder="Your name"
                                className="h-12 bg-white/70 border-brand-sand text-brand-ink placeholder:text-brand-ink2/60 focus-visible:ring-2 focus-visible:ring-brand-sageDark focus-visible:border-brand-sageDark transition-colors"
                                data-testid="register-name"
                            />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="email" className="text-brand-ink">Email</Label>
                            <Input
                                id="email" type="email" required value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                placeholder="you@example.com"
                                className="h-12 bg-white/70 border-brand-sand text-brand-ink placeholder:text-brand-ink2/60 focus-visible:ring-2 focus-visible:ring-brand-sageDark focus-visible:border-brand-sageDark transition-colors"
                                data-testid="register-email"
                            />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="password" className="text-brand-ink">Password</Label>
                            <PasswordInput
                                id="password" required minLength={8} value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                testId="register-password"
                                className="h-12 bg-white/70 border-brand-sand text-brand-ink focus-visible:ring-2 focus-visible:ring-brand-sageDark focus-visible:border-brand-sageDark transition-colors"
                            />
                        </div>
                        <Button
                            type="submit" disabled={loading}
                            className="w-full h-12 rounded-full bg-brand-sageDark text-brand-bg hover:bg-brand-sageDark/90 hover:-translate-y-0.5 hover:shadow-lg transition-[background-color,transform,box-shadow] duration-200"
                            data-testid="register-submit"
                        >
                            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : "Create account"}
                        </Button>
                    </form>

                    <p className="mt-8 text-sm text-brand-ink2">
                        Already have an account?{" "}
                        <Link to="/login" className="text-brand-sageDark font-medium hover:text-brand-ink transition-colors" data-testid="to-login">
                            Sign in
                        </Link>
                    </p>
                </div>
            </div>

            {/* Right: storybook illustration in an arched window frame */}
            <div className="hidden lg:flex flex-col justify-center p-12 relative order-1 lg:order-2">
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
        </div>
    );
}
