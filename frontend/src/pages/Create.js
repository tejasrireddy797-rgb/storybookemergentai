import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import api, { formatApiErrorDetail } from "@/lib/api";
import { OCCASIONS, TRADITIONS, VALUES, TONES, ART_STYLES, ART_STYLE_SAMPLES, STORYBOOK, BACK_COVER_MESSAGE_MAX } from "@/lib/options";
import useStorybookPricing from "../lib/useStorybookPricing";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
    Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import PhotoUploader from "@/components/PhotoUploader";
import { prunePhotoMetadataByIds } from "@/lib/photoMetadata";
import { buildCreateStorybookPayload, resolveCoverPhotoIds } from "@/lib/storybookPayload";
import { Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function Create() {
    const navigate = useNavigate();
    const [params] = useSearchParams();
    const [loading, setLoading] = useState(false);
    const initialOccasion = OCCASIONS.includes(params.get("occasion")) ? params.get("occasion") : OCCASIONS[0];
    const initialTradition = TRADITIONS.includes(params.get("tradition")) ? params.get("tradition") : TRADITIONS[0];
    const [form, setForm] = useState({
        recipient_name: "",
        relationship: "",
        occasion: initialOccasion,
        tradition: initialTradition,
        no_forehead_marks: false,
        tone: TONES[0],
        art_style: ART_STYLES[0],
        details: "",
        bible_verse: "",
        bible_reference: "",
    });
    const [values, setValues] = useState(["Love", "Family", "Gratitude"]);
    const [photos, setPhotos] = useState([]);
    const [photoMetadataById, setPhotoMetadataById] = useState({});
    const [photoNotes, setPhotoNotes] = useState("");
    const [photoConsent, setPhotoConsent] = useState(false);
    const [frontCoverPhotoId, setFrontCoverPhotoId] = useState("");
    const [backCoverPhotoId, setBackCoverPhotoId] = useState("");
    const [backCoverMessage, setBackCoverMessage] = useState("");

    useEffect(() => {
        setPhotoMetadataById((current) => prunePhotoMetadataByIds(current, photos));
        const covers = resolveCoverPhotoIds(photos, frontCoverPhotoId, backCoverPhotoId);
        if (covers.front !== frontCoverPhotoId) setFrontCoverPhotoId(covers.front);
        if (covers.back !== backCoverPhotoId) setBackCoverPhotoId(covers.back);
    }, [photos, frontCoverPhotoId, backCoverPhotoId]);

    const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
    const toggleValue = (v) =>
        setValues((cur) => (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]));

    const { priceLabel } = useStorybookPricing();
    const photoLabel = (photo, idx) => {
        const personName = String(photoMetadataById?.[photo.id]?.person_name || "").trim();
        return `Photo ${idx + 1}${personName ? ` — ${personName}` : photo.name ? ` — ${photo.name}` : ""}`;
    };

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
            const payload = buildCreateStorybookPayload({
                form, values, photos, photoMetadataById, photoNotes, photoConsent,
                frontCoverPhotoId, backCoverPhotoId, backCoverMessage,
            });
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
                                <Label>Faith tradition</Label>
                                <Select value={form.tradition} onValueChange={(v) => set("tradition", v)}>
                                    <SelectTrigger className="h-11 bg-brand-bg" data-testid="select-tradition"><SelectValue /></SelectTrigger>
                                    <SelectContent>
                                        {TRADITIONS.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
                                    </SelectContent>
                                </Select>
                                <label className="flex items-start gap-2.5 pt-1.5 cursor-pointer" data-testid="no-forehead-marks-label">
                                    <Checkbox
                                        checked={form.no_forehead_marks}
                                        onCheckedChange={(v) => set("no_forehead_marks", v === true)}
                                        className="mt-0.5"
                                        data-testid="no-forehead-marks-checkbox"
                                    />
                                    <span className="text-sm text-brand-ink2 leading-snug">
                                        Never draw forehead marks (like a bindi), even if our photos show them
                                    </span>
                                </label>
                            </div>
                        </div>
                    </div>

                    {/* Values */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8">
                        <Label className="text-base">Values & themes to celebrate</Label>
                        <p className="text-sm text-brand-ink2 mt-1 mb-4">Choose the ones that matter most.</p>
                        <div className="flex flex-wrap gap-2.5" data-testid="values-group">
                            {(form.tradition === "Non-Christian" ? VALUES.filter((v) => v !== "Prayer" && v !== "Faith in God") : VALUES).map((v) => {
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
                                <SelectContent>
                                    {(form.tradition === "Non-Christian" ? ART_STYLES.filter((s) => s !== "Bible-Inspired Fresco") : ART_STYLES).map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
                                </SelectContent>
                            </Select>
                            {ART_STYLE_SAMPLES[form.art_style] && (
                                <div className="pt-2" data-testid="artstyle-preview">
                                    <img
                                        src={ART_STYLE_SAMPLES[form.art_style]}
                                        alt={`Sample illustration in ${form.art_style} style`}
                                        className="w-full max-w-[220px] aspect-square object-cover rounded-xl border border-black/5 soft-shadow"
                                    />
                                    <p className="text-xs text-brand-ink2 mt-1.5">Sample of “{form.art_style}”</p>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* The one Storybook */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8" data-testid="storybook-format">
                        <Label className="text-base">Your {STORYBOOK.name}</Label>
                        <p className="text-sm text-brand-ink2 mt-1">
                            Every {STORYBOOK.name} has {STORYBOOK.storyPages} illustrated story pages, a front cover with your photo and their name,
                            and a back cover with a photo and your occasion message. Your free preview includes your complete {STORYBOOK.pages}-page illustrated storybook. Edit basic details before paying. Printed {STORYBOOK.name} price: {priceLabel}, including standard shipping.
                        </p>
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
                        {form.tradition === "Christian" && (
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

                    {/* Covers */}
                    <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8 space-y-5" data-testid="cover-options">
                        <div>
                            <Label className="text-base">Front & back covers</Label>
                            <p className="text-sm text-brand-ink2 mt-1">
                                The front cover shows a photo with {form.recipient_name.trim() || "their name"} printed on it. The back cover shows a photo with your message or wishes.
                                {!photos.length && " Upload a photo above to use it on the covers; otherwise we'll use the story's cover illustration."}
                            </p>
                        </div>
                        {photos.length > 0 && (
                            <div className="grid sm:grid-cols-2 gap-5">
                                <div className="space-y-2">
                                    <Label htmlFor="front-cover-photo">Front cover photo</Label>
                                    <select id="front-cover-photo" value={frontCoverPhotoId} onChange={(e) => setFrontCoverPhotoId(e.target.value)}
                                        className="w-full h-11 rounded-md border border-input bg-brand-bg px-3 text-sm" data-testid="select-front-cover-photo">
                                        {photos.map((p, idx) => <option key={p.id} value={p.id}>{photoLabel(p, idx)}</option>)}
                                    </select>
                                </div>
                                <div className="space-y-2">
                                    <Label htmlFor="back-cover-photo">Back cover photo</Label>
                                    <select id="back-cover-photo" value={backCoverPhotoId} onChange={(e) => setBackCoverPhotoId(e.target.value)}
                                        className="w-full h-11 rounded-md border border-input bg-brand-bg px-3 text-sm" data-testid="select-back-cover-photo">
                                        {photos.map((p, idx) => <option key={p.id} value={p.id}>{photoLabel(p, idx)}</option>)}
                                    </select>
                                </div>
                            </div>
                        )}
                        <div className="space-y-2">
                            <Label htmlFor="back-cover-message">Back cover message (optional)</Label>
                            <Textarea id="back-cover-message" value={backCoverMessage} rows={3} maxLength={BACK_COVER_MESSAGE_MAX}
                                placeholder={`e.g. Happy ${form.occasion === "Other" ? "day" : form.occasion.toLowerCase()}, ${form.recipient_name.trim() || "Sarah"}! We love you more than words can say.`}
                                onChange={(e) => setBackCoverMessage(e.target.value)}
                                className="bg-brand-bg resize-none" data-testid="input-back-cover-message" />
                            <p className="text-xs text-brand-ink2">
                                {backCoverMessage.length}/{BACK_COVER_MESSAGE_MAX} characters. Leave blank and we'll use the story's closing wishes.
                            </p>
                        </div>
                    </div>

                    <div className="flex items-center justify-between px-2 text-sm text-brand-ink2">
                        <span>One printed {STORYBOOK.name} · {STORYBOOK.pages} pages (pay after your free preview)</span>
                        <span className="font-serif text-2xl text-brand-ink" data-testid="create-total">{priceLabel}</span>
                    </div>
                    <p className="px-2 -mt-4 text-sm text-brand-ink2">
                        Includes standard shipping. Add your delivery address after payment.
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
