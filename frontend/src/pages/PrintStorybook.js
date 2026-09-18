import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Loader2, Printer, AlertTriangle, Lock } from "lucide-react";

export default function PrintStorybook() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        api.get(`/storybooks/${id}`)
            .then(({ data }) => setBook(data))
            .catch((err) => setError(formatApiErrorDetail(err.response?.data?.detail)));
    }, [id]);

    if (!book && !error) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </div>
        );
    }

    if (error) {
        return (
            <div className="min-h-screen flex flex-col items-center justify-center bg-brand-bg px-6 text-center gap-4">
                <AlertTriangle className="w-10 h-10 text-destructive" />
                <p className="font-serif text-2xl">{error}</p>
                <Button onClick={() => navigate("/dashboard")} className="rounded-full bg-brand-sand text-white">Back to library</Button>
            </div>
        );
    }

    if (!book.is_paid) {
        return (
            <div className="min-h-screen flex flex-col items-center justify-center bg-brand-bg px-6 text-center gap-4" data-testid="print-locked">
                <Lock className="w-10 h-10 text-brand-sand" />
                <p className="font-serif text-2xl">Please unlock this storybook before printing.</p>
                <div className="flex gap-3">
                    <Link to={`/checkout/${id}`}><Button className="rounded-full bg-brand-sand text-white">Unlock</Button></Link>
                    <Link to={`/preview/${id}`}><Button variant="outline" className="rounded-full">Back to preview</Button></Link>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-white text-black">
            <div className="print:hidden sticky top-0 bg-white border-b border-black/10 px-4 py-3 flex justify-between gap-3">
                <Button variant="outline" className="rounded-full" onClick={() => navigate(`/download/${id}`)}>Back to downloads</Button>
                <Button className="rounded-full bg-brand-sage text-white gap-2" onClick={() => window.print()} data-testid="print-storybook-button">
                    <Printer className="w-4 h-4" /> Print storybook
                </Button>
            </div>
            <main className="max-w-3xl mx-auto p-6 sm:p-10">
                <h1 className="font-serif text-4xl">{book.title}</h1>
                <p className="mt-2 text-sm">For {book.recipient_name}</p>
                {book.dedication && <p className="mt-6 italic">{book.dedication}</p>}
                {book.cover_image && <img src={book.cover_image} alt={`${book.title} cover`} className="mt-6 w-full rounded-lg border border-black/10" />}
                <section className="mt-8 space-y-10">
                    {(book.pages || []).map((page) => (
                        <article key={page.page_number} className="break-inside-avoid-page">
                            <h2 className="font-serif text-2xl mb-3">Page {page.page_number}</h2>
                            {page.image_base64 && (
                                <img src={page.image_base64} alt={`Page ${page.page_number}`} className="w-full rounded-lg border border-black/10 mb-4" />
                            )}
                            <p className="leading-7 whitespace-pre-wrap">{page.text}</p>
                        </article>
                    ))}
                </section>
                {book.closing_blessing && (
                    <section className="mt-10 border-t border-black/10 pt-6 break-inside-avoid-page">
                        <h2 className="font-serif text-2xl mb-3">Closing Blessing</h2>
                        <p className="leading-7 whitespace-pre-wrap">{book.closing_blessing}</p>
                    </section>
                )}
            </main>
        </div>
    );
}
