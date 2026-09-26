export function normalizePhotoEntry(photo) {
    return {
        ...photo,
        person_name: photo?.person_name || "",
        role: photo?.role || "",
    };
}

export function serializePhotoMetadata(photos = []) {
    return photos
        .map((photo) => ({
            photo_id: photo.id,
            person_name: (photo.person_name || "").trim(),
            role: (photo.role || "").trim(),
        }))
        .filter((item) => item.photo_id && (item.person_name || item.role));
}

export function composePhotoNotes(photos = [], notes = "") {
    const metadataLines = serializePhotoMetadata(photos).map((item, index) => {
        const label = item.person_name || "Name not provided";
        return `Image ${index + 1}: ${label}${item.role ? ` — ${item.role}` : ""}`;
    });
    const freeform = (notes || "").trim();
    if (freeform) metadataLines.push(`Additional details: ${freeform}`);
    return metadataLines.join("\n");
}
