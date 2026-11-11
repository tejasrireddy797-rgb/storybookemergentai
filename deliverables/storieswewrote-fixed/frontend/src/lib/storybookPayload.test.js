import { buildCreateStorybookPayload, resolveCoverPhotoIds } from "./storybookPayload";

const photos = [{ id: "p1", name: "a.jpg" }, { id: "p2", name: "b.jpg" }];

describe("Storybook creation payload", () => {
    test("always requests a 20-page Storybook with cover choices and message", () => {
        const payload = buildCreateStorybookPayload({
            form: { recipient_name: "Grace", occasion: "Birthday", page_count: 10 },
            values: ["Love"],
            photos,
            photoMetadataById: { p1: { person_name: "Grace" } },
            photoNotes: "",
            photoConsent: true,
            frontCoverPhotoId: "p2",
            backCoverPhotoId: "p1",
            backCoverMessage: "  Happy   birthday,\n Grace!  ",
        });
        expect(payload.page_count).toBe(20);
        expect(payload.front_cover_photo_id).toBe("p2");
        expect(payload.back_cover_photo_id).toBe("p1");
        expect(payload.back_cover_message).toBe("Happy birthday, Grace!");
        expect(payload.photo_ids).toEqual(["p1", "p2"]);
        expect(payload).not.toHaveProperty("custom_prayer_request");
    });

    test("caps the back cover message at 300 characters", () => {
        const payload = buildCreateStorybookPayload({
            form: {}, values: [], photos: [], photoMetadataById: {}, photoNotes: "", photoConsent: false,
            backCoverMessage: "x".repeat(400),
        });
        expect(payload.back_cover_message).toHaveLength(300);
        expect(payload.front_cover_photo_id).toBe("");
        expect(payload.back_cover_photo_id).toBe("");
    });

    test("defaults cover photos and drops removed selections", () => {
        expect(resolveCoverPhotoIds(photos)).toEqual({ front: "p1", back: "p2" });
        expect(resolveCoverPhotoIds([photos[0]], "gone", "gone")).toEqual({ front: "p1", back: "p1" });
        expect(resolveCoverPhotoIds([], "p1", "p2")).toEqual({ front: "", back: "" });
    });
});
