import { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";

export default function CookieBanner() {
    const [seen, setSeen] = useState(() => localStorage.getItem("lp_cookie_ok") === "1");
    if (seen) return null;
    const accept = () => {
        localStorage.setItem("lp_cookie_ok", "1");
        setSeen(true);
    };
    return (
        <div className="fixed bottom-4 left-4 right-4 sm:left-auto sm:max-w-md z-[70] bg-white rounded-2xl border border-black/5 soft-shadow p-5"
            data-testid="cookie-banner">
            <p className="text-sm text-brand-ink2 leading-relaxed">
                We use essential cookies to keep you signed in and remember your storybooks. Read our{" "}
                <Link to="/cookie-policy" className="underline text-brand-ink" data-testid="cookie-banner-link">Cookie Policy</Link>.
            </p>
            <Button onClick={accept} className="mt-4 h-10 rounded-full bg-brand-sage hover:bg-brand-sageDark text-white px-5"
                data-testid="cookie-accept">
                Got it
            </Button>
        </div>
    );
}
