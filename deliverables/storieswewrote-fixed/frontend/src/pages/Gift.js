import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import axios from "axios";
import { motion } from "framer-motion";
import BookReader from "@/components/BookReader";
import { API } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { BookHeart, Loader2, Mail, Sparkles } from "lucide-react";

export default function Gift() {
    const { token } = useParams();
    const [book, setBook] = useState(null);
    const [error, setError] = useState("");
    const [opened, setOpened] = useState(false);
    const [progress, setProgress] = useState([0, 0, ""]);

    useEffect(() => {
        axios.get(`${API}/shared/${token}`)
            .then(({ data }) => setBook(data))
            .catch((e) => setError(e.response?.data?.detail || "This gift link is no longer available"));
    }, [token]);

    if (error)
        return (
            <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-brand-bg px-6 text-center" data-testid="gift-unavailable">
                <BookHeart className="w-10 h-10 text-brand-sandLight" strokeWidth={1.5} />
                <p className="font-serif text-3xl">{error}</p>
                <Link to="/"><Button className="rounded-full bg-brand-sand text-white">Create your own storybook</Button></Link>
            </div>
        );

    if (!book)
        return <div className="min-h-screen flex items-center justify-center bg-brand-bg"><Loader2 className="w-8 h-8 animate-spin text-brand-sand" /></div>;

    if (!opened)
        return (
            <div className="min-h-screen bg-brand-sageDark flex items-center justify-center px-6 py-12" data-testid="gift-envelope">
                <motion.div initial={{ opacity: 0, y: 24, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.6 }}
                    className="w-full max-w-lg bg-[#fffdf9] rounded-3xl soft-shadow overflow-hidden">
                    <div className="h-2 bg-brand-gold" />
                    <div className="p-8 sm:p-10 text-center">
                        <Mail className="w-8 h-8 text-brand-sand mx-auto" strokeWidth={1.5} />
                        <p className="mt-5 text-xs tracking-[0.3em] uppercase text-brand-sage font-medium">A storybook gift for {book.recipient_name}</p>
                        <h1 className="font-serif text-4xl sm:text-5xl font-medium mt-3 leading-tight text-brand-ink">{book.title}</h1>
                        {book.share_message && (
                            <blockquote className="mt-7 font-serif text-xl italic text-brand-ink2 leading-relaxed border-l-2 border-brand-sandLight pl-4 text-left" data-testid="gift-message">
                                "{book.share_message}"
                                {book.sender_name && <footer className="mt-2 not-italic text-sm text-brand-sage">— {book.sender_name}</footer>}
                            </blockquote>
                        )}
                        <Button onClick={() => setOpened(true)} className="mt-8 h-12 px-8 rounded-full bg-brand-sage hover:bg-brand-sageDark text-white text-base gap-2" data-testid="gift-open">
                            <BookHeart className="w-5 h-5" /> Open the storybook
                        </Button>
                    </div>
                </motion.div>
            </div>
        );

    return (
        <div className="min-h-screen bg-brand-sageDark flex flex-col" data-testid="gift-reader">
            <div className="flex items-center justify-between px-5 sm:px-8 py-4 text-white/90">
                <span className="text-sm text-white/70">A gift {book.sender_name ? `from ${book.sender_name}` : ""}</span>
                <div className="flex items-center gap-2">
                    <BookHeart className="w-5 h-5" strokeWidth={1.6} />
                    <span className="font-serif text-lg">{book.title}</span>
                </div>
                <span className="text-sm tabular-nums text-white/70" data-testid="gift-progress">{progress[2]}</span>
            </div>
            <div className="flex-1 flex items-center justify-center px-4 pb-6 overflow-hidden">
                <BookReader book={book} onIndexChange={(i, n, label) => setProgress([i, n, label])} />
            </div>
            <div className="border-t border-white/10 px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4 text-white">
                <p className="text-sm text-white/80">Made with Stories We Wrote — {book.tradition === "Christian" ? "personalized Christian storybooks" : "personalized storybooks"}.</p>
                <Link to="/">
                    <Button className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-10 px-5 gap-2" data-testid="gift-cta">
                        <Sparkles className="w-4 h-4" /> Create one for someone you love
                    </Button>
                </Link>
            </div>
        </div>
    );
}
