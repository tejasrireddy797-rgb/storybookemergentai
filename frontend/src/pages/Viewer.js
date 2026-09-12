import { useEffect, useMemo, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { ChevronLeft, ChevronRight, Loader2, ArrowLeft, BookHeart } from "lucide-react";

export default function Viewer() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [index, setIndex] = useState(0);
    const [dir, setDir] = useState(1);

    useEffect(() => {
        api.get(`/storybooks/${id}`)
            .then(({ data }) => setBook(data))
            .catch(() => setNotFound(true));
    }, [id]);

    const slides = useMemo(() => {
        if (!book) return [];
        const arr = [{ type: "cover" }];
        (book.pages || []).forEach((p) => arr.push({ type: "page", ...p }));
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

    const slide = slides[index];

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
                <div className="relative w-full max-w-4xl aspect-[4/3] sm:aspect-[16/10]">
                    <AnimatePresence mode="wait" custom={dir}>
                        <motion.div
                            key={index}
                            custom={dir}
                            initial={{ opacity: 0, x: dir > 0 ? 60 : -60, rotateY: dir > 0 ? 8 : -8 }}
                            animate={{ opacity: 1, x: 0, rotateY: 0 }}
                            exit={{ opacity: 0, x: dir > 0 ? -60 : 60 }}
                            transition={{ duration: 0.4, ease: "easeInOut" }}
                            className="absolute inset-0 rounded-2xl overflow-hidden soft-shadow book-page"
                            data-testid={`slide-${index}`}
                        >
                            {slide.type === "cover" && (
                                <div className="w-full h-full grid sm:grid-cols-2">
                                    <div className="relative bg-brand-bgAlt hidden sm:block">
                                        {book.cover_image && <img src={book.cover_image} alt="cover" className="w-full h-full object-cover" />}
                                    </div>
                                    <div className="flex flex-col justify-center p-8 sm:p-12 text-center">
                                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">{book.occasion}</p>
                                        <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight mt-4 leading-tight text-brand-ink">{book.title}</h1>
                                        {book.subtitle && <p className="mt-4 font-serif text-xl italic text-brand-ink2">{book.subtitle}</p>}
                                        {book.dedication && <p className="mt-8 text-brand-ink2 leading-relaxed">{book.dedication}</p>}
                                    </div>
                                </div>
                            )}

                            {slide.type === "page" && (
                                <div className="w-full h-full grid sm:grid-cols-2">
                                    <div className="relative bg-brand-bgAlt min-h-[38%]">
                                        {slide.image_base64 ? (
                                            <img src={slide.image_base64} alt={`Page ${slide.page_number}`} className="w-full h-full object-cover" />
                                        ) : (
                                            <div className="w-full h-full flex items-center justify-center text-brand-sandLight">
                                                <BookHeart className="w-10 h-10" />
                                            </div>
                                        )}
                                    </div>
                                    <div className="flex flex-col justify-center p-8 sm:p-12">
                                        <span className="font-serif text-6xl text-brand-sandLight leading-none select-none">{slide.page_number}</span>
                                        <p className="mt-5 font-serif text-2xl sm:text-[1.6rem] leading-relaxed text-brand-ink">{slide.text}</p>
                                    </div>
                                </div>
                            )}

                            {slide.type === "closing" && (
                                <div className="w-full h-full flex flex-col items-center justify-center text-center p-10">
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
        </div>
    );
}
