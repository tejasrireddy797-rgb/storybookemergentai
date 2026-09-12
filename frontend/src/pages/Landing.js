import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import CookieBanner from "@/components/CookieBanner";
import { Button } from "@/components/ui/button";
import { HERO_OCCASIONS, PAGE_TIERS, money } from "@/lib/options";
import { Heart, ShieldCheck, Sparkles, BookOpen, Feather, Church, Download, ArrowRight } from "lucide-react";

const fadeUp = {
    hidden: { opacity: 0, y: 24 },
    show: (i = 0) => ({ opacity: 1, y: 0, transition: { duration: 0.6, delay: i * 0.08 } }),
};

export default function Landing() {
    return (
        <div className="min-h-screen bg-brand-bg text-brand-ink">
            <Navbar />

            {/* Hero */}
            <section className="relative max-w-6xl mx-auto px-6 pt-16 pb-24">
                <div className="grid lg:grid-cols-2 gap-12 items-center">
                    <div>
                        <motion.p
                            variants={fadeUp} initial="hidden" animate="show"
                            className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-5"
                        >
                            Faith-filled personalized storybooks
                        </motion.p>
                        <motion.h1
                            variants={fadeUp} initial="hidden" animate="show" custom={1}
                            className="font-serif text-4xl sm:text-5xl lg:text-6xl font-medium leading-[1.05] tracking-tight"
                        >
                            Stories that celebrate faith, family, and God's goodness.
                        </motion.h1>
                        <motion.p
                            variants={fadeUp} initial="hidden" animate="show" custom={2}
                            className="mt-6 text-lg text-brand-ink2 leading-relaxed max-w-lg"
                        >
                            Create a personalized, wholesome Christian storybook — with original
                            illustrations — as a heartfelt keepsake for the ones you love.
                        </motion.p>
                        <motion.div
                            variants={fadeUp} initial="hidden" animate="show" custom={3}
                            className="mt-9 flex flex-wrap gap-3"
                        >
                            <Link to="/register">
                                <Button className="h-12 px-8 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full text-base" data-testid="hero-start">
                                    Create a Storybook
                                </Button>
                            </Link>
                            <Link to="/login">
                                <Button variant="outline" className="h-12 px-8 rounded-full border-brand-sandDark/30 text-brand-ink hover:bg-brand-bgAlt text-base" data-testid="hero-signin">
                                    Sign in
                                </Button>
                            </Link>
                        </motion.div>
                        <motion.div
                            variants={fadeUp} initial="hidden" animate="show" custom={4}
                            className="mt-8 flex items-center gap-2 text-sm text-brand-ink2"
                        >
                            <ShieldCheck className="w-4 h-4 text-brand-sage" />
                            Every story is checked against our Christian content promise.
                        </motion.div>
                    </div>

                    <motion.div
                        initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }}
                        transition={{ duration: 0.7, delay: 0.2 }}
                        className="relative"
                    >
                        <div className="rounded-[2rem] overflow-hidden soft-shadow border border-black/5 rotate-1">
                            <img
                                src="https://images.unsplash.com/photo-1758687126981-417a59c589a9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA3MDR8MHwxfHNlYXJjaHwzfHxmYW1pbHklMjByZWFkaW5nJTIwYm9vayUyMHRvZ2V0aGVyfGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85"
                                alt="Family reading a storybook together"
                                className="w-full h-[460px] object-cover"
                            />
                        </div>
                        <div className="absolute -bottom-6 -left-6 bg-white rounded-2xl p-5 soft-shadow border border-black/5 max-w-[220px] -rotate-2">
                            <Feather className="w-5 h-5 text-brand-gold mb-2" />
                            <p className="font-serif text-lg leading-snug">"May God bless you always."</p>
                        </div>
                    </motion.div>
                </div>
            </section>

            {/* Occasions */}
            <section className="max-w-6xl mx-auto px-6 py-20 border-t border-black/5">
                <div className="max-w-xl mb-12">
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">For every occasion</p>
                    <h2 className="font-serif text-4xl font-medium tracking-tight">A story for the moments that matter</h2>
                </div>
                <div className="grid md:grid-cols-3 gap-6">
                    {HERO_OCCASIONS.map((o, i) => (
                        <motion.div
                            key={o.title}
                            initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }}
                            viewport={{ once: true }} transition={{ duration: 0.5, delay: i * 0.1 }}
                            className="group rounded-2xl overflow-hidden border border-black/5 bg-white soft-shadow"
                        >
                            <div className="h-52 overflow-hidden">
                                <img src={o.url} alt={o.title}
                                    className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105" />
                            </div>
                            <div className="p-6">
                                <h3 className="font-serif text-2xl font-medium">{o.title}</h3>
                                <p className="mt-2 text-brand-ink2 leading-relaxed">{o.desc}</p>
                            </div>
                        </motion.div>
                    ))}
                </div>
                <Link to="/occasions" className="inline-flex items-center gap-2 mt-8 text-sm font-medium text-brand-sage hover:text-brand-sageDark" data-testid="landing-all-occasions">
                    Browse all 28 occasions <ArrowRight className="w-4 h-4" />
                </Link>
            </section>

            {/* How it works */}
            <section className="bg-brand-bgAlt border-y border-black/5">
                <div className="max-w-6xl mx-auto px-6 py-20">
                    <div className="max-w-xl mb-12">
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Simple & prayerful</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight">How it works</h2>
                    </div>
                    <div className="grid md:grid-cols-4 gap-8">
                        {[
                            { icon: BookOpen, t: "Choose the occasion", d: "Pick an occasion, Christian tradition, and the values you want to celebrate." },
                            { icon: Sparkles, t: "We craft the story", d: "A wholesome, faith-centered story is written and illustrated page by page." },
                            { icon: Heart, t: "Preview for free", d: "Read every page and see every illustration before you decide." },
                            { icon: Download, t: "Unlock & download", d: "Pay once for a print-ready PDF and every illustration — yours forever." },
                        ].map((s, i) => (
                            <div key={s.t} className="relative pl-4">
                                <div className="absolute left-0 top-1 h-full w-px bg-brand-sandLight" />
                                <s.icon className="w-7 h-7 text-brand-sand mb-4" strokeWidth={1.5} />
                                <span className="font-serif text-5xl text-brand-sandLight absolute right-0 top-0 select-none">{i + 1}</span>
                                <h3 className="font-serif text-2xl font-medium">{s.t}</h3>
                                <p className="mt-2 text-brand-ink2 leading-relaxed">{s.d}</p>
                            </div>
                        ))}
                    </div>
                </div>
            </section>

            {/* Pricing teaser */}
            <section className="max-w-6xl mx-auto px-6 py-20">
                <div className="flex flex-wrap items-end justify-between gap-4 mb-10">
                    <div className="max-w-xl">
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Honest pricing</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight">Preview free. Pay only to download.</h2>
                    </div>
                    <Link to="/pricing" className="text-sm font-medium text-brand-sage hover:text-brand-sageDark inline-flex items-center gap-2" data-testid="landing-pricing-link">
                        See full pricing <ArrowRight className="w-4 h-4" />
                    </Link>
                </div>
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4" data-testid="landing-pricing">
                    {PAGE_TIERS.map((t) => (
                        <Link key={t.pages} to={`/create?pages=${t.pages}`}
                            className={`rounded-2xl p-6 border transition-transform hover:-translate-y-1 ${t.popular ? "bg-brand-sageDark text-white border-brand-sageDark" : "bg-white border-black/5 soft-shadow"}`}>
                            <p className={`text-xs tracking-[0.2em] uppercase font-medium ${t.popular ? "text-brand-sageLight" : "text-brand-sage"}`}>{t.pages} pages</p>
                            <p className="font-serif text-2xl font-medium mt-1">{t.name}</p>
                            <p className="font-serif text-4xl mt-4">{money(t.price)}</p>
                        </Link>
                    ))}
                </div>
            </section>

            {/* Content promise */}
            <section className="max-w-4xl mx-auto px-6 py-24 text-center border-t border-black/5">
                <Church className="w-8 h-8 text-brand-sage mx-auto mb-6" strokeWidth={1.5} />
                <h2 className="font-serif text-3xl sm:text-4xl font-medium tracking-tight leading-snug">
                    Our content promise
                </h2>
                <p className="mt-6 text-lg text-brand-ink2 leading-relaxed">
                    We create only wholesome, faith-centered stories that celebrate Christian values,
                    family, love, kindness, and hope. We never generate vulgar, hateful, violent, or
                    otherwise inappropriate content — and we never invent Bible quotations. When you'd
                    like a verse included, you supply the exact text you cherish.
                </p>
                <Link to="/register">
                    <Button className="mt-10 h-12 px-8 bg-brand-sage hover:bg-brand-sageDark text-white rounded-full text-base" data-testid="promise-cta">
                        Begin your storybook
                    </Button>
                </Link>
            </section>

            <Footer />
            <CookieBanner />
        </div>
    );
}
