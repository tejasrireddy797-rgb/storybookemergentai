import { buildLabeledPhotoNotes, orderedPhotoMetadata, prunePhotoMetadataByIds } from "./photoMetadata";

describe("photo metadata helpers", () => {
    test("orderedPhotoMetadata preserves photo ordering", () => {
        const photos = [{ id: "p2" }, { id: "p1" }];
        const metadataById = {
            p1: { person_name: "Priya", role: "mother", description: "" },
            p2: { person_name: "Akshadha", role: "child", description: "curly hair" },
        };
        expect(orderedPhotoMetadata(photos, metadataById)).toEqual([
            { photo_id: "p2", person_name: "Akshadha", role: "child", description: "curly hair" },
            { photo_id: "p1", person_name: "Priya", role: "mother", description: "" },
        ]);
    });

    test("buildLabeledPhotoNotes supports backward-compatible notes omission", () => {
        expect(buildLabeledPhotoNotes([], "")).toBe("");
        expect(buildLabeledPhotoNotes([], "Sarah and her mom")).toBe("Sarah and her mom");
    });

    test("buildLabeledPhotoNotes serializes labeled image mapping", () => {
        const notes = buildLabeledPhotoNotes(
            [
                { person_name: "Akshadha", role: "child", description: "" },
                { person_name: "Priya", role: "mother", description: "short hair" },
            ],
            "Please keep both smiling",
        );
        expect(notes).toContain("Image 1: Akshadha — child.");
        expect(notes).toContain("Image 2: Priya — mother. short hair.");
        expect(notes).toContain("Please keep both smiling");
    });

    test("prunePhotoMetadataByIds removes metadata for removed photos", () => {
        const photos = [{ id: "p2" }];
        const metadataById = {
            p1: { person_name: "Removed", role: "father", description: "" },
            p2: { person_name: "Kept", role: "child", description: "" },
        };
        expect(prunePhotoMetadataByIds(metadataById, photos)).toEqual({
            p2: { person_name: "Kept", role: "child", description: "" },
        });
    });
});
