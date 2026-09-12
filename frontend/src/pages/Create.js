import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import api, { formatApiErrorDetail } from "@/lib/api";
import { OCCASIONS, TRADITIONS, VALUES, TONES, ART_STYLES } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
    Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { Loader2, Sparkles, BookHeart } from "lucide-react";
import { toast } from "sonner";

export default function Create() {
    const navigate = useNavigate();
    const [loading, setLoading] = useState(false);
    const [form, setForm] = useState({
        recipient_name: "",
        relationship: "",
        occasion: OCCASIONS[0],
        tradition: TRADITIONS[0],
        tone: TONES[0],
        art_style: ART_STYLES[0],
        page_count: 5,
        details: "",
        bible_verse: "",
        bible_reference: "",
    });
    const [values, setValues] = useState(["Love", "Faith in God", "Gratitude"]);

    const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
    const toggleValue = (v) =>
        setValues((cur) => (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]));

    const submit = async (e) => {
        e.preventDefault();
        if (!form.recipient_name.trim()) {
            toast.error("Please enter who this story is for.");
            return;
        }
        setLoading(true);
        try {
            const { data } = await api.post(
                "/storybooks",
                { ...form, values },
                { timeout: 240000 }
            );
            toast.success("Your storybook is ready.");
            navigate(`/book/${data.id}`);
        } catch (err) {
            const status = err.response?.status;
            const msg = formatApiErrorDetail(err.response?.data?.detail);
            if (status === 422) toast.warning(msg || "That request can't be fulfilled. Try a wholesome theme.");
            else toast.error(msg || "Something went wrong while creating your story.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-brand-bg">
            <Navbar />

            {loading && (
                <div className="fixed inset-0 z-[60] bg-brand-bg/90 backdrop-blur-sm flex items-center justify-center" data-testid="generating-overlay">
                    <div className="text-center max-w-sm px-6">
                        <BookHeart className="w-12 h-12 text-brand-sand mx-auto animate-pulse" strokeWidth={1.5} />
                        <p className="font-serif text-3xl mt-6">Writing your storybook…</p>
                        <p className="text-brand-ink2 mt-3 leading-relaxed">
                            Crafting a faith-filled story and painting each illustration. This
                            usually takes about a minute — thank you for your patience.
                        </p>
                        <Loader2 className="w-5 h-5 animate-spin text-brand-sand mx-auto mt-6" />
                    </div>
                </div>
            )}

            <div className="max-w-3xl mx-auto px-6 py-14">
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Create a storybook</p>
                    <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight">Tell us who it's for</h1>
                    <p className="text-brand-ink2 mt-3 leading-relaxed">
                        We'll weave these details into a wholesome, personalized Christian story.
                    </p>
                </motion.div>

                <form onSubmit={submit} className="mt-10 space-y-8" data-testid="create-form">
                    {/* Recipient */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 space-y-5">
                        <div className="grid sm:grid-cols-2 gap-5">
                            <div className="space-y-2">
                                <Label>Recipient's name</Label>
                                <Input value={form.recipient_name} placeholder="e.g. Sarah"
                                    onChange={(e) => set("recipient_name", e.target.value)}
                                    className="h-11 bg-brand-bg" data-testid="input-recipient" />
                            </div>
                            <div className="space-y-2">
                                <Label>Your relationship (optional)</Label>
                                <Input value={form.relationship} placeholder="e.g. daughter, friend"
                                    onChange={(e) => set("relationship", e.target.value)}
                                    className="h-11 bg-brand-bg" data-testid="input-relationship" />
                            </div>
                        </div>
                        <div className="grid sm:grid-cols-2 gap-5">
                            <div className="space-y-2">
                                <Label>Occasion</Label>
                                <Select value={form.occasion} onValueChange={(v) => set("occasion", v)}>
                                    <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-occasion"><SelectValue /></SelectTrigger>
                                    <SelectContent>
                                        {OCCASIONS.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
                                    </SelectContent>
                                </Select>
                            </div>
                            <div className="space-y-2">
                                <Label>Christian tradition</Label>
                                <Select value={form.tradition} onValueChange={(v) => set("tradition", v)}>
                                    <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-tradition"><SelectValue /></SelectTrigger>
                                    <SelectContent>
                                        {TRADITIONS.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
                                    </SelectContent>
                                </Select>
                            </div>
                        </div>
                    </div>

                    {/* Values */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8">
                        <Label className="text-base">Values & themes to celebrate</Label>
                        <p className="text-sm text-brand-ink2 mt-1 mb-4">Choose the ones that matter most.</p>
                        <div className="flex flex-wrap gap-2.5" data-testid="values-group">
                            {VALUES.map((v) => {
                                const active = values.includes(v);
                                return (
                                    <button key={v} type="button" onClick={() => toggleValue(v)}
                                        data-testid={`value-${v.toLowerCase().replace(/\s+/g, "-")}`}
                                        className={`px-4 py-2 rounded-full text-sm font-medium border transition-colors ${
                                            active
                                                ? "bg-brand-sage text-white border-brand-sage"
                                                : "bg-brand-bg text-brand-ink2 border-black/10 hover:border-brand-sage"
                                        }`}>
                                        {v}
                                    </button>
                                );
                            })}
                        </div>
                    </div>

                    {/* Style */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 grid sm:grid-cols-3 gap-5">
                        <div className="space-y-2">
                            <Label>Tone</Label>
                            <Select value={form.tone} onValueChange={(v) => set("tone", v)}>
                                <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-tone"><SelectValue /></SelectTrigger>
                                <SelectContent>{TONES.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
                            </Select>
                        </div>
                        <div className="space-y-2">
                            <Label>Art style</Label>
                            <Select value={form.art_style} onValueChange={(v) => set("art_style", v)}>
                                <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-artstyle"><SelectValue /></SelectTrigger>
                                <SelectContent>{ART_STYLES.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
                            </Select>
                        </div>
                        <div className="space-y-2">
                            <Label>Pages</Label>
                            <Select value={String(form.page_count)} onValueChange={(v) => set("page_count", Number(v))}>
                                <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-pages"><SelectValue /></SelectTrigger>
                                <SelectContent>{[3, 4, 5, 6, 7].map((n) => <SelectItem key={n} value={String(n)}>{n} pages</SelectItem>)}</SelectContent>
                            </Select>
                        </div>
                    </div>

                    {/* Details + verse */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 space-y-5">
                        <div className="space-y-2">
                            <Label>Personal details (optional)</Label>
                            <Textarea value={form.details} rows={3}
                                placeholder="Ages, family members, a favorite memory, a hope or prayer…"
                                onChange={(e) => set("details", e.target.value)}
                                className="bg-brand-bg resize-none" data-testid="input-details" />
                        </div>
                        <div className="rounded-xl bg-brand-bgAlt p-5 border border-black/5">
                            <Label className="text-base">Bible verse (optional)</Label>
                            <p className="text-sm text-brand-ink2 mt-1 mb-3">
                                We never invent scripture. Paste the exact verse text you'd like included.
                            </p>
                            <Textarea value={form.bible_verse} rows={2}
                                placeholder='"For I know the plans I have for you," declares the Lord…'
                                onChange={(e) => set("bible_verse", e.target.value)}
                                className="bg-white resize-none" data-testid="input-verse" />
                            <Input value={form.bible_reference} placeholder="Reference — e.g. Jeremiah 29:11 (NIV)"
                                onChange={(e) => set("bible_reference", e.target.value)}
                                className="h-11 bg-white mt-3" data-testid="input-verse-ref" />
                        </div>
                    </div>

                    <Button type="submit" disabled={loading}
                        className="w-full h-14 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full text-base gap-2"
                        data-testid="generate-button">
                        <Sparkles className="w-5 h-5" />
                        Create my storybook
                    </Button>
                </form>
            </div>
        </div>
    );
}
