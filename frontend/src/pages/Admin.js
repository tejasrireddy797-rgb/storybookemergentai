import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Loader2, Mail, MailOpen, Receipt, ShieldAlert, Users, BookOpen, DollarSign, CheckCircle2, RefreshCw, Tag } from "lucide-react";
import { toast } from "sonner";

const TABS = [
    ["messages", "Contact messages", Mail],
    ["orders", "Orders", Receipt],
    ["flagged", "Flagged stories", ShieldAlert],
    ["pricing", "Pricing", Tag],
];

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
    const toggle = async (m) => {
        await api.patch(`/admin/messages/${m.id}`, { read: !m.read });
        reload();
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
                            <Button size="sm" variant="outline" className="rounded-full h-8 gap-1.5" onClick={() => toggle(m)} data-testid={`admin-message-toggle-${m.id}`}>
                                {m.read ? <Mail className="w-3.5 h-3.5" /> : <MailOpen className="w-3.5 h-3.5" />} {m.read ? "Mark unread" : "Mark read"}
                            </Button>
                            <Button size="sm" variant="outline" className="rounded-full h-8" onClick={async () => {
                                await api.patch(`/admin/messages/${m.id}`, { resolved: !m.resolved });
                                reload();
                            }} data-testid={`admin-message-resolve-${m.id}`}>
                                {m.resolved ? "Reopen ticket" : "Mark resolved"}
                            </Button>
                        </div>
                    </div>
                    <p className="mt-3 text-sm text-brand-ink2 whitespace-pre-wrap leading-relaxed">{m.message}</p>
                </div>
            ))}
        </div>
    );
}

function PricingEditor({ pricing, reload }) {
    const [price, setPrice] = useState("");
    const [saving, setSaving] = useState(false);
    useEffect(() => {
        setPrice(String(pricing?.tiers?.[0]?.price ?? ""));
    }, [pricing]);
    const save = async (event) => {
        event.preventDefault();
        setSaving(true);
        try {
            await api.put("/admin/pricing", { storybook_price: Number(price) });
            toast.success("Pricing updated.");
            reload();
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally {
            setSaving(false);
        }
    };
    return (
        <form onSubmit={save} className="max-w-xl bg-white rounded-2xl border border-black/5 soft-shadow p-6" data-testid="admin-pricing-form">
            <h2 className="font-serif text-2xl">Storybook price</h2>
            <p className="text-sm text-brand-ink2 mt-1">This amount is used for public pricing, checkout, and print orders.</p>
            <label htmlFor="admin-storybook-price" className="block text-sm font-medium mt-5">Price (USD)</label>
            <div className="flex gap-3 mt-2">
                <input id="admin-storybook-price" type="number" min="0.01" max="9999.99" step="0.01" required
                    value={price} onChange={(event) => setPrice(event.target.value)}
                    className="h-11 w-full rounded-xl border border-black/10 px-3" data-testid="admin-pricing-input" />
                <Button type="submit" disabled={saving} className="rounded-full bg-brand-sage text-white h-11 px-6" data-testid="admin-pricing-save">
                    {saving ? "Saving…" : "Save price"}
                </Button>
            </div>
        </form>
    );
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
    const review = async (b) => {
        await api.patch(`/admin/flagged/${b.id}`, { reviewed: !b.reviewed });
        reload();
    };
    const regen = async (b, page) => {
        setBusy(`${b.id}-${page}`);
        try {
            const { data } = await api.post(`/admin/flagged/${b.id}/regenerate/${page}`, {}, { timeout: 180000 });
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
                                        {b.flagged_images?.[String(f.page)] && <img src={b.flagged_images[String(f.page)]} alt="" className="w-full h-36 object-cover" />}
                                        <div className="p-3">
                                            <p className="text-xs font-medium">{f.page === 0 ? "Cover" : `Page ${f.page}`}{f.regenerated ? " · auto-retried" : ""}</p>
                                            <p className="text-xs text-brand-ink2 mt-1">{(f.issues || []).join("; ")}</p>
                                            <Button size="sm" className="mt-2 h-8 rounded-full bg-brand-sage text-white gap-1.5" disabled={!!busy} onClick={() => regen(b, f.page)} data-testid={`admin-regen-${b.id}-${f.page}`}>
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
    const [pricing, setPricing] = useState(null);
    const [loading, setLoading] = useState(false);

    const load = async (which = tab) => {
        setLoading(true);
        try {
            const requests = [api.get("/admin/stats")];
            requests.push(which === "pricing" ? api.get("/admin/pricing") : api.get(`/admin/${which}`));
            const [{ data: s }, { data: items }] = await Promise.all(requests);
            setStats(s);
            if (which === "pricing") setPricing(items);
            else setData((d) => ({ ...d, [which]: items }));
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally {
            setLoading(false);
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
                        className={`inline-flex items-center gap-2 px-4 h-10 rounded-full text-sm font-medium transition-colors ${tab === id ? "bg-brand-sageDark text-white" : "text-brand-ink2 hover:bg-black/5"}`}>
                        <Icon className="w-4 h-4" /> {label}
                    </button>
                ))}
                <Link to="/dashboard" className="ml-auto text-sm text-brand-ink2 hover:text-brand-ink self-center">My storybooks →</Link>
            </div>
            <div className="mt-6" data-testid={`admin-panel-${tab}`}>
                {loading && (tab === "pricing" ? !pricing : !items.length) ? <Loader2 className="w-6 h-6 animate-spin text-brand-sand" /> :
                    tab === "messages" ? <Messages items={items} reload={() => load("messages")} /> :
                    tab === "orders" ? <Orders items={items} /> :
                    tab === "flagged" ? <Flagged items={items} reload={() => load("flagged")} /> :
                    <PricingEditor pricing={pricing} reload={() => load("pricing")} />}
            </div>
        </PageShell>
    );
}
