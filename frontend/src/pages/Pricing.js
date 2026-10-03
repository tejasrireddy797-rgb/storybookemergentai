import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import PageShell from "@/components/PageShell";
import api from "@/lib/api";
import { STORYBOOK, money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Check } from "lucide-react";

export default function Pricing() {
    const [pricing, setPricing] = useState(null);
    useEffect(() => {
        api.get("/pricing").then(({ data }) => setPricing(data)).catch(() => setPricing(null));
    }, []);

    const fromApi = (pricing?.tiers || []).find((t) => t.id === STORYBOOK.id) || {};
    const book = { ...STORYBOOK, ...fromApi, features: fromApi.features?.length ? fromApi.features : STORYBOOK.features };
    const price = book.print_price ?? book.price;

    return (
        <PageShell wide eyebrow="Simple, honest pricing" title={`One ${STORYBOOK.name}. One price.`}
            intro="Preview one illustrated sample page and your covers free, and edit basic details before paying. After payment, review the completed 20-page storybook and approve it before printing. One printed copy includes standard shipping."
            testId="pricing-page">
            <div className="max-w-xl mx-auto" data-testid="pricing-tiers">
                <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }}
                    data-testid={`pricing-tier-${book.id}`}
                    className="relative rounded-2xl p-8 border flex flex-col bg-brand-sageDark text-white border-brand-sageDark">
                    <p className="text-xs tracking-[0.25em] uppercase font-medium text-brand-sageLight">{book.pages} printed pages + covers</p>
                    <h2 className="font-serif text-4xl font-medium mt-2">{book.name}</h2>
                    {book.tagline && <p className="text-sm mt-1 text-white/75">{book.tagline}</p>}
                    <p className="text-xs uppercase tracking-[0.2em] mt-6 text-brand-sageLight">Printed keepsake</p>
                    <p className="font-serif text-5xl font-medium mt-1" data-testid={`price-${book.id}`}>{money(price)}</p>
                    <p className="text-sm mt-2 text-white/75">Includes standard shipping</p>
                    <ul className="mt-6 space-y-2.5 flex-1">
                        {book.features.map((f) => (
                            <li key={f} className="flex items-start gap-2 text-sm text-white/85">
                                <Check className="w-4 h-4 mt-0.5 shrink-0 text-brand-gold" /> {f}
                            </li>
                        ))}
                    </ul>
                    <Link to="/create" className="mt-8">
                        <Button className="w-full h-11 rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90" data-testid={`choose-${book.id}`}>
                            Create & preview free, then Pay & Print
                        </Button>
                    </Link>
                </motion.div>
                <p className="text-sm text-brand-ink2 mt-4 text-center">Voice narration and animated video editions are coming soon.</p>
            </div>

            <section className="mt-16 rounded-3xl bg-brand-bgAlt border border-black/5 p-8 md:p-12 grid md:grid-cols-3 gap-8">
                {[
                    ["Free sample preview", "See one illustrated sample page and your covers. Edit basic details before paying; story text and illustrations cannot be regenerated."],
                    ["Pay & Print", "One payment covers one printed copy with standard shipping and generates the remaining illustrations. Review the completed book, approve it for print, then enter your delivery address."],
                    ["Track your order", "Check the progress of your printed storybook from your library."],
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
