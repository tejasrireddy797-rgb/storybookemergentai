import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { BookHeart, LogOut } from "lucide-react";

export default function Navbar() {
    const { user, logout } = useAuth();
    const navigate = useNavigate();

    return (
        <header className="glass-nav sticky top-0 z-50">
            <nav className="max-w-6xl mx-auto px-6 h-[70px] flex items-center justify-between">
                <Link to="/" className="flex items-center gap-2.5 group" data-testid="brand-logo">
                    <BookHeart className="w-6 h-6 text-brand-sand transition-transform group-hover:-translate-y-0.5" strokeWidth={1.75} />
                    <span className="font-serif text-2xl font-medium text-brand-ink tracking-tight">
                        Living Pages
                    </span>
                </Link>

                <div className="flex items-center gap-2 sm:gap-4">
                    {user ? (
                        <>
                            <Link
                                to="/dashboard"
                                className="hidden sm:inline text-sm font-medium text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-library"
                            >
                                My Storybooks
                            </Link>
                            <Button
                                onClick={() => navigate("/create")}
                                className="bg-brand-sand hover:bg-brand-sandDark text-white rounded-full px-5"
                                data-testid="nav-create"
                            >
                                Create a Story
                            </Button>
                            <button
                                onClick={logout}
                                className="p-2 text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-logout"
                                title="Sign out"
                            >
                                <LogOut className="w-5 h-5" />
                            </button>
                        </>
                    ) : (
                        <>
                            <Link
                                to="/login"
                                className="text-sm font-medium text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-login"
                            >
                                Sign in
                            </Link>
                            <Button
                                onClick={() => navigate("/register")}
                                className="bg-brand-sand hover:bg-brand-sandDark text-white rounded-full px-5"
                                data-testid="nav-register"
                            >
                                Get Started
                            </Button>
                        </>
                    )}
                </div>
            </nav>
        </header>
    );
}
