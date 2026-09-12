import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, formatApiErrorDetail } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { BookHeart, Loader2 } from "lucide-react";
import { toast } from "sonner";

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
            toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not register.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen grid lg:grid-cols-2">
            <div className="flex items-center justify-center p-8 bg-brand-bg order-2 lg:order-1">
                <div className="w-full max-w-sm animate-fade-up">
                    <Link to="/" className="flex items-center gap-2.5 mb-10">
                        <BookHeart className="w-7 h-7 text-brand-sand" strokeWidth={1.75} />
                        <span className="font-serif text-2xl font-medium">Living Pages</span>
                    </Link>
                    <h1 className="font-serif text-4xl font-medium text-brand-ink">Create your account</h1>
                    <p className="text-brand-ink2 mt-2">Begin crafting faith-filled keepsakes.</p>

                    <form onSubmit={submit} className="mt-8 space-y-5" data-testid="register-form">
                        <div className="space-y-2">
                            <Label htmlFor="name">Name</Label>
                            <Input id="name" required value={name}
                                onChange={(e) => setName(e.target.value)}
                                className="h-11 bg-white" data-testid="register-name" />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="email">Email</Label>
                            <Input id="email" type="email" required value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                className="h-11 bg-white" data-testid="register-email" />
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="password">Password</Label>
                            <Input id="password" type="password" required minLength={6} value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                className="h-11 bg-white" data-testid="register-password" />
                        </div>
                        <Button type="submit" disabled={loading}
                            className="w-full h-11 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full"
                            data-testid="register-submit">
                            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : "Create account"}
                        </Button>
                    </form>
                    <p className="mt-6 text-sm text-brand-ink2">
                        Already have an account?{" "}
                        <Link to="/login" className="text-brand-sand font-medium hover:underline" data-testid="to-login">
                            Sign in
                        </Link>
                    </p>
                </div>
            </div>

            <div className="hidden lg:block relative overflow-hidden order-1 lg:order-2">
                <img
                    src="https://images.unsplash.com/photo-1751732347211-212f03325203?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA1NjZ8MHwxfHNlYXJjaHwzfHx3YXRlcmNvbG9yJTIwbGFuZHNjYXBlJTIwaWxsdXN0cmF0aW9ufGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85"
                    alt="Watercolor landscape"
                    className="absolute inset-0 w-full h-full object-cover"
                />
                <div className="absolute inset-0 bg-brand-sageDark/30" />
            </div>
        </div>
    );
}
