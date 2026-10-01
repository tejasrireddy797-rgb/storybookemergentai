import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Loader2, FileDown, FolderArchive, BookOpen, Lock, Gift, Copy, Check, Link2Off, Printer } from "lucide-react";
import { toast } from "sonner";

export default function Download() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [busy, setBusy] = useState("");
    const [note, setNote] = useState("");
    const [share, setShare] = useState(null);
    const [copied, setCopied] = useState(false);

    useEffect(() => {
        api.get(`/storybooks/${id}`).then(({ data }) => {
            setBook(data);
            setNote(data.share_message || "");
            if (data.share_token && data.share_enabled) setShare({ share_token: data.share_token, share_message: data.share_message });
        }).catch(() => navigate("/dashboard"));
    }, [id, navigate]);

    const shareUrl = share ? `${window.location.origin}/gift/${share.share_token}` : "";

    const createShare = async () => {
        setBusy("share");
        try {
            const { data } = await api.post(`/storybooks/${id}/share`, { message: note });
            setShare(data);
            toast.success("Your gift link is ready.");
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally { setBusy(""); }
    };

    const stopShare = async () => {
        setBusy("unshare");
        try {
            await api.delete(`/storybooks/${id}/share`);
            setShare(null);
            toast.success("Gift link turned off.");
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally { setBusy(""); }
    };

    const copy = async () => {
        try {
            await navigator.clipboard.writeText(shareUrl);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        } catch (_) { toast.info(shareUrl); }
    };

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
            <PageShell eyebrow="Download" title="This storybook is locked" intro="Unlock it to download the PDF, keep the illustrations, and order printed copies." testId="download-locked">
                <Lock className="w-10 h-10 text-brand-sandLight" />
                <div className="mt-8 flex gap-3">
                    <Link to={`/checkout/${id}`}><Button className="rounded-full bg-brand-sand text-white h-11 px-6" data-testid="download-go-checkout">Pay &amp; Print</Button></Link>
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
            intro={`For ${book.recipient_name} · ${book.page_count} pages · Downloads never expire, and you can order printed copies from this page anytime.`}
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
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6">
                        <div className="flex gap-4">
                            <Printer className="w-8 h-8 text-brand-sand shrink-0" strokeWidth={1.4} />
                            <div>
                                <h2 className="font-serif text-2xl font-medium">Printed copies available</h2>
                                <p className="text-sm text-brand-ink2 mt-1">Order a shipped keepsake book for this storybook or use the browser print preview for a home copy.</p>
                                <Link to={`/print/${id}`} className="inline-flex items-center gap-2 text-sm text-brand-sage hover:text-brand-sageDark mt-4" data-testid="download-print">
                                    <Printer className="w-4 h-4" /> Order printed copies
                                </Link>
                            </div>
                        </div>
                    </div>
                    <div className="bg-brand-sageDark text-white rounded-2xl p-6 soft-shadow" data-testid="share-card">
                        <div className="flex gap-4">
                            <Gift className="w-8 h-8 text-brand-gold shrink-0" strokeWidth={1.4} />
                            <div className="flex-1">
                                <h2 className="font-serif text-2xl font-medium">Share as a gift</h2>
                                <p className="text-sm text-white/75 mt-1">Send {book.recipient_name} a private link to read the storybook online, opened with your personal note.</p>
                                <Textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} maxLength={600}
                                    placeholder={`Happy birthday, ${book.recipient_name}! We made this story just for you…`}
                                    className="mt-4 bg-white/10 border-white/20 text-white placeholder:text-white/40 resize-none" data-testid="share-note" />
                                {share ? (
                                    <div className="mt-4 space-y-3">
                                        <div className="flex items-center gap-2 bg-white/10 rounded-full pl-4 pr-1.5 py-1.5">
                                            <span className="text-sm truncate flex-1" data-testid="share-url">{shareUrl}</span>
                                            <Button size="sm" onClick={copy} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-8 gap-1.5" data-testid="share-copy">
                                                {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />} {copied ? "Copied" : "Copy"}
                                            </Button>
                                        </div>
                                        <div className="flex flex-wrap gap-2">
                                            <Button size="sm" variant="outline" onClick={createShare} disabled={!!busy} className="rounded-full border-white/30 bg-transparent text-white hover:bg-white/10 hover:text-white" data-testid="share-update">
                                                {busy === "share" && <Loader2 className="w-3.5 h-3.5 animate-spin mr-1" />} Update note
                                            </Button>
                                            <Button size="sm" variant="ghost" onClick={stopShare} disabled={!!busy} className="rounded-full text-white/70 hover:text-white hover:bg-white/10 gap-1.5" data-testid="share-stop">
                                                <Link2Off className="w-3.5 h-3.5" /> Turn off link
                                            </Button>
                                        </div>
                                    </div>
                                ) : (
                                    <Button onClick={createShare} disabled={!!busy} className="mt-4 rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-10 px-5 gap-2" data-testid="share-create">
                                        {busy === "share" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Gift className="w-4 h-4" />} Create gift link
                                    </Button>
                                )}
                            </div>
                        </div>
                    </div>
                    <Link to={`/preview/${id}`} className="inline-flex items-center gap-2 text-sm text-brand-ink2 hover:text-brand-ink mt-2" data-testid="download-read-online">
                        <BookOpen className="w-4 h-4" /> Read online
                    </Link>
                </div>
            </div>
        </PageShell>
    );
}
