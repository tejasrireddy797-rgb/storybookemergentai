import { Link } from "react-router-dom";
import { BookHeart } from "lucide-react";

const COLS = [
    {
        title: "Create",
        links: [
            ["Occasions", "/occasions"],
            ["Create Your Book", "/create"],
            ["Pricing", "/pricing"],
            ["My Orders", "/orders"],
        ],
    },
    {
        title: "Company",
        links: [
            ["About", "/about"],
            ["Contact", "/contact"],
            ["AI Disclosure", "/ai-disclosure"],
        ],
    },
    {
        title: "Legal",
        links: [
            ["Privacy Policy", "/privacy"],
            ["Terms of Service", "/terms"],
            ["Refund Policy", "/refund-policy"],
            ["Copyright Policy", "/copyright"],
            ["Cookie Policy", "/cookie-policy"],
            ["Photo Upload Policy", "/photo-policy"],
        ],
    },
];

export default function Footer() {
    return (
        <footer className="border-t border-black/5 bg-brand-bgAlt/60" data-testid="site-footer">
            <div className="max-w-6xl mx-auto px-6 py-14 grid gap-10 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
                <div>
                    <Link to="/" className="flex items-center gap-2" data-testid="footer-brand">
                        <BookHeart className="w-5 h-5 text-brand-sand" strokeWidth={1.75} />
                        <span className="font-serif text-2xl font-medium text-brand-ink">Stories We Wrote</span>
                    </Link>
                    <p className="mt-3 text-sm text-brand-ink2 leading-relaxed max-w-xs">
                        Where faith and memories become stories. Wholesome, personalized Christian
                        storybooks for the people you cherish.
                    </p>
                </div>
                {COLS.map((c) => (
                    <div key={c.title}>
                        <p className="text-xs tracking-[0.25em] uppercase text-brand-sage font-medium mb-4">{c.title}</p>
                        <ul className="space-y-2.5">
                            {c.links.map(([label, to]) => (
                                <li key={to}>
                                    <Link to={to} className="text-sm text-brand-ink2 hover:text-brand-ink transition-colors"
                                        data-testid={`footer-link-${to.replace("/", "")}`}>
                                        {label}
                                    </Link>
                                </li>
                            ))}
                        </ul>
                    </div>
                ))}
            </div>
            <div className="border-t border-black/5 py-5 text-center text-xs text-brand-ink2">
                © {new Date().getFullYear()} Stories We Wrote. Stories created with AI assistance and reviewed against our Christian content promise.
            </div>
        </footer>
    );
}
