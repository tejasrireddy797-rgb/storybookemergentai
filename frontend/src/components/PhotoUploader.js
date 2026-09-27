import { useEffect, useRef, useState } from "react";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { ImagePlus, Loader2, X, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

export const MAX_PHOTOS = 5;

export default function PhotoUploader({ photos, onChange, photoMetadata, onPhotoMetadataChange, notes, onNotes, consent, onConsent }) {
    const inputRef = useRef(null);
    const [uploading, setUploading] = useState(false);
    const [urls, setUrls] = useState({});

    useEffect(() => {
        photos.forEach((p) => {
            if (urls[p.id]) return;
            api.get(`/photos/${p.id}`, { responseType: "blob" })
                .then((res) => setUrls((u) => ({ ...u, [p.id]: URL.createObjectURL(res.data) })))
                .catch(() => {});
        });
    }, [photos]); // eslint-disable-line react-hooks/exhaustive-deps

    const pick = async (e) => {
        const files = Array.from(e.target.files || []).slice(0, MAX_PHOTOS - photos.length);
        e.target.value = "";
        if (!files.length) return;
        setUploading(true);
        const added = [];
        for (const f of files) {
            if (f.size > 5 * 1024 * 1024) { toast.error(`${f.name} is larger than 5 MB`); continue; }
            const form = new FormData();
            form.append("file", f);
            try {
                const { data } = await api.post("/photos", form, { headers: { "Content-Type": "multipart/form-data" }, timeout: 60000 });
                added.push({ id: data.id, name: f.name });
            } catch (err) {
                toast.error(formatApiErrorDetail(err.response?.data?.detail) || `Could not upload ${f.name}`);
            }
        }
        onChange([...photos, ...added]);
        setUploading(false);
    };

    const remove = async (p) => {
        onChange(photos.filter((x) => x.id !== p.id));
        api.delete(`/photos/${p.id}`).catch(() => {});
    };

    return (
        <div className="bg-white rounded-2xl border border-black/5 soft-shadow p-6 sm:p-8" data-testid="photo-uploader">
            <div className="flex items-start justify-between gap-4">
                <div>
                    <Label className="text-base">Family photos <span className="text-brand-ink2 font-normal">(optional)</span></Label>
                    <p className="text-sm text-brand-ink2 mt-1">Add up to {MAX_PHOTOS} clear photos and our illustrator will keep their likeness in every page. Photos are deleted from our systems once your storybook is downloaded.</p>
                </div>
                <span className="text-sm text-brand-ink2 whitespace-nowrap" data-testid="photo-count">{photos.length}/{MAX_PHOTOS}</span>
            </div>

            <div className="mt-5 grid grid-cols-3 sm:grid-cols-6 gap-3">
                {photos.map((p) => (
                    <div key={p.id} className="relative aspect-square rounded-xl overflow-hidden bg-brand-bgAlt border border-black/5" data-testid={`photo-thumb-${p.id}`}>
                        {urls[p.id] ? <img src={urls[p.id]} alt={p.name} className="w-full h-full object-cover" /> : <Loader2 className="w-5 h-5 animate-spin text-brand-sand absolute inset-0 m-auto" />}
                        <button type="button" onClick={() => remove(p)} className="absolute top-1 right-1 p-1 rounded-full bg-white/90 text-brand-ink hover:bg-white" data-testid={`photo-remove-${p.id}`} aria-label="Remove photo">
                            <X className="w-3.5 h-3.5" />
                        </button>
                    </div>
                ))}
                {photos.length < MAX_PHOTOS && (
                    <button type="button" onClick={() => inputRef.current?.click()} disabled={uploading}
                        className="aspect-square rounded-xl border-2 border-dashed border-brand-sandLight hover:border-brand-sage bg-brand-bg flex flex-col items-center justify-center gap-1 text-brand-ink2 transition-colors"
                        data-testid="photo-add">
                        {uploading ? <Loader2 className="w-5 h-5 animate-spin text-brand-sand" /> : <ImagePlus className="w-5 h-5" />}
                        <span className="text-[11px]">{uploading ? "Uploading" : "Add photo"}</span>
                    </button>
                )}
                <input ref={inputRef} type="file" accept="image/jpeg,image/png,image/webp" multiple className="hidden" onChange={pick} data-testid="photo-input" />
            </div>

            {photos.length > 0 && (
                <div className="mt-5 space-y-4">
                    <div className="space-y-3">
                        <Label>Label each uploaded photo</Label>
                        {photos.map((p, idx) => {
                            const metadata = photoMetadata?.[p.id] || {};
                            const update = (key, value) => {
                                onPhotoMetadataChange?.(p.id, { ...metadata, [key]: value });
                            };
                            return (
                                <div key={`meta-${p.id}`} className="rounded-xl border border-black/10 bg-brand-bgAlt p-3 space-y-2">
                                    <p className="text-sm font-medium text-brand-ink">Image {idx + 1}</p>
                                    <div className="grid sm:grid-cols-3 gap-2">
                                        <Input
                                            value={metadata.person_name || ""}
                                            onChange={(e) => update("person_name", e.target.value)}
                                            placeholder="Person name"
                                            className="h-10 bg-white"
                                            data-testid={`photo-meta-name-${p.id}`}
                                        />
                                        <Input
                                            value={metadata.role || ""}
                                            onChange={(e) => update("role", e.target.value)}
                                            placeholder="Role (child, mother...)"
                                            className="h-10 bg-white"
                                            data-testid={`photo-meta-role-${p.id}`}
                                        />
                                        <Input
                                            value={metadata.description || ""}
                                            onChange={(e) => update("description", e.target.value)}
                                            placeholder="Optional distinguishing detail"
                                            className="h-10 bg-white"
                                            data-testid={`photo-meta-description-${p.id}`}
                                        />
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                    <div className="space-y-2">
                        <Label>Additional photo notes (optional)</Label>
                        <Input value={notes} onChange={(e) => onNotes(e.target.value)} maxLength={300}
                            placeholder="Anything else the illustrator should keep in mind"
                            className="h-11 bg-brand-bg" data-testid="photo-notes" />
                    </div>
                    <label className="flex items-start gap-3 text-sm text-brand-ink2 cursor-pointer">
                        <input type="checkbox" checked={consent} onChange={(e) => onConsent(e.target.checked)} className="mt-0.5 w-4 h-4 accent-[#7C8B72]" data-testid="photo-consent" />
                        <span className="flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-brand-sage shrink-0" /> I have permission to use these photos (including of any children) and agree to the Photo Upload Policy.</span>
                    </label>
                </div>
            )}
        </div>
    );
}
