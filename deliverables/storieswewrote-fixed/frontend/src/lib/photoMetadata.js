export function prunePhotoMetadataByIds(photoMetadataById, photos) {
    const allowed = new Set((photos || []).map((photo) => photo.id));
    return Object.fromEntries(
        Object.entries(photoMetadataById || {}).filter(([photoId]) => allowed.has(photoId)),
    );
}

export function orderedPhotoMetadata(photos, photoMetadataById) {
    return (photos || []).map((photo) => {
        const metadata = photoMetadataById?.[photo.id] || {};
        return {
            photo_id: photo.id,
            person_name: String(metadata.person_name || "").trim(),
            role: String(metadata.role || "").trim(),
            description: String(metadata.description || "").trim(),
        };
    });
}

export function buildLabeledPhotoNotes(photoMetadata, freeformNotes = "") {
    const labels = (photoMetadata || [])
        .map((meta, idx) => {
            const personName = String(meta?.person_name || "").trim();
            const role = String(meta?.role || "").trim();
            const description = String(meta?.description || "").trim();
            if (!personName && !role && !description) return "";
            let line = `Image ${idx + 1}: ${personName || "unnamed person"}`;
            if (role) line += ` — ${role}`;
            if (description) line += `. ${description}`;
            if (!/[.!?]$/.test(line)) line += ".";
            return line;
        })
        .filter(Boolean);
    const notes = String(freeformNotes || "").trim();
    if (labels.length && notes) return `${labels.join(" ")} ${notes}`;
    if (labels.length) return labels.join(" ");
    return notes;
}
