import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Loader2, FileDown, FolderArchive, BookOpen, Lock } from "lucide-react";
import { toast } from "sonner";

export default function Download() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [busy, setBusy] = useState("");

    useEffect(() => {
        api.get(`/storybooks/${id}`).then(({ data }) => setBook(data)).catch(() => navigate("/dashboard"));
    }, [id, navigate]);

    const download = async (format) => {
        setBusy(format);
        try {
            const res = await api.get(`/storybooks/${id}/download`, { params: { format }, responseType: "blob", timeout: 120000 });
            const name = (res.headers["content-disposition"] || "").match(/filename="(.+)"/)?.[1] || `storybook.${format}`;
            const url = URL.createObjectURL(res.data);
            const a = Object.assign(document.createElement("a"), { href: url, download: name });
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 5000);
            toast.success(`Your ${format.toUpperCase()} is downloading.`);
        } catch (err) {
            let detail = err.response?.data?.detail;
            if (err.response?.data instanceof Blob) {
                try { detail = JSON.parse(await err.response.data.text()).detail; } catch (_) { /* ignore */ }
            }
            toast.error(formatApiErrorDetail(detail));
        } finally {
            setBusy("");
        }
    };

    if (!book)
        return (
            <PageShell eyebrow="Download" title="Preparing…" testId="download-page"><Loader2 className="w-8 h-8 animate-spin text-brand-sand" /></PageShell>
        );

    if (!book.is_paid)
        return (
            <PageShell eyebrow="Download" title="This storybook is locked" intro="Unlock it to download the PDF and illustrations." testId="download-locked">
                <Lock className="w-10 h-10 text-brand-sandLight" />
                <div className="mt-8 flex gap-3">
                    <Link to={`/checkout/${id}`}><Button className="rounded-full bg-brand-sand text-white h-11 px-6" data-testid="download-go-checkout">Unlock & download</Button></Link>
                    <Link to={`/preview/${id}`}><Button variant="outline" className="rounded-full h-11 px-6" data-testid="download-go-preview">Back to preview</Button></Link>
                </div>
            </PageShell>
        );

    const cards = [
        ["pdf", FileDown, "Storybook PDF", "Print-ready, letter size. Cover, every page, prayer, and blessing."],
        ["zip", FolderArchive, "Illustrations ZIP", "Every image in high resolution, plus the story text and PDF."],
    ];

    return (
        <PageShell wide eyebrow="Your keepsake is ready" title={book.title}
            intro={`For ${book.recipient_name} · ${book.page_count} pages · Downloads never expire and are always available from My Orders.`}
            testId="download-page">
            <div className="grid md:grid-cols-[260px_1fr] gap-8 items-start">
                <div className="rounded-2xl overflow-hidden soft-shadow border border-black/5 bg-brand-bgAlt aspect-[3/4]">
                    {book.cover_image && <img src={book.cover_image} alt="cover" className="w-full h-full object-cover" />}
                </div>
                <div className="space-y-4">
                    {cards.map(([fmt, Icon, h, d]) => (
                        <div key={fmt} className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 flex flex-wrap items-center justify-between gap-4" data-testid={`download-card-${fmt}`}>
                            <div className="flex gap-4">
                                <Icon className="w-8 h-8 text-brand-sand shrink-0" strokeWidth={1.4} />
                                <div>
                                    <h2 className="font-serif text-2xl font-medium">{h}</h2>
                                    <p className="text-sm text-brand-ink2 mt-1">{d}</p>
                                </div>
                            </div>
                            <Button onClick={() => download(fmt)} disabled={!!busy} className="rounded-full bg-brand-sage hover:bg-brand-sageDark text-white h-11 px-6 gap-2" data-testid={`download-${fmt}-button`}>
                                {busy === fmt ? <Loader2 className="w-4 h-4 animate-spin" /> : <Icon className="w-4 h-4" />}
                                Download {fmt.toUpperCase()}
                            </Button>
                        </div>
                    ))}
                    <Link to={`/preview/${id}`} className="inline-flex items-center gap-2 text-sm text-brand-ink2 hover:text-brand-ink mt-2" data-testid="download-read-online">
                        <BookOpen className="w-4 h-4" /> Read online
                    </Link>
                </div>
            </div>
        </PageShell>
    );
}
