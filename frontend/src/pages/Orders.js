import { Link } from "react-router-dom";
import PageShell from "@/components/PageShell";
import usePaginatedList from "../hooks/usePaginatedList";
import { money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Loader2, Receipt } from "lucide-react";

const STATUS_STYLE = {
    paid: "bg-brand-sage/15 text-brand-sageDark",
    initiated: "bg-brand-gold/20 text-brand-sandDark",
    failed: "bg-destructive/10 text-destructive",
    expired: "bg-black/5 text-brand-ink2",
    refunded: "bg-brand-sky/20 text-brand-ink",
};

export default function Orders() {
    const { items: orders, hasMore, loading, error, loadMore } = usePaginatedList("/orders");

    return (
        <PageShell wide eyebrow="Your purchases" title="My Orders" intro="Your storybook purchases and printed orders." testId="orders-page">
            {orders === null ? (
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            ) : orders.length === 0 ? (
                <div className="text-center py-20 border border-dashed border-brand-sandLight rounded-3xl bg-white/50" data-testid="orders-empty">
                    <Receipt className="w-10 h-10 text-brand-sandLight mx-auto mb-4" strokeWidth={1.5} />
                    <h2 className="font-serif text-3xl font-medium">No orders yet</h2>
                    <p className="text-brand-ink2 mt-2 mb-6">Preview a storybook, then Pay & Print to see your order here.</p>
                    <Link to="/dashboard"><Button className="rounded-full bg-brand-sage text-white h-11 px-7" data-testid="orders-go-library">My Storybooks</Button></Link>
                </div>
            ) : (
                <div className="bg-white rounded-2xl border border-black/5 soft-shadow overflow-hidden" data-testid="orders-table">
                    <div className="hidden md:grid grid-cols-[1.6fr_1fr_0.8fr_0.7fr_0.8fr] gap-4 px-6 py-3 text-[11px] tracking-[0.2em] uppercase text-brand-sage font-medium border-b border-black/5">
                        <span>Storybook</span><span>Date</span><span>Total</span><span>Status</span><span></span>
                    </div>
                    {orders.map((o) => (
                        <div key={o.id} className="grid md:grid-cols-[1.6fr_1fr_0.8fr_0.7fr_0.8fr] gap-2 md:gap-4 px-6 py-5 border-b border-black/5 last:border-0 items-center"
                            data-testid={`order-row-${o.id}`}>
                            <div>
                                <p className="font-serif text-xl font-medium leading-snug">{o.storybook_title || "Storybook"}</p>
                                <p className="text-xs text-brand-ink2 mt-0.5">{o.tier_name} · {o.page_count} pages{o.addons?.length ? " · + custom prayer" : ""} · #{o.id.slice(-6).toUpperCase()}</p>
                            </div>
                            <span className="text-sm text-brand-ink2">{new Date(o.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })}</span>
                            <span className="font-medium" data-testid={`order-amount-${o.id}`}>{money(o.amount)}</span>
                            <span className={`inline-flex w-fit px-2.5 py-1 rounded-full text-xs font-medium capitalize ${STATUS_STYLE[o.status] || STATUS_STYLE.expired}`}
                                data-testid={`order-status-${o.id}`}>
                                {o.status === "initiated" ? "Pending" : o.status}
                            </span>
                            <div className="md:text-right">
                                {o.status === "paid" ? (
                                    <Link to={`/print/${o.storybook_id}`}>
                                        <Button size="sm" className="rounded-full bg-brand-sage text-white" data-testid={`order-print-${o.id}`}>Print order</Button>
                                    </Link>
                                ) : o.status === "initiated" ? (
                                    <Link to={`/checkout/${o.storybook_id}`}>
                                        <Button size="sm" variant="outline" className="rounded-full" data-testid={`order-resume-${o.id}`}>Complete</Button>
                                    </Link>
                                ) : null}
                            </div>
                        </div>
                    ))}
                </div>
            )}
            {error && <p role="alert" className="mt-6 text-destructive">{error}</p>}
            {orders !== null && (hasMore || error) && (
                <Button onClick={loadMore} disabled={loading} variant="outline" className="mt-6 rounded-full" data-testid="orders-load-more">
                    {loading ? "Loading…" : error ? "Retry loading" : "Load more orders"}
                </Button>
            )}
        </PageShell>
    );
}
