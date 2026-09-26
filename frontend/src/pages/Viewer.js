import { useEffect, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import api from "@/lib/api";
import { bookPrice, money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import BookReader from "@/components/BookReader";
import { Loader2, ArrowLeft, BookHeart, Lock, Download, HeartHandshake, AlertTriangle } from "lucide-react";

const GEN_STEPS = ["Praying over the details…", "Writing your story…", "Painting the illustrations…", "Binding the pages…"];

export default function Viewer() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [progress, setProgress] = useState([0, 0, ""]);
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
                    {progress[2]}
                </span>
            </div>

            {/* Book */}
            <div className="flex-1 flex items-center justify-center px-4 pb-6 overflow-hidden">
                <BookReader book={book} locked={locked} onIndexChange={(i, n, label) => setProgress([i, n, label])} />
            </div>

            {/* Unlock / download bar */}
            <div className="border-t border-white/10 bg-brand-sageDark px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4 text-white" data-testid="viewer-actionbar">
                {locked ? (
                    <>
                        <p className="text-sm text-white/80 flex items-center gap-2"><Lock className="w-4 h-4" /> Free preview — unlock to download the PDF, keep every illustration, and order printed copies.</p>
                        <Button onClick={() => navigate(`/checkout/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-unlock">
                            <Download className="w-4 h-4" /> Unlock & download · {money(bookPrice(book))}
                        </Button>
                    </>
                ) : (
                    <>
                        <p className="text-sm text-white/80">This storybook is yours. Download it anytime or order printed copies from your library.</p>
                        <Button onClick={() => navigate(`/download/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-download">
                            <Download className="w-4 h-4" /> Downloads & print
                        </Button>
                    </>
                )}
            </div>
        </div>
    );
}
