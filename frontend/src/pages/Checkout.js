import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { STORYBOOK, isCurrentStorybookFormat, money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Loader2, ShieldCheck, Printer } from "lucide-react";
import { toast } from "sonner";

export default function Checkout() {
    const { id } = useParams();
    const [params] = useSearchParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [paying, setPaying] = useState(false);
    const [pricing, setPricing] = useState(null);
    const [pricingError, setPricingError] = useState(false);

    useEffect(() => {
        api.get(`/storybooks/${id}`).then(({ data }) => setBook(data)).catch(() => navigate("/dashboard"));
    }, [id, navigate]);

    const loadPricing = () => {
        setPricingError(false);
        api.get("/pricing").then(({ data }) => {
            const tier = data.tiers?.find((t) => t.id === STORYBOOK.id);
            if (!tier || !Number.isInteger(tier.print_amount) || tier.print_amount <= 0) throw new Error("Invalid price");
            setPricing(tier);
        }).catch(() => { setPricing(null); setPricingError(true); });
    };
    useEffect(() => { loadPricing(); }, []);

    useEffect(() => {
        if (params.get("cancelled")) toast.info("Payment cancelled — your storybook is still saved.");
    }, [params]);

    const pay = async () => {
        if (!pricing) return;
        setPaying(true);
        try {
            const { data } = await api.post("/payments/checkout", { storybook_id: id, origin_url: window.location.origin });
            window.location.href = data.checkout_url;
        } catch (err) {
            toast.error(formatApiErrorDetail(err));
            setPaying(false);
        }
    };

    if (!book)
        return (
            <PageShell eyebrow="Checkout" title="Loading your order…" testId="checkout-page">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </PageShell>
        );

    if (book.is_paid) {
        return (
            <PageShell eyebrow="Checkout" title="Payment complete" intro="Review the completed storybook and approve it before printing." testId="checkout-page">
                <Link to={`/book/${id}`}><Button className="rounded-full bg-brand-sage text-white h-11 px-6">Review completed storybook</Button></Link>
            </PageShell>
        );
    }

    const total = pricing ? pricing.print_amount / 100 : null;
    const legacyFormat = !isCurrentStorybookFormat(book);

    return (
        <PageShell wide eyebrow="Secure checkout" title="Pay & Print"
            intro="Pay for one printed storybook, including standard shipping. Your complete book is already available in the free preview. Review and approve the finished book before placing your print order."
            testId="checkout-page">
            <div className="grid lg:grid-cols-[1.1fr_0.9fr] gap-8 items-start">
                <div className="bg-white rounded-2xl border border-black/5 soft-shadow overflow-hidden">
                    <div className="grid sm:grid-cols-[180px_1fr]">
                        <div className="bg-brand-bgAlt aspect-[3/4] sm:aspect-auto">
                            {book.cover_image && <img src={book.cover_image} alt="cover" className="w-full h-full object-cover" />}
                        </div>
                        <div className="p-6">
                            <p className="text-xs tracking-[0.2em] uppercase text-brand-sage font-medium">{book.occasion}</p>
                            <h2 className="font-serif text-3xl font-medium mt-1 leading-tight" data-testid="checkout-title">{book.title}</h2>
                            <p className="text-sm text-brand-ink2 mt-1">For {book.recipient_name} · {book.page_count} pages · {book.art_style}</p>
                            <Link to={`/preview/${id}`} className="inline-block mt-4 text-sm underline text-brand-ink2 hover:text-brand-ink" data-testid="checkout-back-preview">
                                Back to preview
                            </Link>
                        </div>
                    </div>
                    <div className="border-t border-black/5 p-6 grid sm:grid-cols-2 gap-4 text-sm text-brand-ink2">
                        <div className="flex gap-3 sm:col-span-2"><Printer className="w-5 h-5 text-brand-sand shrink-0" /> One printed copy with standard shipping. Review and approve the completed book after payment.</div>
                    </div>
                </div>

                <div className="bg-brand-sageDark text-white rounded-2xl p-7 soft-shadow" data-testid="order-summary">
                    <h2 className="font-serif text-2xl font-medium">Order summary</h2>
                    <dl className="mt-5 space-y-3 text-sm">
                        <div className="flex justify-between"><dt>{STORYBOOK.name} · {STORYBOOK.pages} pages · one printed copy</dt><dd data-testid="summary-tier-price">{total === null ? "Loading…" : money(total)}</dd></div>
                        <div className="flex justify-between border-t border-white/15 pt-3 text-base font-semibold">
                            <dt>Pay now</dt><dd data-testid="summary-total">{total === null ? "—" : money(total)}</dd>
                        </div>
                    </dl>
                    <p className="text-xs text-white/60 mt-2">Taxes, if applicable, are calculated at checkout.</p>
                    <p className="mt-4 text-xs text-white/80">Standard shipping is included. Provide your shipping address after checkout to place your order.</p>
                    {pricingError && <p className="mt-3 text-sm" role="alert">Pricing is unavailable. <button type="button" onClick={loadPricing} className="underline">Retry</button></p>}
                    {legacyFormat && (
                        <p className="mt-4 rounded-xl bg-white/10 p-3 text-xs text-white" data-testid="checkout-legacy-format">
                            This storybook uses an earlier {book.page_count}-page format we no longer print. Create a new {STORYBOOK.pages}-page {STORYBOOK.name} to order a printed copy.
                        </p>
                    )}
                    <Button onClick={pay} disabled={paying || legacyFormat || !pricing} className="mt-6 w-full h-12 rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 text-base gap-2" data-testid="pay-button">
                        {paying ? <Loader2 className="w-4 h-4 animate-spin" /> : <Printer className="w-4 h-4" />}
                        Pay & Print
                    </Button>
                    <p className="mt-4 flex items-center gap-2 text-xs text-white/70"><ShieldCheck className="w-4 h-4" /> Secured by Stripe. We never see your card details.</p>
                    <p className="mt-2 text-xs text-white/60">By purchasing you agree to our <Link to="/terms" className="underline">Terms</Link> and <Link to="/refund-policy" className="underline">Refund Policy</Link>.</p>
                </div>
            </div>
        </PageShell>
    );
}
