import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import api, { formatApiErrorDetail } from "@/lib/api";
import { OCCASIONS, TRADITIONS, VALUES, TONES, ART_STYLES, PAGE_TIERS, CUSTOM_PRAYER_PRICE, tierForPages, money, isChristianTradition } from "@/lib/options";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
    Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import PhotoUploader from "@/components/PhotoUploader";
import { buildLabeledPhotoNotes, orderedPhotoMetadata, prunePhotoMetadataByIds } from "@/lib/photoMetadata";
import { Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function Create() {
    const navigate = useNavigate();
    const [params] = useSearchParams();
    const [loading, setLoading] = useState(false);
    const initialOccasion = OCCASIONS.includes(params.get("occasion")) ? params.get("occasion") : OCCASIONS[0];
    const initialPages = PAGE_TIERS.some((t) => t.pages === Number(params.get("pages"))) ? Number(params.get("pages")) : 10;
    const [form, setForm] = useState({
        recipient_name: "",
        relationship: "",
        occasion: initialOccasion,
        tradition: TRADITIONS[0],
        tone: TONES[0],
        art_style: ART_STYLES[0],
        page_count: initialPages,
        details: "",
        bible_verse: "",
        bible_reference: "",
        custom_prayer_request: "",
    });
    const [values, setValues] = useState(["Love", "Faith in God", "Gratitude"]);
    const [wantPrayer, setWantPrayer] = useState(false);
    const [photos, setPhotos] = useState([]);
    const [photoMetadataById, setPhotoMetadataById] = useState({});
    const [photoNotes, setPhotoNotes] = useState("");
    const [photoConsent, setPhotoConsent] = useState(false);

    useEffect(() => {
        setPhotoMetadataById((current) => prunePhotoMetadataByIds(current, photos));
    }, [photos]);

    const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
    const toggleValue = (v) =>
        setValues((cur) => (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]));

    const total = tierForPages(form.page_count).price + (wantPrayer && form.custom_prayer_request.trim() ? CUSTOM_PRAYER_PRICE : 0);

    const submit = async (e) => {
        e.preventDefault();
        if (!form.recipient_name.trim()) {
            toast.error("Please enter who this story is for.");
            return;
        }
        if (photos.length && !photoConsent) {
            toast.error("Please confirm you have permission to use the photos.");
            return;
        }
        setLoading(true);
        try {
            const metadata = orderedPhotoMetadata(photos, photoMetadataById);
            const hasStructuredPhotoMetadata = metadata.some((entry) => entry.person_name || entry.role || entry.description);
            const payload = {
                ...form, values,
                custom_prayer_request: wantPrayer ? form.custom_prayer_request : "",
                photo_ids: photos.map((p) => p.id),
                photo_notes: buildLabeledPhotoNotes(metadata, photoNotes),
                photo_consent: photoConsent,
                ...(hasStructuredPhotoMetadata ? { photo_metadata: metadata } : {}),
            };
            const { data } = await api.post("/storybooks", payload);
            navigate(`/preview/${data.id}`);
        } catch (err) {
            const status = err.response?.status;
            const msg = formatApiErrorDetail(err.response?.data?.detail);
            if (status === 422) toast.warning(msg || "That request can't be fulfilled. Try a wholesome theme.");
            else toast.error(msg || "Something went wrong while creating your story.");
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-brand-bg">
            <Navbar />

            <div className="max-w-3xl mx-auto px-6 py-14">
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
                    <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-3">Create a storybook</p>
                    <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight">Tell us who it's for</h1>
                    <p className="text-brand-ink2 mt-3 leading-relaxed">
                        We'll weave these details into a wholesome, personalized story.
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
                                <Label>Denomination</Label>
                                <Select value={form.tradition} onValueChange={(v) => {
                                    setForm((current) => ({
                                        ...current,
                                        tradition: v,
                                        ...(isChristianTradition(v) ? {} : { bible_verse: "", bible_reference: "" }),
                                    }));
                                }}>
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
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 grid sm:grid-cols-2 gap-5">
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
                    </div>

                    {/* Book size */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8">
                        <Label className="text-base">Book size</Label>
                        <p className="text-sm text-brand-ink2 mt-1 mb-4">Page count = illustrated story pages. Every book also includes a cover, dedication, and closing blessing at no extra cost. Preview is always free — printed storybook prices below include standard shipping.</p>
                        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3" data-testid="tier-group">
                            {PAGE_TIERS.map((t) => {
                                const active = form.page_count === t.pages;
                                return (
                                    <button key={t.pages} type="button" onClick={() => set("page_count", t.pages)}
                                        data-testid={`tier-${t.pages}`}
                                        className={`relative text-left rounded-xl border p-4 transition-colors ${
                                            active ? "border-brand-sage bg-brand-sage/10" : "border-black/10 bg-brand-bg hover:border-brand-sage/60"
                                        }`}>
                                        {t.popular && <span className="absolute -top-2 right-3 text-[10px] font-semibold tracking-wider uppercase bg-brand-gold text-brand-ink px-2 py-0.5 rounded-full">Popular</span>}
                                        <p className="text-xs tracking-[0.2em] uppercase text-brand-sage font-medium">{t.pages} pages</p>
                                        <p className="font-serif text-xl font-medium mt-1 leading-tight">{t.name}</p>
                                        <p className="text-sm text-brand-ink2 mt-1">Printed storybook {money(t.printPrice)} (includes standard shipping)</p>
                                    </button>
                                );
                            })}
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
                        {isChristianTradition(form.tradition) && (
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
                        )}
                    </div>

                    <PhotoUploader
                        photos={photos}
                        onChange={setPhotos}
                        photoMetadata={photoMetadataById}
                        onPhotoMetadataChange={(photoId, next) => {
                            setPhotoMetadataById((current) => ({ ...current, [photoId]: next }));
                        }}
                        notes={photoNotes}
                        onNotes={setPhotoNotes}
                        consent={photoConsent}
                        onConsent={setPhotoConsent}
                    />

                    {/* Custom prayer add-on */}
                    <div className={`rounded-2xl border p-6 sm:p-8 transition-colors ${wantPrayer ? "bg-white border-brand-gold/60 soft-shadow" : "bg-white border-black/5 soft-shadow"}`}>
                        <label className="flex items-start gap-4 cursor-pointer">
                            <input type="checkbox" checked={wantPrayer} onChange={(e) => setWantPrayer(e.target.checked)}
                                className="mt-1.5 w-4 h-4 accent-[#7C8B72]" data-testid="addon-prayer-toggle" />
                            <div className="flex-1">
                                <div className="flex items-center justify-between gap-4">
                                    <span className="text-base font-medium">Add a custom prayer or message page</span>
                                    <span className="font-serif text-xl">+{money(CUSTOM_PRAYER_PRICE)}</span>
                                </div>
                                <p className="text-sm text-brand-ink2 mt-1">Share what's on your heart and we'll compose a personal prayer or message page in your storybook.</p>
                            </div>
                        </label>
                        {wantPrayer && (
                            <Textarea value={form.custom_prayer_request} rows={3}
                                placeholder="e.g. Pray for Sarah's courage as she starts a new school, and thank God for her joyful heart…"
                                onChange={(e) => set("custom_prayer_request", e.target.value)}
                                className="bg-brand-bg resize-none mt-4" data-testid="input-prayer-request" />
                        )}
                    </div>

                    <div className="flex items-center justify-between px-2 text-sm text-brand-ink2">
                        <span>Checkout unlock charge (required before print ordering)</span>
                        <span className="font-serif text-2xl text-brand-ink" data-testid="create-total">{money(total)}</span>
                    </div>
                    <p className="px-2 -mt-4 text-sm text-brand-ink2">
                        Printed storybook price for this size: {money(tierForPages(form.page_count).printPrice)} (includes standard shipping).
                    </p>

                    <Button type="submit" disabled={loading}
                        className="w-full h-14 bg-brand-sand hover:bg-brand-sandDark text-white rounded-full text-base gap-2"
                        data-testid="generate-button">
                        {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Sparkles className="w-5 h-5" />}
                        Create my free preview
                    </Button>
                </form>
            </div>
            <Footer />
        </div>
    );
}
