import { useState } from "react";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Loader2, MailCheck, Clock, HelpCircle } from "lucide-react";
import { toast } from "sonner";

export default function Contact() {
    const { user } = useAuth();
    const [form, setForm] = useState({ name: user?.name || "", email: user?.email || "", subject: "", message: "" });
    const [sending, setSending] = useState(false);
    const [sent, setSent] = useState(false);
    const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

    const submit = async (e) => {
        e.preventDefault();
        setSending(true);
        try {
            await api.post("/contact", form);
            setSent(true);
        } catch (err) {
            toast.error(formatApiErrorDetail(err.response?.data?.detail));
        } finally {
            setSending(false);
        }
    };

    return (
        <PageShell wide eyebrow="We'd love to hear from you" title="Contact us"
            intro="Questions about an order, a storybook, or a partnership with your church? Send a note and we'll reply within two business days."
            testId="contact-page">
            <div className="grid lg:grid-cols-[1.2fr_1fr] gap-10">
                {sent ? (
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-10 text-center" data-testid="contact-success">
                        <MailCheck className="w-10 h-10 text-brand-sage mx-auto mb-4" strokeWidth={1.5} />
                        <h2 className="font-serif text-3xl font-medium">Thank you — message received.</h2>
                        <p className="text-brand-ink2 mt-2">We'll get back to you at {form.email} shortly.</p>
                    </div>
                ) : (
                    <form onSubmit={submit} className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 space-y-5" data-testid="contact-form">
                        <div className="grid sm:grid-cols-2 gap-5">
                            <div className="space-y-2">
                                <Label>Your name</Label>
                                <Input required value={form.name} onChange={(e) => set("name", e.target.value)} className="h-11 bg-brand-bg" data-testid="contact-name" />
                            </div>
                            <div className="space-y-2">
                                <Label>Email</Label>
                                <Input required type="email" value={form.email} onChange={(e) => set("email", e.target.value)} className="h-11 bg-brand-bg" data-testid="contact-email" />
                            </div>
                        </div>
                        <div className="space-y-2">
                            <Label>Subject</Label>
                            <Input value={form.subject} onChange={(e) => set("subject", e.target.value)} placeholder="Order question, feedback, partnership…" className="h-11 bg-brand-bg" data-testid="contact-subject" />
                        </div>
                        <div className="space-y-2">
                            <Label>Message</Label>
                            <Textarea required rows={6} value={form.message} onChange={(e) => set("message", e.target.value)} className="bg-brand-bg resize-none" data-testid="contact-message" />
                        </div>
                        <Button type="submit" disabled={sending} className="h-12 px-8 rounded-full bg-brand-sand hover:bg-brand-sandDark text-white" data-testid="contact-submit">
                            {sending && <Loader2 className="w-4 h-4 animate-spin mr-2" />} Send message
                        </Button>
                    </form>
                )}
                <aside className="space-y-5">
                    {[
                        [Clock, "Response time", "We reply within two business days, usually much sooner."],
                        [HelpCircle, "Order help", "Include your order number (found on My Orders) so we can help quickly."],
                        [MailCheck, "Refunds", "Refund requests are handled per our Refund Policy — just tell us what went wrong."],
                    ].map(([Icon, h, d]) => (
                        <div key={h} className="flex gap-4 bg-brand-bgAlt rounded-2xl p-5 border border-black/5">
                            <Icon className="w-5 h-5 text-brand-sage mt-0.5 shrink-0" />
                            <div>
                                <h3 className="font-serif text-xl font-medium">{h}</h3>
                                <p className="text-sm text-brand-ink2 mt-1">{d}</p>
                            </div>
                        </div>
                    ))}
                </aside>
            </div>
        </PageShell>
    );
}
