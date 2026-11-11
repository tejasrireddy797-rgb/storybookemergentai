import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import PageShell from "@/components/PageShell";
import { OCCASION_DETAILS, OCCASION_GROUPS } from "@/lib/options";
import { ArrowRight } from "lucide-react";

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

export default function Occasions() {
    return (
        <PageShell wide eyebrow="For every season of life" title="Occasions worth a story"
            intro="Choose the moment you're celebrating and we'll shape a wholesome, personalized story around it — with the names and details you share."
            testId="occasions-page">
            <div className="space-y-16">
                {OCCASION_GROUPS.map((group) => (
                    <section key={group} data-testid={`occasion-group-${slug(group)}`}>
                        <div className="flex items-baseline gap-4 mb-6">
                            <h2 className="font-serif text-2xl md:text-3xl font-medium">{group}</h2>
                            <div className="flex-1 h-px bg-brand-sandLight" />
                        </div>
                        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
                            {OCCASION_DETAILS.filter((o) => o.group === group).map((o, i) => (
                                <motion.div key={o.title} initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }}
                                    viewport={{ once: true }} transition={{ duration: 0.4, delay: i * 0.05 }}>
                                    <Link to={`/create?occasion=${encodeURIComponent(o.title)}`}
                                        data-testid={`occasion-card-${slug(o.title)}`}
                                        className="group block h-full bg-white rounded-2xl border border-black/5 soft-shadow overflow-hidden transition-transform duration-200 hover:-translate-y-1">
                                        <div className="h-44 overflow-hidden bg-brand-sandLight">
                                            <img src={o.image} alt={o.title} loading="lazy"
                                                className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105" />
                                        </div>
                                        <div className="p-6">
                                            <h3 className="font-serif text-2xl font-medium leading-snug">{o.title}</h3>
                                            <p className="mt-2 text-sm text-brand-ink2 leading-relaxed">{o.desc}</p>
                                            <span className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-brand-sage">
                                                Create this story <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
                                            </span>
                                        </div>
                                    </Link>
                                </motion.div>
                            ))}
                        </div>
                    </section>
                ))}
            </div>
        </PageShell>
    );
}
