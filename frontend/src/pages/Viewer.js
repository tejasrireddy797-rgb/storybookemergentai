import { useEffect, useMemo, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import api from "@/lib/api";
import { bookPrice, money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { ChevronLeft, ChevronRight, Loader2, ArrowLeft, BookHeart, Lock, Download, HeartHandshake, AlertTriangle } from "lucide-react";

const GEN_STEPS = ["Praying over the details…", "Writing your story…", "Painting the illustrations…", "Binding the pages…"];

export default function Viewer() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [index, setIndex] = useState(0);
    const [dir, setDir] = useState(1);
    const [tick, setTick] = useState(0);

    useEffect(() => {
        let timer;
        const load = async () => {
            try {
                const { data } = await api.get(`/storybooks/${id}`);
                setBook(data);
                if (data.status === "generating") {
                    setTick((t) => t + 1);
                    timer = setTimeout(load, 4000);
                }
            } catch (_) {
                setNotFound(true);
            }
        };
        load();
        return () => clearTimeout(timer);
    }, [id]);

    const slides = useMemo(() => {
        if (!book) return [];
        const arr = [{ type: "cover" }];
        (book.pages || []).forEach((p) => arr.push({ type: "page", ...p }));
        if (book.custom_prayer) arr.push({ type: "prayer" });
        arr.push({ type: "closing" });
        return arr;
    }, [book]);

    const go = (d) => {
        setDir(d);
        setIndex((i) => Math.min(Math.max(i + d, 0), slides.length - 1));
    };

    useEffect(() => {
        const onKey = (e) => {
            if (e.key === "ArrowRight") go(1);
            if (e.key === "ArrowLeft") go(-1);
        };
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [slides.length]);

    if (notFound)
        return (
            <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-brand-bg" data-testid="viewer-notfound">
                <p className="font-serif text-3xl">Storybook not found.</p>
                <Button onClick={() => navigate("/dashboard")} className="rounded-full bg-brand-sand text-white">Back to library</Button>
            </div>
        );

    if (!book)
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </div>
        );

    if (book.status === "generating")
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg px-6" data-testid="generating-overlay">
                <div className="text-center max-w-md">
                    <BookHeart className="w-12 h-12 text-brand-sand mx-auto animate-pulse" strokeWidth={1.5} />
                    <p className="font-serif text-3xl sm:text-4xl mt-6">{GEN_STEPS[Math.min(Math.floor(tick / 4), GEN_STEPS.length - 1)]}</p>
                    <p className="text-brand-ink2 mt-3 leading-relaxed">
                        We're crafting a {book.page_count}-page faith-filled story for {book.recipient_name} and painting each
                        illustration. This usually takes 1–3 minutes — you can safely leave and find it in My Storybooks.
                    </p>
                    <Loader2 className="w-5 h-5 animate-spin text-brand-sand mx-auto mt-6" />
                    <Link to="/dashboard" className="inline-block mt-6 text-sm underline text-brand-ink2" data-testid="generating-back">Go to My Storybooks</Link>
                </div>
            </div>
        );

    if (book.status === "refused" || book.status === "failed")
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg px-6" data-testid={`viewer-${book.status}`}>
                <div className="text-center max-w-md bg-white rounded-3xl border border-black/5 soft-shadow p-10">
                    {book.status === "refused" ? <HeartHandshake className="w-10 h-10 text-brand-sage mx-auto" strokeWidth={1.5} /> : <AlertTriangle className="w-10 h-10 text-destructive mx-auto" strokeWidth={1.5} />}
                    <h1 className="font-serif text-3xl mt-5">{book.status === "refused" ? "Let's try a different story" : "Something went wrong"}</h1>
                    <p className="text-brand-ink2 mt-3 leading-relaxed" data-testid="viewer-error-message">{book.error}</p>
                    <Button onClick={() => navigate("/create")} className="mt-6 rounded-full bg-brand-sand text-white h-11 px-6" data-testid="viewer-try-again">Start again</Button>
                </div>
            </div>
        );

    const slide = slides[index];
    const locked = !book.is_paid;

    return (
        <div className="min-h-screen bg-brand-sageDark flex flex-col" data-testid="viewer">
            {/* Top bar */}
            <div className="flex items-center justify-between px-5 sm:px-8 py-4 text-white/90">
                <button onClick={() => navigate("/dashboard")} className="flex items-center gap-2 text-sm hover:text-white transition-colors" data-testid="viewer-back">
                    <ArrowLeft className="w-4 h-4" /> Library
                </button>
                <div className="flex items-center gap-2">
                    <BookHeart className="w-5 h-5" strokeWidth={1.6} />
                    <span className="font-serif text-lg">{book.title}</span>
                </div>
                <span className="text-sm tabular-nums text-white/70" data-testid="viewer-progress">
                    {index + 1} / {slides.length}
                </span>
            </div>

            {/* Book */}
            <div className="flex-1 flex items-center justify-center px-4 pb-6 overflow-hidden">
                <div className="relative w-full max-w-4xl h-[72vh] min-h-[420px] sm:h-auto sm:aspect-[16/10] sm:max-h-[78vh]">
                    <AnimatePresence mode="wait" custom={dir}>
                        <motion.div
                            key={index}
                            custom={dir}
                            initial={{ opacity: 0, x: dir > 0 ? 60 : -60, rotateY: dir > 0 ? 8 : -8 }}
                            animate={{ opacity: 1, x: 0, rotateY: 0 }}
                            exit={{ opacity: 0, x: dir > 0 ? -60 : 60 }}
                            transition={{ duration: 0.4, ease: "easeInOut" }}
                            className={`absolute inset-0 rounded-2xl overflow-hidden soft-shadow book-page ${locked ? "watermarked" : ""}`}
                            data-testid={`slide-${index}`}
                        >
                            {slide.type === "cover" && (
                                <div className="w-full h-full grid sm:grid-cols-2">
                                    <div className="relative bg-brand-bgAlt hidden sm:block">
                                        {book.cover_image && <img src={book.cover_image} alt="cover" className="w-full h-full object-cover" />}
                                    </div>
                                    <div className="flex flex-col justify-center p-8 sm:p-12 text-center overflow-y-auto page-text">
                                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">{book.occasion}</p>
                                        <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight mt-4 leading-tight text-brand-ink">{book.title}</h1>
                                        {book.subtitle && <p className="mt-4 font-serif text-xl italic text-brand-ink2">{book.subtitle}</p>}
                                        {book.dedication && <p className="mt-8 text-brand-ink2 leading-relaxed">{book.dedication}</p>}
                                    </div>
                                </div>
                            )}

                            {slide.type === "page" && (
                                <div className="w-full h-full grid grid-rows-[38%_1fr] sm:grid-rows-1 sm:grid-cols-2">
                                    <div className="relative bg-brand-bgAlt overflow-hidden">
                                        {slide.image_base64 ? (
                                            <img src={slide.image_base64} alt={`Page ${slide.page_number}`} className="w-full h-full object-cover" />
                                        ) : (
                                            <div className="w-full h-full flex items-center justify-center text-brand-sandLight">
                                                <BookHeart className="w-10 h-10" />
                                            </div>
                                        )}
                                    </div>
                                    <div className="flex flex-col p-6 sm:p-10 min-h-0">
                                        <span className="font-serif text-5xl text-brand-sandLight leading-none select-none shrink-0">{slide.page_number}</span>
                                        <div className="mt-4 flex-1 min-h-0 overflow-y-auto pr-2 page-text" data-testid="page-text">
                                            <p className={`font-serif leading-relaxed text-brand-ink ${
                                                slide.text.length > 520 ? "text-base sm:text-lg" : slide.text.length > 340 ? "text-lg sm:text-xl" : "text-xl sm:text-2xl"
                                            }`}>{slide.text}</p>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {slide.type === "prayer" && (
                                <div className="w-full h-full flex flex-col items-center justify-center text-center p-8 sm:p-10 overflow-y-auto page-text" data-testid="slide-prayer">
                                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">A prayer for {book.recipient_name}</p>
                                    <p className="mt-6 font-serif text-2xl sm:text-3xl italic leading-relaxed max-w-xl text-brand-ink">{book.custom_prayer}</p>
                                </div>
                            )}

                            {slide.type === "closing" && (
                                <div className="w-full h-full flex flex-col items-center justify-center text-center p-8 sm:p-10 overflow-y-auto page-text">
                                    <BookHeart className="w-8 h-8 text-brand-gold mb-6" strokeWidth={1.5} />
                                    {book.closing_blessing && (
                                        <p className="font-serif text-2xl sm:text-3xl italic leading-relaxed max-w-xl text-brand-ink">{book.closing_blessing}</p>
                                    )}
                                    {book.bible_verse && (
                                        <div className="mt-8 max-w-lg">
                                            <p className="text-brand-ink2 leading-relaxed">"{book.bible_verse}"</p>
                                            {book.bible_reference && <p className="mt-2 text-sm tracking-[0.15em] uppercase text-brand-sage">{book.bible_reference}</p>}
                                        </div>
                                    )}
                                </div>
                            )}
                        </motion.div>
                    </AnimatePresence>

                    {index > 0 && (
                        <button onClick={() => go(-1)} data-testid="viewer-prev"
                            className="absolute left-0 sm:-left-16 top-1/2 -translate-y-1/2 p-3 rounded-full bg-white/90 text-brand-ink hover:bg-white transition-colors soft-shadow">
                            <ChevronLeft className="w-6 h-6" />
                        </button>
                    )}
                    {index < slides.length - 1 && (
                        <button onClick={() => go(1)} data-testid="viewer-next"
                            className="absolute right-0 sm:-right-16 top-1/2 -translate-y-1/2 p-3 rounded-full bg-white/90 text-brand-ink hover:bg-white transition-colors soft-shadow">
                            <ChevronRight className="w-6 h-6" />
                        </button>
                    )}
                </div>
            </div>

            {/* Unlock / download bar */}
            <div className="border-t border-white/10 bg-brand-sageDark px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4 text-white" data-testid="viewer-actionbar">
                {locked ? (
                    <>
                        <p className="text-sm text-white/80 flex items-center gap-2"><Lock className="w-4 h-4" /> Free preview — unlock to download the PDF and all illustrations.</p>
                        <Button onClick={() => navigate(`/checkout/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-unlock">
                            <Download className="w-4 h-4" /> Unlock & download · {money(bookPrice(book))}
                        </Button>
                    </>
                ) : (
                    <>
                        <p className="text-sm text-white/80">This storybook is yours. Download it anytime.</p>
                        <Button onClick={() => navigate(`/download/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-download">
                            <Download className="w-4 h-4" /> Download
                        </Button>
                    </>
                )}
            </div>
        </div>
    );
}
