import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import CookieBanner from "@/components/CookieBanner";
import { Button } from "@/components/ui/button";
import { HERO_OCCASIONS, STORYBOOK } from "@/lib/options";
import ChapterMark from "@/components/ChapterMark";
import useStorybookPricing from "../lib/useStorybookPricing";
import { Heart, ShieldCheck, Sparkles, BookOpen, Feather, ArrowRight, HandHeart, Lock, Trash2 } from "lucide-react";

const fadeUp = {
    hidden: { opacity: 0, y: 24 },
    show: (i = 0) => ({ opacity: 1, y: 0, transition: { duration: 0.6, delay: i * 0.08 } }),
};

export default function Landing() {
    const { price, priceLabel } = useStorybookPricing();
    const paymentCopy = price === null ? "Current print pricing will be shown before checkout." : `Pay ${priceLabel} when ready to print.`;
    return (
        <div className="min-h-screen bg-brand-bg text-brand-ink">
            <Navbar />

            {/* Hero */}
            <section className="relative max-w-6xl mx-auto px-6 pt-16 pb-24">
                <div className="grid lg:grid-cols-2 gap-12 lg:gap-16 items-center">
                    <div className="min-w-0">
                        <motion.p
                            variants={fadeUp} initial="hidden" animate="show"
                            className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-5"
                        >
                            Personalized storybooks
                        </motion.p>
                        <motion.h1
                            variants={fadeUp} initial="hidden" animate="show" custom={1}
                            className="font-serif text-4xl sm:text-5xl lg:text-6xl font-medium leading-[1.05] tracking-tight"
                        >
                            Stories that celebrate family, love, and life’s special moments.
                        </motion.h1>
                        <motion.p
                            variants={fadeUp} initial="hidden" animate="show" custom={2}
                            className="mt-6 text-lg text-brand-ink2 leading-relaxed max-w-lg"
                        >
                            Create a personalized storybook with beautiful illustrations — then order
                            a printed keepsake for the people you love.
                        </motion.p>
                        <motion.div
                            variants={fadeUp} initial="hidden" animate="show" custom={3}
                            className="mt-9 flex items-center gap-2 text-sm text-brand-ink2"
                        >
                            <ShieldCheck className="w-4 h-4 text-brand-sage" />
                            Every story is checked against our content quality promise.
                        </motion.div>
                        <motion.div
                            variants={fadeUp} initial="hidden" animate="show" custom={4}
                            className="mt-7 flex flex-wrap items-center gap-3"
                        >
                            <Link to="/create?tradition=Christian">
                                <Button className="h-12 px-8 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full text-base" data-testid="hero-create-faith">
                                    Faith-Based Edition
                                </Button>
                            </Link>
                            <Link to="/create?tradition=Non-Christian">
                                <Button variant="outline" className="h-12 px-8 rounded-full text-base border-brand-sand text-brand-ink hover:bg-brand-sand/10" data-testid="hero-create-classic">
                                    Classic Family Edition
                                </Button>
                            </Link>
                            <Link to="/pricing">
                                <Button variant="ghost" className="h-12 px-6 text-base text-brand-ink2 hover:text-brand-ink" data-testid="hero-pricing">
                                    See pricing
                                </Button>
                            </Link>
                        </motion.div>
                    </div>

                    <motion.div
                        initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }}
                        transition={{ duration: 0.7, delay: 0.2 }}
                        className="relative isolate min-w-0 w-full max-w-xl mx-auto"
                        data-testid="hero-artwork"
                    >
                        <div className="relative z-0 rounded-[2rem] overflow-hidden soft-shadow border border-black/5">
                            <img
                                src="/hero-storybook.jpg"
                                alt="Watercolor storybook illustration of a family reading together on a sofa"
                                width="1024"
                                height="1024"
                                className="w-full h-auto aspect-square object-cover"
                            />
                        </div>
                        <div className="absolute top-6 -left-2 sm:-left-6 z-10 bg-white rounded-2xl p-4 soft-shadow border border-black/5 max-w-[150px] hidden sm:block animate-float-slow">
                            <Feather className="w-5 h-5 text-brand-gold mb-2" />
                            <p className="font-serif text-lg leading-snug">Where memories become stories.</p>
                        </div>
                        {/* Real generated sample */}
                        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.6 }}
                            className="relative z-20 mt-4 sm:-mt-10 ml-auto mr-4 w-full max-w-[290px] bg-[#fffdf9] rounded-2xl soft-shadow border border-black/5 overflow-hidden"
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
                        <ChapterMark />
                </div>
                <div className="grid md:grid-cols-3 gap-6">
                    {HERO_OCCASIONS.map((o, i) => (
                        <motion.div
                            key={o.title}
                            initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }}
                            viewport={{ once: true }} transition={{ duration: 0.5, delay: i * 0.1 }}
                            className="group rounded-2xl overflow-hidden border border-black/5 bg-white soft-shadow"
                        >
                            <div className="h-56 overflow-hidden">
                                <img src={o.url} alt={o.title}
                                    className="w-full h-full object-cover object-top transition-transform duration-500 group-hover:scale-105" />
                            </div>
                            <div className="p-6">
                                <h3 className="font-serif text-2xl font-medium">{o.title}</h3>
                                <p className="mt-2 text-brand-ink2 leading-relaxed">{o.desc}</p>
                            </div>
                        </motion.div>
                    ))}
                </div>
                <Link to="/occasions" className="inline-flex items-center gap-2 mt-8 text-sm font-medium text-brand-sage hover:text-brand-sageDark" data-testid="landing-all-occasions">
                    Explore all occasions <ArrowRight className="w-4 h-4" />
                </Link>
            </section>

            {/* Made with care */}
            <section className="bg-brand-sageDark text-white">
                <div className="max-w-6xl mx-auto px-6 py-20 grid lg:grid-cols-[1fr_1.4fr] gap-12 items-start" data-testid="care-section">
                    <div>
                        <Heart className="w-7 h-7 text-brand-gold mb-5" strokeWidth={1.5} />
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sageLight font-medium mb-3">Made with care</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight leading-tight">Every story is designed to celebrate family, gratitude, love, hope, and kindness.</h2>
                        <ChapterMark dark />
                        <p className="mt-5 text-white/75 leading-relaxed">Created to be warm, respectful, and meaningful for a wide range of families and milestones.</p>
                    </div>
                    <div className="grid sm:grid-cols-2 gap-5">
                        {[
                            [Heart, "Family & Friends", "Stories celebrating the people you love most."],
                            [HandHeart, "Personal Touch", "Personalized stories shaped by your memories and details."],
                            [BookOpen, "Meaningful Themes", "Stories built around your tone, values, and occasion."],
                            [Sparkles, "Life's Milestones", "Birthdays, weddings, anniversaries, graduations, and more."],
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
                        <ChapterMark />
                    <p className="mt-4 text-brand-ink2 leading-relaxed">Some gifts are opened once. Some become part of a family's story.</p>
                </div>
                <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
                    {[
                        ["For your child", "A birthday story they'll treasure.", "Birthday"],
                        ["For your spouse", "A story celebrating your journey together.", "Wedding / Anniversary"],
                        ["For your parents", "A heartfelt tribute to the people who raised you.", "Thank You"],
                        ["For a new baby", "A meaningful keepsake for your growing family.", "New Baby"],
                        ["For your loved ones", "A meaningful keepsake for special celebrations.", "Celebration"],
                    ].map(([h, d, occ], i) => (
                        <Link key={h} to={`/create?occasion=${encodeURIComponent(occ)}`}
                            className={`group rounded-2xl border border-black/5 p-6 h-full flex flex-col transition-transform hover:-translate-y-1 ${i % 2 ? "bg-brand-bgAlt" : "bg-white soft-shadow"}`}>
                            <h3 className="font-serif text-2xl font-medium leading-snug min-h-[2.6em]">{h}</h3>
                            <p className="mt-2 text-sm text-brand-ink2 leading-relaxed flex-1">{d}</p>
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
                        <h2 className="font-serif text-4xl font-medium tracking-tight">Private and respectful</h2>
                        <ChapterMark />
                        <p className="mt-4 text-brand-ink2 leading-relaxed">The names, memories, and details you share are used only to create your story. We don't sell your information, and we never use your personal memories for advertising without your permission.</p>
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                        {[
                            [Lock, "Private by default", "Your storybooks are visible only to you."],
                            [Heart, "Your memories belong to you", "You keep ownership of everything you share."],
                            [Trash2, "Delete anytime", "Remove any storybook from your library in one click."],
                            [ShieldCheck, "Content quality promise", "Every story follows our wholesome-content promise."],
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
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Simple and thoughtful</p>
                        <h2 className="font-serif text-4xl font-medium tracking-tight">How it works</h2>
                        <ChapterMark />
                    </div>
                    <div className="grid md:grid-cols-4 gap-8">
                        {[
                            { icon: BookOpen, t: "Choose your occasion", d: "Birthday, wedding, anniversary, graduation, and more." },
                            { icon: Heart, t: "Share your memories", d: "Add names, special moments, and a message from your heart." },
                            { icon: Sparkles, t: "We create your story", d: "Your memories become a beautiful illustrated storybook." },
                            { icon: ArrowRight, t: "Preview & order", d: `Preview your complete storybook free, then order the printed keepsake. ${paymentCopy}` },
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
                        <h2 className="font-serif text-4xl font-medium tracking-tight">Preview your complete storybook free. One printed {STORYBOOK.name}, {priceLabel}.</h2>
                        <p className="mt-4 text-brand-ink2 leading-relaxed">
                            Every {STORYBOOK.name} has {STORYBOOK.pages} pages in total: {STORYBOOK.storyPages} illustrated story pages, a photo cover with their name, and a back cover with your wishes. Preview your complete {STORYBOOK.pages}-page storybook for free. Edit names and wishes on the covers. {paymentCopy} Review and approve the completed book before printing.
                        </p>
                    </div>
                    <Link to="/pricing" className="text-sm font-medium text-brand-sage hover:text-brand-sageDark inline-flex items-center gap-2" data-testid="landing-pricing-link">
                        See full pricing <ArrowRight className="w-4 h-4" />
                    </Link>
                </div>
                <div className="max-w-xl" data-testid="landing-pricing">
                    <Link to="/create"
                        className="block rounded-2xl p-6 border transition-transform hover:-translate-y-1 bg-brand-sageDark text-white border-brand-sageDark">
                        <p className="text-xs tracking-[0.2em] uppercase font-medium text-brand-sageLight">{STORYBOOK.storyPages} story pages + photo covers</p>
                        <p className="font-serif text-2xl font-medium mt-1">{STORYBOOK.name}</p>
                        <p className="font-serif text-4xl mt-4">{priceLabel}</p>
                        <p className="text-sm mt-2 text-white/75">Includes standard shipping</p>
                    </Link>
                </div>
            </section>

            {/* Content promise */}
            <section className="max-w-4xl mx-auto px-6 py-24 text-center border-t border-black/5">
                <ShieldCheck className="w-8 h-8 text-brand-sage mx-auto mb-6" strokeWidth={1.5} />
                <h2 className="font-serif text-3xl sm:text-4xl font-medium tracking-tight leading-snug">
                    Our content promise
                </h2>
                <div className="flex justify-center mt-2"><ChapterMark /></div>
                <p className="mt-6 text-lg text-brand-ink2 leading-relaxed">
                    We create wholesome stories that celebrate family, love, kindness, and hope.
                    We do not create vulgar, hateful, sexually explicit, violent, or otherwise
                    inappropriate content.
                </p>
            </section>

            <Footer />
            <CookieBanner />
        </div>
    );
}
