import { composePhotoNotes, normalizePhotoEntry, serializePhotoMetadata } from "./photoMetadata";

describe("photo metadata helpers", () => {
    test("serializes multiple photos in upload order", () => {
        const photos = [
            normalizePhotoEntry({ id: "photo-1", person_name: "Akshadha", role: "child" }),
            normalizePhotoEntry({ id: "photo-2", person_name: "Suma", role: "mother" }),
        ];

        expect(serializePhotoMetadata(photos)).toEqual([
            { photo_id: "photo-1", person_name: "Akshadha", role: "child" },
            { photo_id: "photo-2", person_name: "Suma", role: "mother" },
        ]);
        expect(composePhotoNotes(photos, "")).toBe("Image 1: Akshadha — child\nImage 2: Suma — mother");
    });

    test("metadata for removed photo is excluded once photo list changes", () => {
        const photos = [
            normalizePhotoEntry({ id: "photo-2", person_name: "Suma", role: "mother" }),
        ];

        expect(serializePhotoMetadata(photos)).toEqual([
            { photo_id: "photo-2", person_name: "Suma", role: "mother" },
        ]);
    });

    test("keeps backward compatibility when metadata is omitted", () => {
        const photos = [normalizePhotoEntry({ id: "photo-1" })];

        expect(serializePhotoMetadata(photos)).toEqual([]);
        expect(composePhotoNotes(photos, "Child has curly hair")).toBe("Additional details: Child has curly hair");
    });
});
