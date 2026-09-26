import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import CookieBanner from "@/components/CookieBanner";
import { Button } from "@/components/ui/button";
import { HERO_OCCASIONS, PAGE_TIERS, money } from "@/lib/options";
import { Heart, ShieldCheck, Sparkles, BookOpen, Feather, Church, Download, ArrowRight, Cross, HandHeart, Lock, Trash2 } from "lucide-react";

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
                            Create a personalized, wholesome Christian storybook with beautiful
                            illustrations — then keep it as a printable download or order a printed keepsake for the people you love.
                        </motion.p>
                        <motion.div
                            variants={fadeUp} initial="hidden" animate="show" custom={3}
                            className="mt-9 flex flex-wrap gap-3"
                        >
                            <Link to="/register">
                                <Button className="h-12 px-8 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full text-base" data-testid="hero-start">
                                    Create Your Story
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
                        <div className="absolute -bottom-6 -left-6 bg-white rounded-2xl p-5 soft-shadow border border-black/5 max-w-[220px] -rotate-2 hidden sm:block">
                            <Feather className="w-5 h-5 text-brand-gold mb-2" />
                            <p className="font-serif text-lg leading-snug">Where faith and memories become stories.</p>
                        </div>
                        {/* Real generated sample */}
                        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.6 }}
                            className="absolute -bottom-10 -right-4 sm:-right-8 w-[250px] sm:w-[290px] bg-[#fffdf9] rounded-2xl soft-shadow border border-black/5 overflow-hidden rotate-2"
                            data-testid="hero-sample">
                            <div className="relative">
                                <img src="/samples/sample-illustration.jpg" alt="A real storybook page illustrated from a family photo" className="w-full h-40 sm:h-48 object-cover" />
                                <div className="absolute -bottom-5 left-4 flex items-center gap-1.5">
                                    <img src="/samples/sample-photo.jpg" alt="The real photo this page was painted from" className="w-12 h-12 rounded-full object-cover border-2 border-white soft-shadow" />
                                    <span className="bg-brand-gold text-brand-ink text-[10px] font-semibold tracking-wider uppercase px-2 py-0.5 rounded-full">Photo → Page</span>
                                </div>
                            </div>
                            <div className="px-4 pt-7 pb-4">
                                <p className="text-[10px] tracking-[0.25em] uppercase text-brand-sage font-medium">Real generated page</p>
                                <p className="mt-1 font-serif text-sm leading-relaxed text-brand-ink">Sarah lifted her eyes to the morning sky and whispered a quiet thank-you for another beautiful day…</p>
                            </div>
                        </motion.div>
                    </motion.div>
                </div>
            </section>

            {/* Occasions */}
            <section className="max-w-6xl mx-auto px-6 pt-24 pb-20 border-t border-black/5">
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
                    Explore all 28 occasions <ArrowRight className="w-4 h-4" />
                </Link>
            </section>

            {/* Made with faith at the heart */}
            <section className="bg-brand-sageDark text-white">
                <div className="max-w-6xl mx-auto px-6 py-20 grid lg:grid-cols-[1fr_1.4fr] gap-12 items-start" data-testid="faith-section">
                    <div>
                        <Cross className="w-7 h-7 text-brand-gold mb-5" strokeWidth={1.5} />
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sageLight font-medium mb-3">Made with faith at the heart</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight leading-tight">Every story is designed to celebrate faith, family, prayer, gratitude, love, hope, and God's goodness.</h2>
                        <p className="mt-5 text-white/75 leading-relaxed">Welcoming to Christians of every tradition — Catholic, Protestant, Orthodox, and more — with stories that are gentle, reverent, and true to the values you hold dear.</p>
                    </div>
                    <div className="grid sm:grid-cols-2 gap-5">
                        {[
                            [Heart, "Faith & Family", "Stories celebrating the people God has placed in our lives."],
                            [HandHeart, "Prayer & Blessings", "Personalized stories woven with prayers and meaningful blessings."],
                            [BookOpen, "Scripture & Hope", "Stories inspired by Christian teachings and the Scripture you provide."],
                            [Sparkles, "Life's Milestones", "Birthdays, baptisms, weddings, anniversaries, graduations, and more."],
                        ].map(([Icon, h, d]) => (
                            <div key={h} className="rounded-2xl bg-white/[0.06] border border-white/10 p-6 backdrop-blur-sm">
                                <Icon className="w-5 h-5 text-brand-gold mb-3" strokeWidth={1.5} />
                                <h3 className="font-serif text-2xl font-medium">{h}</h3>
                                <p className="mt-2 text-sm text-white/75 leading-relaxed">{d}</p>
                            </div>
                        ))}
                    </div>
                </div>
            </section>

            {/* A gift they'll remember */}
            <section className="max-w-6xl mx-auto px-6 py-20" data-testid="gift-section">
                <div className="max-w-xl mb-12">
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">For the people you love</p>
                    <h2 className="font-serif text-4xl font-medium tracking-tight">A gift they'll remember</h2>
                    <p className="mt-4 text-brand-ink2 leading-relaxed">Some gifts are opened once. Some become part of a family's story.</p>
                </div>
                <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
                    {[
                        ["For your child", "A birthday story they'll treasure.", "Birthday Blessing"],
                        ["For your spouse", "A story celebrating your journey together.", "Anniversary"],
                        ["For your parents", "A heartfelt tribute to the people who raised you.", "Friendship & Family Appreciation"],
                        ["For a new baby", "A story celebrating God's precious gift.", "Baby Shower & New Baby"],
                        ["For your church family", "A meaningful keepsake for special celebrations.", "Church Celebration"],
                    ].map(([h, d, occ], i) => (
                        <Link key={h} to={`/create?occasion=${encodeURIComponent(occ)}`}
                            className={`group rounded-2xl border border-black/5 p-6 transition-transform hover:-translate-y-1 ${i % 2 ? "bg-brand-bgAlt" : "bg-white soft-shadow"}`}>
                            <span className="font-serif text-4xl text-brand-sandLight select-none">{i + 1}</span>
                            <h3 className="font-serif text-2xl font-medium mt-2 leading-snug">{h}</h3>
                            <p className="mt-2 text-sm text-brand-ink2 leading-relaxed">{d}</p>
                            <span className="mt-4 inline-flex items-center gap-1 text-sm text-brand-sage font-medium">Start <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" /></span>
                        </Link>
                    ))}
                </div>
            </section>

            {/* Trust */}
            <section className="border-t border-black/5 bg-white">
                <div className="max-w-6xl mx-auto px-6 py-16 grid lg:grid-cols-[1fr_1fr] gap-10 items-center" data-testid="trust-section">
                    <div>
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Your memories stay yours</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight">Private, respectful, and faith-centered</h2>
                        <p className="mt-4 text-brand-ink2 leading-relaxed">The names, memories, and details you share are used only to create your story. We don't sell your information, and we never use your personal memories for advertising without your permission.</p>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                        {[
                            [Lock, "Private by default", "Your storybooks are visible only to you."],
                            [Heart, "Your memories belong to you", "You keep ownership of everything you share."],
                            [Trash2, "Delete anytime", "Remove any storybook from your library in one click."],
                            [Cross, "Faith-centered content", "Every story honors our Christian content promise."],
                        ].map(([Icon, h, d]) => (
                            <div key={h} className="bg-white rounded-2xl border border-black/5 p-5">
                                <Icon className="w-5 h-5 text-brand-sage mb-2" strokeWidth={1.5} />
                                <h3 className="font-medium">{h}</h3>
                                <p className="text-sm text-brand-ink2 mt-1 leading-relaxed">{d}</p>
                            </div>
                        ))}
                    </div>
                </div>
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
                            { icon: BookOpen, t: "Choose your occasion", d: "Birthday, baptism, wedding, anniversary, Christmas, and more." },
                            { icon: Heart, t: "Share your memories", d: "Add names, special moments, a prayer, or a message from your heart." },
                            { icon: Sparkles, t: "We create your story", d: "Your memories become a beautiful, faith-filled illustrated story." },
                            { icon: Download, t: "Preview, unlock & print", d: "Preview your creation, then unlock the printable files and order printed copies whenever you want one shipped." },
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
                        <h2 className="font-serif text-4xl font-medium tracking-tight">Preview free. Printed books from {money(PAGE_TIERS[0].printPrice)}.</h2>
                        <p className="mt-4 text-brand-ink2 leading-relaxed">
                            Choose your page count, unlock the storybook you love, then order printed keepsake copies from your account.
                        </p>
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
                            <p className="text-xs uppercase tracking-[0.2em] mt-4 opacity-80">Printed copy from</p>
                            <p className="font-serif text-4xl mt-4">{money(t.printPrice)}</p>
                            <p className={`text-sm mt-2 ${t.popular ? "text-white/75" : "text-brand-ink2"}`}>Digital unlock {money(t.price)}</p>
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
                    We create wholesome, faith-centered stories that celebrate Christian values, family,
                    love, kindness, hope, and the goodness of God. We do not create vulgar, hateful,
                    sexually explicit, violent, or otherwise inappropriate content. We never invent or
                    misrepresent Scripture — when a Bible verse is included, we use verified Scripture
                    text or the exact text provided by you.
                </p>
                <Link to="/register">
                    <Button className="mt-10 h-12 px-8 bg-brand-sage hover:bg-brand-sageDark text-white rounded-full text-base" data-testid="promise-cta">
                        Create Your Story
                    </Button>
                </Link>
            </section>

            <Footer />
            <CookieBanner />
        </div>
    );
}
