import { useEffect, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import api, { formatApiErrorDetail } from "@/lib/api";
import useStorybookPricing from "../lib/useStorybookPricing";
import { Button } from "@/components/ui/button";
import BookReader from "@/components/BookReader";
import PreviewMetadataEditor from "@/components/PreviewMetadataEditor";
import { Loader2, ArrowLeft, BookHeart, HeartHandshake, AlertTriangle, Printer, RefreshCw } from "lucide-react";

export const GEN_STEPS = ["Creating your story…", "Writing your story…", "Painting the illustrations…", "Binding the pages…"];
const awaitingIllustrations = (book) => book.status === "generating" || book.repainting_page != null || (book.status === "ready" && book.is_paid && book.is_preview);
const canRetryIllustrations = (book) => book.status === "failed" && Boolean(book.needs_review) && !book.is_paid;

export default function Viewer() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const { price, priceLabel } = useStorybookPricing(Boolean(book && !book.is_paid));
    const [loadError, setLoadError] = useState("");
    const [draft, setDraft] = useState(null);
    const [saving, setSaving] = useState(false);
    const [progress, setProgress] = useState([0, 0, ""]);
    const [tick, setTick] = useState(0);
    const [reload, setReload] = useState(0);
    const [retrying, setRetrying] = useState(false);
    const [repainting, setRepainting] = useState(false);
    const [retryError, setRetryError] = useState("");

    useEffect(() => {
        setBook(null);
        setDraft(null);
        setLoadError("");
        setTick(0);
        setRetryError("");
    }, [id]);

    useEffect(() => {
        let timer;
        let active = true;
        const load = async () => {
            try {
                const { data } = await api.get(`/storybooks/${id}`);
                if (!active) return;
                setBook(data);
                if (awaitingIllustrations(data)) {
                    setTick((t) => t + 1);
                    timer = setTimeout(load, 4000);
                }
            } catch (err) {
                if (active) setLoadError(formatApiErrorDetail(err));
            }
        };
        load();
        return () => { active = false; clearTimeout(timer); };
    }, [id, reload]);

    const retryIllustrations = async () => {
        setRetrying(true);
        setRetryError("");
        try {
            const { data } = await api.post(`/storybooks/${id}/retry-generation`);
            setBook(data);
            setTick(0);
            setReload((r) => r + 1);
        } catch (err) {
            setRetryError(formatApiErrorDetail(err));
        } finally {
            setRetrying(false);
        }
    };

    const repaintPage = async () => {
        setRepainting(true);
        setRetryError("");
        try {
            await api.post(`/storybooks/${id}/pages/${progress[0]}/repaint`);
            setReload((r) => r + 1);
        } catch (err) {
            setRetryError(formatApiErrorDetail(err));
        } finally {
            setRepainting(false);
        }
    };

    const recheckAll = async () => {
        setRepainting(true);
        setRetryError("");
        try {
            await api.post(`/storybooks/${id}/recheck-illustrations`);
            setTick(0);
            setReload((r) => r + 1);
        } catch (err) {
            setRetryError(formatApiErrorDetail(err));
        } finally {
            setRepainting(false);
        }
    };

    if (loadError)
        return (
            <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-brand-bg" data-testid="viewer-notfound">
                <p role="alert" className="font-serif text-3xl">{loadError}</p>
                <Button onClick={() => navigate("/dashboard")} className="rounded-full bg-brand-sand text-white">Back to library</Button>
            </div>
        );

    if (!book)
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </div>
        );

    if (awaitingIllustrations(book))
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg px-6" data-testid="generating-overlay">
                <div className="text-center max-w-md">
                    <BookHeart className="w-12 h-12 text-brand-sand mx-auto animate-pulse" strokeWidth={1.5} />
                    <p className="font-serif text-3xl sm:text-4xl mt-6">{GEN_STEPS[Math.min(Math.floor(tick / 4), GEN_STEPS.length - 1)]}</p>
                    <p className="text-brand-ink2 mt-3 leading-relaxed">
                        {book.is_paid
                            ? `Payment confirmed. We're preparing your ${book.page_count}-page storybook. Review the finished book before approving it for print.`
                            : `We're writing and illustrating your complete ${book.page_count}-page story for ${book.recipient_name}.`}
                        {" "}You can safely leave and find it in My Storybooks.
                    </p>
                    <Loader2 className="w-5 h-5 animate-spin text-brand-sand mx-auto mt-6" />
                    <Link to="/dashboard" className="inline-block mt-6 text-sm underline text-brand-ink2" data-testid="generating-back">Go to My Storybooks</Link>
                </div>
            </div>
        );

    const hasContent = (book.pages || []).some((p) => (p.text || "").trim() || (p.image_base64 || "").trim());
    if (book.status === "refused" || (book.status === "failed" && !hasContent))
        return (
            <div className="min-h-screen flex items-center justify-center bg-brand-bg px-6" data-testid={`viewer-${book.status}`}>
                <div className="text-center max-w-md bg-white rounded-3xl border border-black/5 soft-shadow p-10">
                    {book.status === "refused" ? <HeartHandshake className="w-10 h-10 text-brand-sage mx-auto" strokeWidth={1.5} /> : <AlertTriangle className="w-10 h-10 text-destructive mx-auto" strokeWidth={1.5} />}
                    <h1 className="font-serif text-3xl mt-5">{book.status === "refused" ? "Let's try a different story" : /review/i.test(book.error || "") ? "Almost there!" : "Something went wrong"}</h1>
                    <p className="text-brand-ink2 mt-3 leading-relaxed" data-testid="viewer-error-message">{book.error}</p>
                    {book.is_paid ? (
                        <>
                            <p className="text-brand-ink2 mt-3">Your payment is recorded. Please contact support for help completing this storybook; you do not need to pay again or start a new preview.</p>
                            <Button onClick={() => navigate("/contact")} className="mt-6 rounded-full bg-brand-sand text-white h-11 px-6" data-testid="viewer-support">Contact support</Button>
                        </>
                    ) : canRetryIllustrations(book) ? (
                        <>
                            <p className="text-sm text-brand-ink2 mt-3">Retrying keeps your story, details, and photos. It's free and doesn&apos;t use another preview.</p>
                            {retryError && <p role="alert" className="text-sm text-destructive mt-3" data-testid="viewer-retry-error">{retryError}</p>}
                            <Button onClick={retryIllustrations} disabled={retrying} className="mt-6 rounded-full bg-brand-sand text-white h-11 px-6 gap-2" data-testid="viewer-retry-generation">
                                {retrying ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />} Retry Illustration Generation
                            </Button>
                            <div className="mt-4 flex flex-wrap items-center justify-center gap-4 text-sm">
                                <Link to="/contact" className="underline text-brand-ink2" data-testid="viewer-support">Contact support</Link>
                                <button type="button" onClick={() => navigate("/create")} className="underline text-brand-ink2" data-testid="viewer-try-again">Start again (uses a new preview)</button>
                            </div>
                        </>
                    ) : (
                        <>
                            <p className="text-sm text-brand-ink2 mt-3">New previews are limited. Starting again is subject to your account&apos;s preview limit.</p>
                            <Button onClick={() => navigate("/create")} className="mt-6 rounded-full bg-brand-sand text-white h-11 px-6" data-testid="viewer-try-again">Start again</Button>
                        </>
                    )}
                </div>
            </div>
        );

    const locked = !book.is_paid || book.is_preview === true;
    const displayBook = draft ? {
        ...book,
        ...draft,
        back_cover_message: draft.occasion !== (book.occasion || "") ? draft.occasion : book.back_cover_message,
    } : book;
    const unsaved = draft && Object.keys(draft).some((key) => draft[key] !== (book[key] || ""));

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
                <BookReader book={displayBook} locked={locked} initialIndex={progress[0]} onIndexChange={(i, n, label) => setProgress([i, n, label])} />
            </div>
            {!book.is_paid && book.status !== "generating" && progress[0] <= (book.pages || []).length && (
                <div className="pb-5 flex flex-col items-center gap-2 px-4" data-testid="repaint-row">
                    <button
                        type="button"
                        onClick={repaintPage}
                        disabled={repainting || book.repainting_page != null || (book.repaint_count || 0) >= 5}
                        data-testid="repaint-page-button"
                        className="inline-flex items-center gap-2 rounded-full border border-white/25 px-5 py-2 text-xs font-medium text-white/70 transition-colors hover:bg-white/10 hover:text-white disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                        {(repainting || book.repainting_page != null) ? (
                            <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Repainting — about a minute…</>
                        ) : (
                            <><RefreshCw className="w-3.5 h-3.5" /> Repaint this illustration{progress[0] === 0 ? " (cover)" : ""} · {Math.max(0, 5 - (book.repaint_count || 0))} left</>
                        )}
                    </button>
                    <button
                        type="button"
                        onClick={recheckAll}
                        disabled={repainting || book.repainting_page != null}
                        data-testid="recheck-button"
                        className="text-[11px] text-white/50 underline underline-offset-2 hover:text-white/80 transition-colors disabled:opacity-40"
                    >
                        Still seeing a mark or issue? Re-check every page automatically
                    </button>
                    {retryError && <p role="alert" className="text-sm text-destructive" data-testid="viewer-repaint-error">{retryError}</p>}
                </div>
            )}
            {book.status === "failed" && (
                <div className="mx-auto mb-4 max-w-4xl w-full px-4" data-testid="viewer-touchup-banner">
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-gold/40 bg-brand-gold/10 px-5 py-4 text-white">
                        <p className="text-sm text-white/90">Almost there! One or more illustrations need a quick touch-up — you can already read your story.</p>
                        <Button onClick={retryIllustrations} disabled={retrying} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-10 px-5 gap-2" data-testid="viewer-retry-generation">
                            {retrying ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />} Retry illustrations — free
                        </Button>
                    </div>
                    {retryError && <p role="alert" className="text-sm text-destructive mt-2 px-2" data-testid="viewer-retry-error">{retryError}</p>}
                </div>
            )}
            {locked && (
                <div className="px-4">
                    <p className="mx-auto max-w-4xl text-white/90 text-sm mb-4" data-testid="preview-limitation">Free preview: your complete {book.page_count}-page storybook. Edit basic details below, then proceed to checkout.</p>
                    <PreviewMetadataEditor key={id} book={book} onDraft={setDraft} onBusy={setSaving} onSaved={(updated) => { setBook(updated); setDraft(null); }} />
                </div>
            )}

            {/* Print order bar */}
            <div className="border-t border-white/10 bg-brand-sageDark px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4 text-white" data-testid="viewer-actionbar">
                {locked ? (
                    <>
                        <p className="text-sm text-white/80">{unsaved ? "Save your preview changes before payment." : `One printed copy with standard shipping: ${priceLabel}.`}</p>
                        <Button disabled={Boolean(unsaved) || saving || price === null} onClick={() => navigate(`/checkout/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-pay-print">
                            <Printer className="w-4 h-4" /> Proceed to checkout
                        </Button>
                    </>
                ) : (
                    <>
                        <p className="text-sm text-white/80">Final review: check every page and your covers. Explicit approval is required before printing.</p>
                        <div className="flex flex-wrap items-center gap-4">
                            <Link to="/contact" className="text-sm text-white underline" data-testid="viewer-request-changes">Request changes</Link>
                            <Button onClick={() => navigate(`/print/${id}`)} className="rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 h-11 px-6 gap-2" data-testid="viewer-print">
                                <Printer className="w-4 h-4" /> Approve & complete print order
                            </Button>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
