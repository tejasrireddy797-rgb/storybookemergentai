import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import PageShell from "@/components/PageShell";
import StorybookImage from "../components/StorybookImage";
import api, { formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Loader2, Mail, MailOpen, Receipt, ShieldAlert, Users, BookOpen, DollarSign, CheckCircle2, RefreshCw, Send, Check } from "lucide-react";
import { toast } from "sonner";

const TABS = [
    ["messages", "Contact messages", Mail],
    ["orders", "Orders", Receipt],
    ["print-orders", "Print fulfillment", BookOpen],
    ["pricing", "Pricing", DollarSign],
    ["flagged", "Flagged stories", ShieldAlert],
];
const ADMIN_PAGE_SIZE = 100;

const fmt = (iso) => (iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—");

function Stats({ stats }) {
    const cards = [
        [Users, "Customers", stats.users],
        [BookOpen, "Storybooks", stats.storybooks],
        [Receipt, "Paid orders", stats.paid_orders],
        [DollarSign, "Revenue", money(stats.revenue)],
        [Mail, "Unread messages", stats.unread_messages],
        [ShieldAlert, "Needs review", stats.flagged],
    ];
    return (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3" data-testid="admin-stats">
            {cards.map(([Icon, label, val]) => (
                <div key={label} className="bg-white rounded-2xl border border-black/5 soft-shadow p-4">
                    <Icon className="w-4 h-4 text-brand-sage" />
                    <p className="font-serif text-3xl mt-2" data-testid={`stat-${label.toLowerCase().replace(/ /g, "-")}`}>{val}</p>
                    <p className="text-xs text-brand-ink2 mt-0.5">{label}</p>
                </div>
            ))}
        </div>
    );
}

function Messages({ items, reload }) {
    const [drafts, setDrafts] = useState({});
    const [busy, setBusy] = useState("");
    const update = async (m, body) => {
        try {
            await api.patch(`/admin/messages/${m.id}`, body);
            reload();
        } catch (err) { toast.error(formatApiErrorDetail(err)); }
    };
    const reply = async (m) => {
        setBusy(`reply-${m.id}`);
        try {
            await api.post(`/admin/messages/${m.id}/replies`, { text: drafts[m.id] });
            setDrafts((d) => ({ ...d, [m.id]: "" }));
            toast.success("Reply sent to customer.");
            reload();
        } catch (err) { toast.error(formatApiErrorDetail(err)); }
        finally { setBusy(""); }
    };
    const resolve = async (m) => {
        setBusy(`resolve-${m.id}`);
        try {
            await api.patch(`/admin/messages/${m.id}`, { resolved: true });
            toast.success("Ticket marked as resolved.");
            reload();
        } catch (err) { toast.error(formatApiErrorDetail(err)); }
        finally { setBusy(""); }
    };
    if (!items.length) return <p className="text-brand-ink2 py-10 text-center" data-testid="admin-empty">No messages yet.</p>;
    return (
        <div className="space-y-3">
            {items.map((m) => (
                <div key={m.id} className={`bg-white rounded-2xl border p-5 ${m.read ? "border-black/5 opacity-75" : "border-brand-gold/60 soft-shadow"}`} data-testid={`admin-message-${m.id}`}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                            <p className="font-medium">{m.name} <span className="text-brand-ink2 font-normal">· {m.email}</span></p>
                            {m.subject && <p className="font-serif text-xl mt-0.5">{m.subject}</p>}
                            <span className={`inline-block mt-2 px-2 py-0.5 rounded-full text-xs ${m.resolved ? "bg-brand-sage/15 text-brand-sageDark" : "bg-brand-gold/25 text-brand-sandDark"}`}>
                                {m.resolved ? "Resolved" : "Open"}
                            </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-2 text-xs text-brand-ink2">
                            {fmt(m.created_at)}
                            <Button size="sm" variant="outline" className="rounded-full h-8 gap-1.5" onClick={() => update(m, { read: !m.read })} data-testid={`admin-message-toggle-${m.id}`}>
                                {m.read ? <Mail className="w-3.5 h-3.5" /> : <MailOpen className="w-3.5 h-3.5" />} {m.read ? "Mark unread" : "Mark read"}
                            </Button>
                        </div>
                    </div>
                    <p className="mt-3 text-sm text-brand-ink2 whitespace-pre-wrap leading-relaxed">{m.message}</p>
                    <p className="mt-2 text-xs text-brand-sageDark">{m.resolved ? `Resolved · ${fmt(m.resolved_at)}` : "Open"}</p>
                    {(m.replies || []).map((r, index) => (
                        <div key={index} className="mt-3 border-l-2 border-brand-sage pl-3">
                            <p className="text-xs text-brand-ink2">Sent reply · {fmt(r.sent_at)}</p>
                            <p className="text-sm whitespace-pre-wrap">{r.text}</p>
                        </div>
                    ))}
                    {!m.resolved && (
                        <>
                            <label className="block mt-4 text-sm font-medium" htmlFor={`reply-${m.id}`}>Reply by email</label>
                            <textarea 
                                id={`reply-${m.id}`} 
                                maxLength={10000} 
                                rows={3} 
                                className="mt-1 w-full rounded-xl border p-3 text-sm" 
                                value={drafts[m.id] || ""} 
                                onChange={(e) => setDrafts((d) => ({ ...d, [m.id]: e.target.value }))}
                                placeholder="Type your reply here..."
                            />
                            <div className="flex gap-2 mt-3">
                                <Button 
                                    size="sm"
                                    className="bg-brand-sage text-white hover:bg-brand-sageDark rounded-full gap-1.5"
                                    disabled={!!busy || !drafts[m.id]?.trim()} 
                                    onClick={() => reply(m)} 
                                    data-testid={`admin-message-reply-${m.id}`}
                                >
                                    {busy === `reply-${m.id}` ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                                    Send reply
                                </Button>
                                <Button 
                                    size="sm"
                                    variant="outline"
                                    className="rounded-full gap-1.5"
                                    disabled={!!busy}
                                    onClick={() => resolve(m)}
                                    data-testid={`admin-message-resolve-${m.id}`}
                                >
                                    {busy === `resolve-${m.id}` ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
                                    Resolve
                                </Button>
                            </div>
                        </>
                    )}
                </div>
            ))}
        </div>
    );
}

function Pricing({ value, reload }) {
    const [amount, setAmount] = useState("");
    const [busy, setBusy] = useState(false);
    useEffect(() => { setAmount(String(value?.tiers?.[0]?.print_amount ?? "")); }, [value]);
    const save = async (e) => {
        e.preventDefault();
        const cents = Number(amount);
        if (!/^\d+$/.test(amount) || !Number.isInteger(cents) || cents < 50 || cents > 999999) {
            toast.error("Enter a whole number from 50 to 999999 cents.");
            return;
        }
        setBusy(true);
        try {
            await api.put("/admin/pricing", { print_amount: cents });
            toast.success("Price updated for future checkouts.");
            reload();
        } catch (err) { toast.error(formatApiErrorDetail(err)); }
        finally { setBusy(false); }
    };
    return (
        <form onSubmit={save} className="bg-white rounded-2xl border p-6 max-w-xl" data-testid="admin-pricing-form">
            <h2 className="font-serif text-2xl">Storybook · 20 pages</h2>
            <p className="mt-2 text-sm text-brand-ink2">Only the USD retail price is editable. One printed copy and standard shipping remain included; the page count and print SKU do not change.</p>
            <label htmlFor="print-amount" className="block mt-5 text-sm">Shipping-inclusive price (USD cents)</label>
            <input id="print-amount" type="number" min="50" max="999999" step="1" required className="mt-2 rounded-lg border p-3 w-full" value={amount} onChange={(e) => setAmount(e.target.value)} />
            <Button type="submit" disabled={busy || !value?.tiers} className="mt-4">{busy ? "Saving…" : "Save price"}</Button>
        </form>
    );
}

function PrintOrders({ items }) {
    if (!items.length) return <p className="py-10 text-center text-brand-ink2">No print orders yet.</p>;
    return <div className="space-y-3">{items.map((o) => (
        <div key={o.id} className="bg-white rounded-2xl border p-5" data-testid={`admin-print-order-${o.id}`}>
            <p className="font-medium">{o.orderId || o.order_id || o.id} · {o.status}</p>
            <p className="mt-1 text-sm text-brand-ink2">{o.customer?.name} · {o.customer?.email || o.email} · {fmt(o.createdAt || o.created_at)}</p>
            <p className="mt-2 text-sm">Provider: {o.provider || "—"} · Provider order: {o.rpiOrderId || o.rpi_order_id || "Pending"}</p>
            <p className="text-sm">Print approval: {o.approved_for_print ? `Approved ${fmt(o.approved_at)}` : "Not approved"}</p>
            <p className="mt-1 text-sm text-brand-ink2">{o.statusMessage || o.status_message}</p>
            {Object.keys(o.trackingInfo || o.tracking_info || {}).length > 0 && <pre className="mt-2 text-xs whitespace-pre-wrap break-all">Tracking: {JSON.stringify(o.trackingInfo || o.tracking_info, null, 2)}</pre>}
        </div>
    ))}</div>;
}

function Orders({ items }) {
    if (!items.length) return <p className="text-brand-ink2 py-10 text-center" data-testid="admin-empty">No orders yet.</p>;
    return (
        <div className="bg-white rounded-2xl border border-black/5 soft-shadow overflow-x-auto">
            <table className="w-full text-sm" data-testid="admin-orders-table">
                <thead className="text-[11px] tracking-[0.15em] uppercase text-brand-sage border-b border-black/5">
                    <tr>{["Date", "Customer", "Storybook", "Package", "Total", "Status"].map((h) => <th key={h} className="text-left px-4 py-3 font-medium">{h}</th>)}</tr>
                </thead>
                <tbody>
                    {items.map((o) => (
                        <tr key={o.id} className="border-b border-black/5 last:border-0" data-testid={`admin-order-${o.id}`}>
                            <td className="px-4 py-3 text-brand-ink2 whitespace-nowrap">{fmt(o.created_at)}</td>
                            <td className="px-4 py-3">{o.customer?.name}<br /><span className="text-xs text-brand-ink2">{o.customer?.email}</span></td>
                            <td className="px-4 py-3 font-serif text-base">{o.storybook_title}</td>
                            <td className="px-4 py-3 text-brand-ink2">{o.tier_name}{o.addons?.length ? " + prayer" : ""}</td>
                            <td className="px-4 py-3 font-medium">{money(o.amount)}</td>
                            <td className="px-4 py-3"><span className={`px-2 py-0.5 rounded-full text-xs capitalize ${o.status === "paid" ? "bg-brand-sage/15 text-brand-sageDark" : "bg-black/5 text-brand-ink2"}`}>{o.status}</span></td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function Flagged({ items, reload }) {
    const [busy, setBusy] = useState("");
    const [imageRevisions, setImageRevisions] = useState({});
    const review = async (b) => {
        await api.patch(`/admin/flagged/${b.id}`, { reviewed: !b.reviewed });
        reload();
    };
    const regen = async (b, page) => {
        setBusy(`${b.id}-${page}`);
        try {
            const { data } = await api.post(`/admin/flagged/${b.id}/regenerate/${page}`, {}, { timeout: 180000 });
            const imageKey = `${b.id}-${page}`;
            setImageRevisions((current) => ({ ...current, [imageKey]: (current[imageKey] || 0) + 1 }));
            toast[data.review?.ok ? "success" : "warning"](data.review?.ok ? "Illustration regenerated and passed review." : `Regenerated but still flagged: ${(data.review?.issues || []).join(", ")}`);
            reload();
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally { setBusy(""); }
    };
    if (!items.length) return <p className="text-brand-ink2 py-10 text-center" data-testid="admin-empty">Nothing flagged — every story passed.</p>;
    return (
        <div className="space-y-3">
            {items.map((b) => {
                const openFlags = (b.review_flags || []).filter((f) => !f.resolved);
                const kind = b.status === "refused" ? "Declined by content policy" : b.status === "failed" ? "Generation failed" : "Illustration needs review";
                const kindCls = b.status === "refused" ? "bg-brand-gold/25 text-brand-sandDark" : b.status === "failed" ? "bg-destructive/10 text-destructive" : "bg-brand-sky/30 text-brand-ink";
                return (
                    <div key={b.id} className={`bg-white rounded-2xl border p-5 ${b.reviewed ? "border-black/5 opacity-75" : "border-destructive/40 soft-shadow"}`} data-testid={`admin-flagged-${b.id}`}>
                        <div className="flex flex-wrap items-start justify-between gap-3">
                            <div>
                                <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${kindCls}`} data-testid={`admin-flagged-kind-${b.id}`}>{kind}</span>
                                <p className="font-serif text-xl mt-2">{b.title || `For ${b.recipient_name}`} · {b.occasion}</p>
                                <p className="text-xs text-brand-ink2">{b.customer?.name} · {b.customer?.email} · {fmt(b.created_at)}</p>
                            </div>
                            <div className="flex gap-2">
                                {b.status === "ready" && <Link to={`/preview/${b.id}`} className="text-sm text-brand-ink2 hover:text-brand-ink self-center">View</Link>}
                                <Button size="sm" variant="outline" className="rounded-full h-8 gap-1.5" onClick={() => review(b)} data-testid={`admin-flagged-toggle-${b.id}`}>
                                    <CheckCircle2 className="w-3.5 h-3.5" /> {b.reviewed ? "Reopen" : "Mark reviewed"}
                                </Button>
                            </div>
                        </div>
                        {b.error && <p className="mt-3 text-sm text-brand-ink2 leading-relaxed"><span className="font-medium text-brand-ink">Reason:</span> {b.error}</p>}
                        {b.details && <p className="mt-2 text-sm text-brand-ink2"><span className="font-medium text-brand-ink">Customer details:</span> {b.details}</p>}
                        {openFlags.length > 0 && (
                            <div className="mt-4 grid sm:grid-cols-2 lg:grid-cols-3 gap-3" data-testid={`admin-flag-list-${b.id}`}>
                                {openFlags.map((f) => (
                                    <div key={f.page} className="rounded-xl border border-black/5 overflow-hidden bg-brand-bgAlt">
                                        {b.flagged_images?.[String(f.page)] && <StorybookImage key={imageRevisions[`${b.id}-${f.page}`] || 0} src={b.flagged_images[String(f.page)]} alt="" className="w-full h-36 object-cover" />}
                                        <div className="p-3">
                                            <p className="text-xs font-medium">{f.page === 0 ? "Cover" : `Page ${f.page}`}{f.regenerated ? " · auto-retried" : ""}</p>
                                            <p className="text-xs text-brand-ink2 mt-1">{(f.issues || []).join("; ")}</p>
                                            <Button size="sm" className="mt-2 h-8 rounded-full bg-brand-sage text-white gap-1.5" disabled={!!busy} onClick={() => regen(b, f.page)} data-testid={`admin-flagged-regen-${b.id}-${f.page}`}>
                                                {busy === `${b.id}-${f.page}` ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />} Regenerate
                                            </Button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                );
            })}
        </div>
    );
}

export default function Admin() {
    const [tab, setTab] = useState("messages");
    const [stats, setStats] = useState(null);
    const [data, setData] = useState({});
    const [pages, setPages] = useState({});
    const offsets = useRef({});
    const busy = useRef(new Set());

    const load = async (which = tab, append = false) => {
        if (busy.current.has(which)) return;
        busy.current.add(which);
        setPages((current) => ({ ...current, [which]: { ...current[which], loading: true, error: "" } }));
        try {
            const getItems = async () => {
                if (which === "pricing") return (await api.get("/admin/pricing")).data;
                const items = [];
                let offset = append ? offsets.current[which] || 0 : 0;
                const target = append ? offset + ADMIN_PAGE_SIZE : Math.max(ADMIN_PAGE_SIZE, offsets.current[which] || 0);
                let hasMore;
                do {
                    const { data: batch } = await api.get(`/admin/${which}`, { params: { limit: ADMIN_PAGE_SIZE, offset } });
                    items.push(...batch);
                    offset += batch.length;
                    hasMore = batch.length === ADMIN_PAGE_SIZE;
                } while (!append && hasMore && offset < target);
                offsets.current[which] = offset;
                setPages((current) => ({ ...current, [which]: { ...current[which], hasMore } }));
                return items;
            };
            const [items, summary] = await Promise.all([
                getItems(),
                append ? Promise.resolve(null) : api.get("/admin/stats").catch((err) => {
                    toast.error(formatApiErrorDetail(err));
                    return null;
                }),
            ]);
            if (summary) setStats(summary.data);
            setData((current) => {
                const value = append
                    ? [...new Map([...(current[which] || []), ...items].map((item) => [item.id, item])).values()]
                    : items;
                return { ...current, [which]: value };
            });
        } catch (err) {
            const error = formatApiErrorDetail(err);
            setPages((current) => ({ ...current, [which]: { ...current[which], error } }));
            toast.error(error);
        } finally {
            busy.current.delete(which);
            setPages((current) => ({ ...current, [which]: { ...current[which], loading: false } }));
        }
    };

    useEffect(() => { load(tab); }, [tab]); // eslint-disable-line react-hooks/exhaustive-deps

    const items = data[tab] || [];
    return (
        <PageShell wide eyebrow="Admin" title="Stories We Wrote dashboard" intro="Support tickets, orders, pricing, and stories that need a human look." testId="admin-page">
            {stats && <Stats stats={stats} />}
            <div className="mt-10 flex flex-wrap gap-2 border-b border-black/5 pb-3" data-testid="admin-tabs">
                {TABS.map(([id, label, Icon]) => (
                    <button key={id} onClick={() => setTab(id)} data-testid={`admin-tab-${id}`}
                        className={`inline-flex items-center gap-2 px-4 h-10 rounded-full text-sm font-medium transition-colors ${tab === id ? "bg-brand-sageDark text-white" : "text-brand-ink2 hover:text-brand-ink"}`}>
                        <Icon className="w-4 h-4" /> {label}
                    </button>
                ))}
                <Link to="/dashboard" className="ml-auto text-sm text-brand-ink2 hover:text-brand-ink self-center">My storybooks →</Link>
            </div>
            <div className="mt-6" data-testid={`admin-panel-${tab}`}>
                {pages[tab]?.loading && !data[tab] ? <Loader2 className="w-6 h-6 animate-spin text-brand-sand" /> :
                    tab === "messages" ? <Messages items={items} reload={() => load("messages")} /> :
                    tab === "orders" ? <Orders items={items} /> :
                    tab === "pricing" ? <Pricing value={data.pricing} reload={() => load("pricing")} /> :
                    tab === "print-orders" ? <PrintOrders items={items} /> :
                    <Flagged items={items} reload={() => load("flagged")} />}
                {pages[tab]?.error && <p role="alert" className="mt-6 text-destructive">{pages[tab].error}</p>}
                {tab !== "pricing" && (pages[tab]?.hasMore || pages[tab]?.error) && (
                    <Button onClick={() => load(tab, true)} disabled={pages[tab]?.loading} variant="outline" className="mt-6 rounded-full" data-testid={`admin-load-more-${tab}`}>
                        {pages[tab]?.loading ? "Loading…" : pages[tab]?.error ? "Retry loading" : "Load more"}
                    </Button>
                )}
            </div>
        </PageShell>
    );
}
