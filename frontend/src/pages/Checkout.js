import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { tierForPages, CUSTOM_PRAYER_PRICE, bookPrice, money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Loader2, Lock, ShieldCheck, FileDown, Images, Printer } from "lucide-react";
import { toast } from "sonner";

export default function Checkout() {
    const { id } = useParams();
    const [params] = useSearchParams();
    const navigate = useNavigate();
    const [book, setBook] = useState(null);
    const [paying, setPaying] = useState(false);

    useEffect(() => {
        api.get(`/storybooks/${id}`).then(({ data }) => setBook(data)).catch(() => navigate("/dashboard"));
    }, [id, navigate]);

    useEffect(() => {
        if (params.get("cancelled")) toast.info("Payment cancelled — your storybook is still saved.");
    }, [params]);

    const pay = async () => {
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
            <PageShell eyebrow="Checkout" title="Already unlocked" intro="This storybook has been purchased. Head to your print options." testId="checkout-page">
                <Link to={`/download/${id}`}><Button className="rounded-full bg-brand-sage text-white h-11 px-6" data-testid="checkout-go-download">Go to print options</Button></Link>
            </PageShell>
        );
    }

    const tier = tierForPages(book.page_count);
    const total = bookPrice(book);

    return (
        <PageShell wide eyebrow="Secure checkout" title="Unlock your storybook"
            intro="Pay once to unlock printed-storybook ordering from your account. You'll be redirected to Stripe's secure checkout."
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
                        <div className="flex gap-3"><Printer className="w-5 h-5 text-brand-sand shrink-0" /> Printed storybook order access from your account after checkout.</div>
                        <div className="flex gap-3"><FileDown className="w-5 h-5 text-brand-sand shrink-0" /> Print-ready files stay available in your library after purchase.</div>
                        <div className="flex gap-3 sm:col-span-2"><Images className="w-5 h-5 text-brand-sand shrink-0" /> Reorder printed copies any time from your library.</div>
                    </div>
                </div>

                <div className="bg-brand-sageDark text-white rounded-2xl p-7 soft-shadow" data-testid="order-summary">
                    <h2 className="font-serif text-2xl font-medium">Order summary</h2>
                    <dl className="mt-5 space-y-3 text-sm">
                        <div className="flex justify-between"><dt>{tier.name} · {tier.pages} pages unlock charge</dt><dd data-testid="summary-tier-price">{money(tier.price)}</dd></div>
                        {book.custom_prayer && (
                            <div className="flex justify-between"><dt>Custom prayer page</dt><dd data-testid="summary-addon-price">+{money(CUSTOM_PRAYER_PRICE)}</dd></div>
                        )}
                        <div className="flex justify-between border-t border-white/15 pt-3 text-base font-semibold">
                            <dt>Pay now</dt><dd data-testid="summary-total">{money(total)}</dd>
                        </div>
                    </dl>
                    <p className="text-xs text-white/60 mt-2">Taxes, if applicable, are calculated at checkout.</p>
                    <div className="mt-4 rounded-xl border border-white/15 bg-white/5 p-3 text-xs text-white/80">
                        <p className="uppercase tracking-[0.15em] text-white/65">After checkout</p>
                        <p className="mt-1">Printed storybook price for this size is {money(tier.printPrice)} and includes standard shipping.</p>
                    </div>
                    <Button onClick={pay} disabled={paying} className="mt-6 w-full h-12 rounded-full bg-brand-gold text-brand-ink hover:bg-brand-gold/90 text-base gap-2" data-testid="pay-button">
                        {paying ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4" />}
                        Pay &amp; Print · {money(total)}
                    </Button>
                    <p className="mt-4 flex items-center gap-2 text-xs text-white/70"><ShieldCheck className="w-4 h-4" /> Secured by Stripe. We never see your card details.</p>
                    <p className="mt-2 text-xs text-white/60">By purchasing you agree to our <Link to="/terms" className="underline">Terms</Link> and <Link to="/refund-policy" className="underline">Refund Policy</Link>.</p>
                </div>
            </div>
        </PageShell>
    );
}
