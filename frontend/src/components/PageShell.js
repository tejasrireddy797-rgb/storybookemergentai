import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import CookieBanner from "@/components/CookieBanner";

export default function PageShell({ eyebrow, title, intro, children, wide = false, testId = "page" }) {
    return (
        <div className="min-h-screen bg-brand-bg text-brand-ink flex flex-col" data-testid={testId}>
            <Navbar />
            <main className={`flex-1 w-full mx-auto px-6 py-14 ${wide ? "max-w-6xl" : "max-w-3xl"}`}>
                <motion.header initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
                    {eyebrow && <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">{eyebrow}</p>}
                    <h1 className="font-serif text-4xl sm:text-5xl lg:text-6xl font-medium tracking-tight leading-[1.05]">{title}</h1>
                    {intro && <p className="mt-5 text-base md:text-lg text-brand-ink2 leading-relaxed max-w-2xl">{intro}</p>}
                </motion.header>
                <div className="mt-10">{children}</div>
            </main>
            <Footer />
            <CookieBanner />
        </div>
    );
}
