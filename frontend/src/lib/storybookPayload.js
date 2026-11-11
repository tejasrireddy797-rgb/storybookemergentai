import { BACK_COVER_MESSAGE_MAX, STORYBOOK_PAGE_COUNT } from "./options";
import { buildLabeledPhotoNotes, orderedPhotoMetadata } from "./photoMetadata";

// Front cover defaults to the first uploaded photo; back cover defaults to a different photo when one exists.
export function resolveCoverPhotoIds(photos, frontId = "", backId = "") {
    const ids = (photos || []).map((photo) => photo.id);
    if (!ids.length) return { front: "", back: "" };
    const front = ids.includes(frontId) ? frontId : ids[0];
    const back = ids.includes(backId) ? backId : (ids.find((id) => id !== front) || front);
    return { front, back };
}

export function buildCreateStorybookPayload({
    form,
    values,
    photos,
    photoMetadataById,
    photoNotes,
    photoConsent,
    frontCoverPhotoId,
    backCoverPhotoId,
    backCoverMessage,
}) {
    const metadata = orderedPhotoMetadata(photos, photoMetadataById);
    const hasStructuredPhotoMetadata = metadata.some((entry) => entry.person_name || entry.role || entry.description);
    const covers = resolveCoverPhotoIds(photos, frontCoverPhotoId, backCoverPhotoId);
    return {
        ...form,
        values,
        page_count: STORYBOOK_PAGE_COUNT,
        photo_ids: (photos || []).map((photo) => photo.id),
        photo_notes: buildLabeledPhotoNotes(metadata, photoNotes),
        photo_consent: photoConsent,
        front_cover_photo_id: covers.front,
        back_cover_photo_id: covers.back,
        back_cover_message: String(backCoverMessage || "").replace(/\s+/g, " ").trim().slice(0, BACK_COVER_MESSAGE_MAX),
        ...(hasStructuredPhotoMetadata ? { photo_metadata: metadata } : {}),
    };
}
