import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import PageShell from "@/components/PageShell";
import api from "@/lib/api";
import { money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Check, Sparkles } from "lucide-react";

export default function Pricing() {
    const [pricing, setPricing] = useState(null);
    useEffect(() => {
        api.get("/pricing").then(({ data }) => setPricing(data)).catch(() => setPricing({ tiers: [], addons: [] }));
    }, []);

    return (
        <PageShell wide eyebrow="Simple, honest pricing" title="Preview free. Printed books start here."
            intro="Every storybook can be read in full on screen before you buy. When you love it, unlock the printable files and order a printed keepsake book."
            testId="pricing-page">
            <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-5" data-testid="pricing-tiers">
                {(pricing?.tiers || []).map((t, i) => (
                    <motion.div key={t.id} initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}
                        data-testid={`pricing-tier-${t.id}`}
                        className={`relative rounded-2xl p-7 border flex flex-col ${
                            t.popular ? "bg-brand-sageDark text-white border-brand-sageDark" : "bg-white border-black/5 soft-shadow"
                        }`}>
                        {t.popular && (
                            <span className="absolute -top-3 left-6 bg-brand-gold text-brand-ink text-[11px] font-semibold tracking-[0.15em] uppercase px-3 py-1 rounded-full">
                                Most loved
                            </span>
                        )}
                        <p className={`text-xs tracking-[0.25em] uppercase font-medium ${t.popular ? "text-brand-sageLight" : "text-brand-sage"}`}>{t.pages} pages</p>
                        <h2 className="font-serif text-3xl font-medium mt-2">{t.name}</h2>
                        <p className={`text-sm mt-1 ${t.popular ? "text-white/75" : "text-brand-ink2"}`}>{t.tagline}</p>
                        <p className={`text-xs uppercase tracking-[0.2em] mt-6 ${t.popular ? "text-brand-sageLight" : "text-brand-ink2"}`}>Printed keepsake</p>
                        <p className="font-serif text-5xl font-medium mt-1" data-testid={`price-${t.id}`}>{money(t.print_price ?? t.price)}</p>
                        <p className={`text-sm mt-2 ${t.popular ? "text-white/75" : "text-brand-ink2"}`}>
                            Unlock digital files first for {money(t.download_price ?? t.price)}
                        </p>
                        <ul className="mt-6 space-y-2.5 flex-1">
                            {t.features.map((f) => (
                                <li key={f} className={`flex items-start gap-2 text-sm ${t.popular ? "text-white/85" : "text-brand-ink2"}`}>
                                    <Check className={`w-4 h-4 mt-0.5 shrink-0 ${t.popular ? "text-brand-gold" : "text-brand-sage"}`} /> {f}
                                </li>
                            ))}
                        </ul>
                        <Link to={`/create?pages=${t.pages}`} className="mt-8">
                            <Button className={`w-full h-11 rounded-full ${t.popular ? "bg-brand-gold text-brand-ink hover:bg-brand-gold/90" : "bg-brand-sand hover:bg-brand-sandDark text-white"}`}
                                data-testid={`choose-${t.id}`}>
                                Create & preview free
                            </Button>
                        </Link>
                    </motion.div>
                ))}
            </div>

            <section className="mt-16 grid md:grid-cols-[1fr_1.2fr] gap-8 items-start">
                <div>
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Add-ons</p>
                    <h2 className="font-serif text-3xl md:text-4xl font-medium tracking-tight">Make it even more personal</h2>
                    <p className="text-sm text-brand-ink2 mt-3">
                        Printed copy pricing is per book. Shipping starts at {money(pricing?.print_shipping_price || 0)} and is confirmed during print ordering.
                    </p>
                </div>
                <div className="space-y-4" data-testid="pricing-addons">
                    {(pricing?.addons || []).map((a) => (
                        <div key={a.id} className="flex items-start justify-between gap-6 bg-white rounded-2xl border border-black/5 soft-shadow p-6" data-testid={`addon-${a.id}`}>
                            <div className="flex gap-3">
                                <Sparkles className="w-5 h-5 text-brand-gold mt-1 shrink-0" />
                                <div>
                                    <h3 className="font-serif text-2xl font-medium">{a.name}</h3>
                                    <p className="text-sm text-brand-ink2 mt-1">{a.description}</p>
                                </div>
                            </div>
                            <span className="font-serif text-2xl whitespace-nowrap">+{money(a.price)}</span>
                        </div>
                    ))}
                    <p className="text-sm text-brand-ink2 px-1">Voice narration and animated video editions are coming soon.</p>
                </div>
            </section>

            <section className="mt-16 rounded-3xl bg-brand-bgAlt border border-black/5 p-8 md:p-12 grid md:grid-cols-3 gap-8">
                {[
                    ["Free full preview", "Read every page and see every illustration before you decide."],
                    ["Printable files unlocked", "Get a printable PDF plus a ZIP of every image the moment payment clears."],
                    ["Printed copies available", "Place a print order from your download page once your storybook is unlocked."],
                ].map(([h, d]) => (
                    <div key={h}>
                        <h3 className="font-serif text-2xl font-medium">{h}</h3>
                        <p className="text-sm text-brand-ink2 mt-2 leading-relaxed">{d}</p>
                    </div>
                ))}
            </section>
        </PageShell>
    );
}
