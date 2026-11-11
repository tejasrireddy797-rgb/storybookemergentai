import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { BookHeart, LogOut, Menu, X } from "lucide-react";

const LINKS = [
    ["Home", "/"],
    ["Occasions", "/occasions"],
    ["Pricing", "/pricing"],
    ["About", "/about"],
    ["Contact", "/contact"],
];

export default function Navbar() {
    const { user, logout } = useAuth();
    const navigate = useNavigate();
    const [open, setOpen] = useState(false);

    const navClass = ({ isActive }) =>
        `text-sm font-medium transition-colors ${isActive ? "text-brand-ink" : "text-brand-ink2 hover:text-brand-ink"}`;

    return (
        <header className="glass-nav sticky top-0 z-50">
            <nav className="max-w-6xl mx-auto px-6 h-[70px] flex items-center justify-between">
                <Link to="/" className="flex items-center gap-2.5 group" data-testid="brand-logo">
                    <BookHeart className="w-6 h-6 text-brand-sand transition-transform group-hover:-translate-y-0.5" strokeWidth={1.75} />
                    <span className="font-serif text-2xl font-medium text-brand-ink tracking-tight whitespace-nowrap">Stories We Wrote</span>
                </Link>

                <div className="hidden lg:flex items-center gap-7">
                    {user?.role !== "admin" && LINKS.map(([label, to]) => (
                        <NavLink key={to} to={to} end={to === "/"} className={navClass}
                            data-testid={`nav-${label.toLowerCase()}`}>
                            {label}
                        </NavLink>
                    ))}
                </div>

                <div className="flex items-center gap-2 sm:gap-4">
                    {user?.role === "admin" ? (
                        <>
                            <Link to="/admin" className="text-sm font-medium text-brand-gold hover:text-brand-sandDark transition-colors" data-testid="nav-admin">
                                Admin
                            </Link>
                            <button onClick={logout} className="p-2 text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-logout" title="Sign out">
                                <LogOut className="w-5 h-5" />
                            </button>
                        </>
                    ) : user ? (
                        <>
                            <Link to="/dashboard" className="hidden sm:inline text-sm font-medium text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-library">
                                My Storybooks
                            </Link>
                            <Link to="/orders" className="hidden lg:inline text-sm font-medium text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-orders">
                                My Orders
                            </Link>
                            {user.role === "admin" && (
                                <Link to="/admin" className="hidden sm:inline text-sm font-medium text-brand-gold hover:text-brand-sandDark transition-colors" data-testid="nav-admin">
                                    Admin
                                </Link>
                            )}
                            <Button onClick={() => navigate("/create")}
                                className="bg-brand-sand hover:bg-brand-sandDark text-white rounded-full px-5" data-testid="nav-create">
                                Create a Story
                            </Button>
                            <button onClick={logout} className="p-2 text-brand-ink2 hover:text-brand-ink transition-colors"
                                data-testid="nav-logout" title="Sign out">
                                <LogOut className="w-5 h-5" />
                            </button>
                        </>
                    ) : (
                        <>
                            <Link to="/login" className="hidden sm:inline text-sm font-medium text-brand-ink2 hover:text-brand-ink transition-colors whitespace-nowrap" data-testid="nav-login">
                                Sign in
                            </Link>
                            <Button onClick={() => navigate("/register")}
                                className="bg-brand-sand hover:bg-brand-sandDark text-white rounded-full px-4 sm:px-5 whitespace-nowrap" data-testid="nav-register">
                                Get Started
                            </Button>
                        </>
                    )}
                    <button onClick={() => setOpen((o) => !o)} className="lg:hidden p-2 text-brand-ink2" data-testid="nav-menu-toggle" aria-label="Menu">
                        {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
                    </button>
                </div>
            </nav>
            {open && (
                <div className="lg:hidden border-t border-black/5 bg-brand-bg px-6 py-4 flex flex-col gap-3" data-testid="nav-mobile-menu">
                    {user?.role !== "admin" && LINKS.map(([label, to]) => (
                        <NavLink key={to} to={to} end={to === "/"} className={navClass} onClick={() => setOpen(false)}>
                            {label}
                        </NavLink>
                    ))}
                    {user && user.role !== "admin" && (
                        <>
                            <Link to="/dashboard" className="text-sm font-medium text-brand-ink2" onClick={() => setOpen(false)}>My Storybooks</Link>
                            <Link to="/orders" className="text-sm font-medium text-brand-ink2" onClick={() => setOpen(false)}>My Orders</Link>
                        </>
                    )}
                </div>
            )}
        </header>
    );
}
