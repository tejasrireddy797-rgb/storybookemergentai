import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BookHeart, ChevronLeft, ChevronRight } from "lucide-react";

export const buildSlides = (book, locked = false) => {
    if (!book) return [];
    const preview = locked || book.is_preview === true;
    const pages = (book.pages || []).slice(0, book.page_count || undefined);
    const arr = [{ type: "cover", label: "Cover" }];
    pages.forEach((p, i) => arr.push({ ...p, type: "page", label: `Page ${i + 1} of ${book.page_count || pages.length}`, page_number: i + 1 }));
    if (book.custom_prayer) arr.push({ type: "prayer", label: "Your prayer" });
    arr.push({ type: "closing", label: "Closing blessing" });
    if (preview || book.back_cover_message || book.back_cover_image || (book.is_paid && Number(book.page_count) === 20)) arr.push({ type: "back", label: "Back cover" });
    return arr;
};

function Slide({ book, slide }) {
    if (slide.type === "cover")
        return (
            <div className="w-full h-full grid grid-rows-[38%_1fr] sm:grid-rows-1 sm:grid-cols-2">
                <div className="relative bg-brand-bgAlt overflow-hidden">
                    {book.cover_image && <img src={book.cover_image} alt="Front cover photo" className="w-full h-full object-cover" />}
                </div>
                <div className="flex flex-col justify-center p-8 sm:p-12 text-center overflow-y-auto page-text">
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">{book.occasion}</p>
                    <p className="mt-3 font-serif text-xl text-brand-ink">For {book.recipient_name}</p>
                    <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight mt-4 leading-tight text-brand-ink">{book.title}</h1>
                    {book.subtitle && <p className="mt-4 font-serif text-xl italic text-brand-ink2">{book.subtitle}</p>}
                    {book.dedication && <p className="mt-8 text-brand-ink2 leading-relaxed">{book.dedication}</p>}
                </div>
            </div>
        );
    if (slide.type === "page")
        return (
            <div className="w-full h-full grid grid-rows-[38%_1fr] sm:grid-rows-1 sm:grid-cols-2">
                <div className="relative bg-brand-bgAlt overflow-hidden">
                    {slide.image_base64 ? (
                        <img src={slide.image_base64} alt={`Page ${slide.page_number}`} className="w-full h-full object-cover" />
                    ) : (
                        <div className="w-full h-full flex items-center justify-center text-brand-sandLight"><BookHeart className="w-10 h-10" /></div>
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
        );
    if (slide.type === "prayer")
        return (
            <div className="w-full h-full flex flex-col items-center justify-center text-center p-8 sm:p-10 overflow-y-auto page-text" data-testid="slide-prayer">
                <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">A prayer for {book.recipient_name}</p>
                <p className="mt-6 font-serif text-2xl sm:text-3xl italic leading-relaxed max-w-xl text-brand-ink">{book.custom_prayer}</p>
            </div>
        );
    if (slide.type === "back") {
        const message = (book.back_cover_message || book.closing_blessing || `For ${book.recipient_name}, with love on your ${book.occasion}.`).trim();
        const blessing = (book.closing_blessing || "").trim();
        const distinctBlessing = blessing && blessing.replace(/\s+/g, " ") !== message.replace(/\s+/g, " ");
        return (
            <div className="w-full h-full grid grid-rows-[38%_1fr] sm:grid-rows-1 sm:grid-cols-2" data-testid="slide-back-cover">
                <div className="relative bg-brand-bgAlt overflow-hidden">
                    {(book.back_cover_image || book.cover_image) && <img src={book.back_cover_image || book.cover_image} alt="Back cover photo" className="w-full h-full object-cover" />}
                </div>
                <div className="flex flex-col items-center justify-center text-center p-8 sm:p-10 overflow-y-auto page-text">
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">For {book.recipient_name}</p>
                    <p className="mt-4 text-sm tracking-wide text-brand-sage">{book.occasion}</p>
                    <p className="mt-6 font-serif text-2xl sm:text-3xl italic leading-relaxed max-w-xl text-brand-ink" data-testid="back-cover-message">{message}</p>
                    {distinctBlessing && <p className="mt-6 font-serif text-xl sm:text-2xl italic leading-relaxed max-w-xl text-brand-ink" data-testid="back-cover-blessing">{blessing}</p>}
                </div>
            </div>
        );
    }
    return (
        <div className="w-full h-full flex flex-col items-center justify-center text-center p-8 sm:p-10 overflow-y-auto page-text">
            <BookHeart className="w-8 h-8 text-brand-gold mb-6" strokeWidth={1.5} />
            {book.closing_blessing && <p className="font-serif text-2xl sm:text-3xl italic leading-relaxed max-w-xl text-brand-ink">{book.closing_blessing}</p>}
            {book.bible_verse && (
                <div className="mt-8 max-w-lg">
                    <p className="text-brand-ink2 leading-relaxed">"{book.bible_verse}"</p>
                    {book.bible_reference && <p className="mt-2 text-sm tracking-[0.15em] uppercase text-brand-sage">{book.bible_reference}</p>}
                </div>
            )}
        </div>
    );
}

export default function BookReader({ book, locked = false, onIndexChange, initialIndex = 0 }) {
    const slides = useMemo(() => buildSlides(book, locked), [book, locked]);
    const [index, setIndex] = useState(() => Math.min(Math.max(initialIndex, 0), slides.length - 1));
    const [dir, setDir] = useState(1);
    const preview = locked || book?.is_preview === true;

    const go = (d) => {
        setDir(d);
        setIndex((i) => {
            const n = Math.min(Math.max(i + d, 0), slides.length - 1);
            onIndexChange?.(n, slides.length, slides[n]?.label);
            return n;
        });
    };

    useEffect(() => {
        const i = Math.min(index, slides.length - 1);
        onIndexChange?.(i, slides.length, slides[i]?.label);
    }, [slides.length]); // eslint-disable-line react-hooks/exhaustive-deps

    useEffect(() => {
        const onKey = (e) => {
            if (e.target?.closest?.("input, textarea, select, [contenteditable]")) return;
            if (e.key === "ArrowRight") go(1);
            if (e.key === "ArrowLeft") go(-1);
        };
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [slides.length]); // eslint-disable-line react-hooks/exhaustive-deps

    const slide = slides[index];
    if (!slide) return null;

    return (
        <div className="flex flex-col items-center gap-4 w-full">
        <div className="relative w-full max-w-4xl h-[66vh] min-h-[420px] sm:h-auto sm:aspect-[16/10] sm:max-h-[72vh]">
            <AnimatePresence mode="wait" custom={dir}>
                <motion.div key={index} custom={dir}
                    initial={{ opacity: 0, x: dir > 0 ? 60 : -60, rotateY: dir > 0 ? 8 : -8 }}
                    animate={{ opacity: 1, x: 0, rotateY: 0 }}
                    exit={{ opacity: 0, x: dir > 0 ? -60 : 60 }}
                    transition={{ duration: 0.4, ease: "easeInOut" }}
                    className={`absolute inset-0 rounded-2xl overflow-hidden soft-shadow book-page ${preview ? "watermarked" : ""}`}
                    data-testid={`slide-${index}`}>
                    <Slide book={book} slide={slide} />
                </motion.div>
            </AnimatePresence>
            {index > 0 && (
                <button onClick={() => go(-1)} data-testid="viewer-prev" aria-label="Previous page"
                    className="absolute left-0 sm:-left-16 top-1/2 -translate-y-1/2 p-3 rounded-full bg-white/90 text-brand-ink hover:bg-white transition-colors soft-shadow">
                    <ChevronLeft className="w-6 h-6" />
                </button>
            )}
            {index < slides.length - 1 && (
                <button onClick={() => go(1)} data-testid="viewer-next" aria-label="Next page"
                    className="absolute right-0 sm:-right-16 top-1/2 -translate-y-1/2 p-3 rounded-full bg-white/90 text-brand-ink hover:bg-white transition-colors soft-shadow">
                    <ChevronRight className="w-6 h-6" />
                </button>
            )}
        </div>
        <div className="flex flex-wrap items-center justify-center gap-1.5 max-w-4xl px-2" data-testid="page-dots">
            {slides.map((s, i) => (
                <button
                    key={i}
                    type="button"
                    onClick={() => { setDir(i >= index ? 1 : -1); setIndex(i); onIndexChange?.(i, slides.length, s.label); }}
                    aria-label={`Go to ${s.label}`}
                    title={s.label}
                    data-testid={`page-dot-${i}`}
                    className={`h-2.5 rounded-full transition-all duration-300 ${
                        i === index ? "w-6 bg-brand-gold" : "w-2.5 bg-white/30 hover:bg-white/60"
                    }`}
                />
            ))}
        </div>
        </div>
    );
}
