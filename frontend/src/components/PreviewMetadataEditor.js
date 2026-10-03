import { useState } from "react";
import { Link } from "react-router-dom";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

export const previewMetadata = (book) => ({
    recipient_name: book.recipient_name || "",
    occasion: book.occasion || "",
    dedication: book.dedication || "",
    closing_blessing: book.closing_blessing || "",
});

export default function PreviewMetadataEditor({ book, onDraft, onSaved, onBusy }) {
    const [form, setForm] = useState(() => previewMetadata(book));
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [saved, setSaved] = useState(false);
    const change = (field, value) => {
        const next = { ...form, [field]: value };
        setForm(next);
        setSaved(false);
        onDraft(next);
    };
    const save = async (event) => {
        event.preventDefault();
        setSaving(true);
        onBusy(true);
        setError("");
        try {
            const { data } = await api.put(`/storybooks/${book.id}/preview-edit`, form);
            setForm(previewMetadata(data));
            onSaved(data);
            setSaved(true);
        } catch (err) {
            setError(formatApiErrorDetail(err));
        } finally {
            setSaving(false);
            onBusy(false);
        }
    };
    const cancel = () => {
        setForm(previewMetadata(book));
        setError("");
        setSaved(false);
        onDraft(null);
    };

    return (
        <form onSubmit={save} className="mx-auto w-full max-w-4xl rounded-2xl bg-brand-bg p-6 mb-6 text-brand-ink" data-testid="preview-edit-form">
            <h2 className="font-serif text-2xl">Personalize your preview</h2>
            <p className="mt-2 text-sm text-brand-ink2">Edit these details in place before paying. Story text and illustrations cannot be edited or regenerated. Save changes before checkout.</p>
            <p id="preview-limit-note" className="mt-2 text-sm text-brand-ink2">New previews are limited; editing these details doesn&apos;t use another preview. Starting over requests a new preview and is subject to your account&apos;s preview limit.</p>
            <fieldset disabled={saving} className="mt-4 grid sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                    <Label htmlFor="preview-recipient">Recipient's name</Label>
                    <Input id="preview-recipient" required maxLength={60} value={form.recipient_name} onChange={(e) => change("recipient_name", e.target.value)} />
                </div>
                <div className="space-y-2">
                    <Label htmlFor="preview-occasion">Occasion / wishes</Label>
                    <Input id="preview-occasion" required maxLength={100} placeholder="e.g. Happy graduation! We're so proud of you." value={form.occasion} onChange={(e) => change("occasion", e.target.value)} />
                </div>
                <div className="space-y-2">
                    <Label htmlFor="preview-dedication">Dedication</Label>
                    <Textarea id="preview-dedication" maxLength={300} value={form.dedication} onChange={(e) => change("dedication", e.target.value)} />
                </div>
                <div className="space-y-2">
                    <Label htmlFor="preview-blessing">Closing blessing</Label>
                    <Textarea id="preview-blessing" maxLength={300} value={form.closing_blessing} onChange={(e) => change("closing_blessing", e.target.value)} />
                </div>
            </fieldset>
            {error && <p role="alert" className="mt-3 text-destructive">{error}</p>}
            {saved && <p role="status" className="mt-3 text-brand-sageDark">Preview details saved.</p>}
            <div className="mt-4 flex flex-wrap items-center gap-3">
                <Button type="submit" disabled={saving} className="rounded-full bg-brand-sand text-white">{saving ? "Saving…" : "Save preview details"}</Button>
                <Button type="button" disabled={saving} onClick={cancel} variant="outline" className="rounded-full" data-testid="preview-cancel">Cancel changes</Button>
                <Link to="/create" aria-describedby="preview-limit-note" className="text-sm underline" data-testid="preview-start-over" onClick={(event) => {
                    if (saving || !window.confirm("Starting over requests a new preview and counts toward your account's preview limit. Editing these details doesn't use another preview. Continue?")) event.preventDefault();
                }}>Start over</Link>
            </div>
        </form>
    );
}
