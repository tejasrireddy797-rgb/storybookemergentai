import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api, { formatApiErrorDetail } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { blankPrintOrderForm, buildPrintOrderPayload, matchesStorybookPrintOrder } from "@/pages/printOrder";
import { PRINT_SHIPPING_PRICE, money, printPriceForPages } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader2, Printer, AlertTriangle, Lock, CheckCircle2, PackageCheck } from "lucide-react";
import { toast } from "sonner";

const ORDER_STATUS_STYLE = {
    created: "bg-brand-gold/20 text-brand-sandDark",
    submitted: "bg-brand-sky/25 text-brand-ink",
    in_production: "bg-brand-sky/25 text-brand-ink",
    shipped: "bg-brand-sage/15 text-brand-sageDark",
    complete: "bg-brand-sage/15 text-brand-sageDark",
    cancelled: "bg-destructive/10 text-destructive",
    failed: "bg-destructive/10 text-destructive",
};

function statusClass(status) {
    return ORDER_STATUS_STYLE[String(status || "").toLowerCase()] || "bg-black/5 text-brand-ink2";
}

function trackingLine(order) {
    const info = order?.trackingInfo || order?.tracking_info || {};
    return info.url || info.tracking_url || info.number || info.tracking_number || "";
}

function fieldValue(doc, ...names) {
    for (const name of names) {
        if (doc?.[name]) return doc[name];
    }
    return "";
}

export default function PrintStorybook() {
    const { id } = useParams();
    const navigate = useNavigate();
    const { user } = useAuth();
    const defaultsApplied = useRef(false);
    const [book, setBook] = useState(null);
    const [orders, setOrders] = useState([]);
    const [error, setError] = useState("");
    const [ordersError, setOrdersError] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [confirmation, setConfirmation] = useState(null);
    const [form, setForm] = useState(blankPrintOrderForm);

    const storybookOrders = useMemo(
        () => orders.filter((order) => matchesStorybookPrintOrder(order, id)),
        [orders, id],
    );
    const quantity = Math.max(1, Number(form.quantity) || 1);
    const unitPrice = printPriceForPages(book?.page_count || 0);
    const merchandiseTotal = unitPrice * quantity;

    useEffect(() => {
        defaultsApplied.current = false;
        setBook(null);
        setOrders([]);
        setError("");
        setOrdersError("");
        setConfirmation(null);
        setForm(blankPrintOrderForm);
    }, [id]);

    useEffect(() => {
        let active = true;
        api.get(`/storybooks/${id}`)
            .then(({ data }) => {
                if (!active) return;
                setBook(data);
                if (!defaultsApplied.current) {
                    defaultsApplied.current = true;
                    setForm((current) => ({
                        ...current,
                        contact_email: current.contact_email || user?.email || "",
                        name: current.name || user?.name || data?.recipient_name || "",
                    }));
                }
            })
            .catch((err) => {
                if (active) setError(formatApiErrorDetail(err));
            });
        return () => {
            active = false;
        };
    }, [id, user?.email, user?.name]);

    useEffect(() => {
        if (!book?.is_paid) {
            setOrders([]);
            setOrdersError("");
            return;
        }
        let active = true;
        api.get("/print-orders", { params: { storybook_id: id } })
            .then(({ data }) => {
                if (active) {
                    setOrders(Array.isArray(data) ? data : []);
                    setOrdersError("");
                }
            })
            .catch((err) => {
                if (active) setOrdersError(formatApiErrorDetail(err));
            });
        return () => {
            active = false;
        };
    }, [book?.is_paid, id]);

    const setField = (field, value) => setForm((current) => ({ ...current, [field]: value }));

    const submit = async (e) => {
        e.preventDefault();
        if (!book) return;
        setSubmitting(true);
        setOrdersError("");
        try {
            const payload = buildPrintOrderPayload(form, book);
            const { data } = await api.post("/print-orders", payload);
            setConfirmation(data);
            toast.success(`Print order ${data.orderId} created.`);
            const refreshed = await api.get("/print-orders", { params: { storybook_id: id } });
            setOrders(Array.isArray(refreshed.data) ? refreshed.data : []);
        } catch (err) {
            const message = formatApiErrorDetail(err);
            setOrdersError(message);
            toast.error(message);
        } finally {
            setSubmitting(false);
        }
    };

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
                <p className="font-serif text-2xl">Please unlock this storybook before ordering a printed copy.</p>
                <div className="flex gap-3">
                    <Link to={`/checkout/${id}`}><Button className="rounded-full bg-brand-sand text-white">Unlock</Button></Link>
                    <Link to={`/preview/${id}`}><Button variant="outline" className="rounded-full">Back to preview</Button></Link>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-brand-bg text-black">
            <div className="print:hidden sticky top-0 z-10 bg-white/95 backdrop-blur border-b border-black/10 px-4 py-3 flex justify-between gap-3">
                <Button variant="outline" className="rounded-full" onClick={() => navigate(`/download/${id}`)}>Back to downloads</Button>
                <Button className="rounded-full bg-brand-sage text-white gap-2" onClick={() => window.print()} data-testid="print-storybook-button">
                    <Printer className="w-4 h-4" /> Browser print preview
                </Button>
            </div>
            <main className="max-w-6xl mx-auto p-6 sm:p-10">
                <section className="print:hidden grid xl:grid-cols-[1.05fr_0.95fr] gap-8 items-start">
                    <div className="bg-white rounded-3xl border border-black/5 soft-shadow p-6" data-testid="print-order-form-card">
                        <p className="text-xs tracking-[0.2em] uppercase text-brand-sage font-medium">Printed copies</p>
                        <h1 className="font-serif text-4xl mt-2">Order your keepsake</h1>
                        <p className="text-brand-ink2 mt-2">
                            Submit your shipping address and quantity here. We&apos;ll create a Printful print order after payment is confirmed.
                        </p>
                        {book && (
                            <p className="text-sm text-brand-ink2 mt-3" data-testid="print-pricing-note">
                                This {book.page_count}-page storybook starts at {money(unitPrice)} per printed copy, plus shipping and any applicable tax.
                            </p>
                        )}

                        {confirmation && (
                            <div className="mt-5 rounded-2xl border border-brand-sage/20 bg-brand-sage/5 p-4" data-testid="print-order-confirmation">
                                <div className="flex items-start gap-3">
                                    <CheckCircle2 className="w-5 h-5 text-brand-sage mt-0.5 shrink-0" />
                                    <div>
                                        <p className="font-medium">Print order placed</p>
                                        <p className="text-sm text-brand-ink2">
                                            Order <span className="font-medium text-brand-ink">{confirmation.orderId}</span> is currently {String(confirmation.status || "created").toLowerCase()}.
                                        </p>
                                    </div>
                                </div>
                            </div>
                        )}

                        {ordersError && (
                            <div className="mt-5 rounded-2xl border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive" data-testid="print-order-error">
                                {ordersError}
                            </div>
                        )}

                        <form className="mt-6 grid sm:grid-cols-2 gap-4" onSubmit={submit} data-testid="print-order-form">
                            <div className="sm:col-span-2 space-y-2">
                                <Label htmlFor="print-contact-email">Contact email</Label>
                                <Input id="print-contact-email" type="email" required value={form.contact_email} onChange={(e) => setField("contact_email", e.target.value)} data-testid="print-contact-email" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-name">Full name</Label>
                                <Input id="print-name" required value={form.name} onChange={(e) => setField("name", e.target.value)} data-testid="print-name" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-quantity">Quantity</Label>
                                <Input id="print-quantity" type="number" min="1" max="20" required value={form.quantity} onChange={(e) => setField("quantity", e.target.value)} data-testid="print-quantity" />
                            </div>
                            <div className="sm:col-span-2 space-y-2">
                                <Label htmlFor="print-street1">Street address</Label>
                                <Input id="print-street1" required value={form.street1} onChange={(e) => setField("street1", e.target.value)} data-testid="print-street1" />
                            </div>
                            <div className="sm:col-span-2 space-y-2">
                                <Label htmlFor="print-street2">Address line 2</Label>
                                <Input id="print-street2" value={form.street2} onChange={(e) => setField("street2", e.target.value)} data-testid="print-street2" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-city">City</Label>
                                <Input id="print-city" required value={form.city} onChange={(e) => setField("city", e.target.value)} data-testid="print-city" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-state">State / region</Label>
                                <Input id="print-state" required={String(form.country_code).toUpperCase() === "US"} value={form.state_code} onChange={(e) => setField("state_code", e.target.value)} data-testid="print-state" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-country">Country code</Label>
                                <Input id="print-country" minLength={2} maxLength={2} required value={form.country_code} onChange={(e) => setField("country_code", e.target.value.toUpperCase())} data-testid="print-country" />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="print-postcode">Postal code</Label>
                                <Input id="print-postcode" required value={form.postcode} onChange={(e) => setField("postcode", e.target.value)} data-testid="print-postcode" />
                            </div>
                            <div className="sm:col-span-2 space-y-2">
                                <Label htmlFor="print-phone">Phone number</Label>
                                <Input id="print-phone" value={form.phone_number} onChange={(e) => setField("phone_number", e.target.value)} data-testid="print-phone" />
                            </div>
                            <div className="sm:col-span-2 flex flex-wrap gap-3 pt-2">
                                <Button type="submit" disabled={submitting} className="rounded-full bg-brand-sand hover:bg-brand-sandDark text-white px-6" data-testid="print-order-submit">
                                    {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <PackageCheck className="w-4 h-4" />}
                                    Place print order
                                </Button>
                                <p className="text-sm text-brand-ink2 self-center">
                                    Paid storybooks only. The API will block unpaid books and show provider/configuration errors here.
                                </p>
                            </div>
                        </form>
                        <div className="mt-6 rounded-2xl bg-brand-bgAlt border border-black/5 p-4 text-sm text-brand-ink2" data-testid="print-pricing-summary">
                            <div className="flex items-center justify-between gap-4">
                                <span>Printed copy price</span>
                                <span className="font-medium text-brand-ink">{money(unitPrice)} each</span>
                            </div>
                            <div className="flex items-center justify-between gap-4 mt-2">
                                <span>Estimated merchandise total</span>
                                <span className="font-medium text-brand-ink">{money(merchandiseTotal)}</span>
                            </div>
                            <p className="mt-2">Shipping starts at {money(PRINT_SHIPPING_PRICE)} per order and is confirmed by the print provider.</p>
                        </div>
                    </div>

                    <div className="space-y-6">
                        <div className="bg-white rounded-3xl border border-black/5 soft-shadow overflow-hidden">
                            <div className="grid sm:grid-cols-[180px_1fr]">
                                <div className="bg-brand-bgAlt aspect-[3/4] sm:aspect-auto">
                                    {book.cover_image && <img src={book.cover_image} alt={`${book.title} cover`} className="w-full h-full object-cover" />}
                                </div>
                                <div className="p-6">
                                    <p className="text-xs tracking-[0.2em] uppercase text-brand-sage font-medium">{book.occasion}</p>
                                    <h2 className="font-serif text-3xl font-medium mt-1 leading-tight">{book.title}</h2>
                                    <p className="text-sm text-brand-ink2 mt-2">
                                        For {book.recipient_name} · {book.page_count} pages · {book.art_style}
                                    </p>
                                    <p className="text-sm text-brand-ink2 mt-4">
                                        Your payment is confirmed, so you can order physical copies shipped to you through Printful or use the browser print preview.
                                    </p>
                                </div>
                            </div>
                        </div>

                        <div className="bg-white rounded-3xl border border-black/5 soft-shadow p-6" data-testid="print-order-status-card">
                            <h2 className="font-serif text-2xl">Print order status</h2>
                            {!storybookOrders.length ? (
                                <p className="text-brand-ink2 mt-3" data-testid="print-orders-empty">
                                    No print orders yet for this storybook.
                                </p>
                            ) : (
                                <div className="mt-4 space-y-3">
                                    {storybookOrders.map((order) => {
                                        const orderId = fieldValue(order, "orderId", "order_id");
                                        const providerOrderId = fieldValue(order, "printfulOrderId", "printful_order_id", "prodigiJobId", "prodigi_job_id", "printifyOrderId", "printify_order_id");
                                        const orderItems = Array.isArray(order.lineItems || order.line_items) ? (order.lineItems || order.line_items) : [];
                                        const firstItem = orderItems[0] || {};
                                        const totalPrice = firstItem.totalPrice || firstItem.total_price;
                                        const quantityOrdered = firstItem.quantity;
                                        const tracking = trackingLine(order);
                                        return (
                                            <div key={order.id || orderId} className="rounded-2xl border border-black/5 p-4" data-testid={`print-order-${orderId}`}>
                                                <div className="flex flex-wrap items-center justify-between gap-3">
                                                    <div>
                                                        <p className="font-medium">{orderId}</p>
                                                        <p className="text-sm text-brand-ink2">{providerOrderId ? `Provider order ${providerOrderId}` : "Awaiting provider sync"}</p>
                                                    </div>
                                                    <span className={`inline-flex px-2.5 py-1 rounded-full text-xs font-medium capitalize ${statusClass(order.status)}`}>
                                                        {String(order.status || "created").toLowerCase()}
                                                    </span>
                                                </div>
                                                {(quantityOrdered || totalPrice) && (
                                                    <p className="mt-3 text-sm text-brand-ink2">
                                                        {quantityOrdered ? `${quantityOrdered} ${quantityOrdered === 1 ? "copy" : "copies"}` : "Printed copies"}
                                                        {totalPrice ? ` · ${money(totalPrice)}` : ""}
                                                    </p>
                                                )}
                                                {tracking && (
                                                    <p className="mt-3 text-sm text-brand-ink2">
                                                        Tracking:{" "}
                                                        {(tracking.startsWith("http://") || tracking.startsWith("https://")) ? (
                                                            <a className="underline" href={tracking} target="_blank" rel="noreferrer">{tracking}</a>
                                                        ) : tracking}
                                                    </p>
                                                )}
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>
                    </div>
                </section>

                <section className="mt-12 print:mt-0 bg-white rounded-3xl border border-black/5 soft-shadow print:border-0 print:rounded-none print:shadow-none">
                    <div className="print:hidden px-6 pt-6">
                        <h2 className="font-serif text-3xl">Browser print preview</h2>
                        <p className="text-sm text-brand-ink2 mt-2">
                            Need a home printer copy right away? Use the button above. The form stays hidden during browser printing.
                        </p>
                    </div>
                    <div className="max-w-3xl mx-auto p-6 sm:p-10">
                        <h3 className="font-serif text-4xl">{book.title}</h3>
                        <p className="mt-2 text-sm">For {book.recipient_name}</p>
                        {book.dedication && <p className="mt-6 italic">{book.dedication}</p>}
                        {book.cover_image && <img src={book.cover_image} alt={`${book.title} cover`} className="mt-6 w-full rounded-lg border border-black/10" />}
                        <section className="mt-8 space-y-10">
                            {(book.pages || []).map((page) => (
                                <article key={page.page_number} className="break-inside-avoid-page">
                                    <h4 className="font-serif text-2xl mb-3">Page {page.page_number}</h4>
                                    {page.image_base64 && (
                                        <img src={page.image_base64} alt={`Page ${page.page_number}`} className="w-full rounded-lg border border-black/10 mb-4" />
                                    )}
                                    <p className="leading-7 whitespace-pre-wrap">{page.text}</p>
                                </article>
                            ))}
                        </section>
                        {book.closing_blessing && (
                            <section className="mt-10 border-t border-black/10 pt-6 break-inside-avoid-page">
                                <h4 className="font-serif text-2xl mb-3">Closing Blessing</h4>
                                <p className="leading-7 whitespace-pre-wrap">{book.closing_blessing}</p>
                            </section>
                        )}
                    </div>
                </section>
            </main>
        </div>
    );
}
