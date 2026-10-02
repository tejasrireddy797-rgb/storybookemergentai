import { buildSlides } from "./BookReader";

const pages = Array.from({ length: 20 }, (_, i) => ({ text: `Page ${i + 1} text`, image_base64: "" }));

describe("buildSlides", () => {
    test("shows all 20 Storybook pages between the cover and the back cover message", () => {
        const slides = buildSlides({ page_count: 20, pages, back_cover_message: "Happy birthday, Grace!" });
        expect(slides[0].type).toBe("cover");
        expect(slides.filter((s) => s.type === "page")).toHaveLength(20);
        expect(slides[slides.length - 1]).toMatchObject({ type: "back", label: "Back cover" });
    });

    test("keeps earlier-format books readable without a back cover message", () => {
        const slides = buildSlides({ page_count: 10, pages: pages.slice(0, 10), custom_prayer: "A prayer" });
        expect(slides.filter((s) => s.type === "page")).toHaveLength(10);
        expect(slides.some((s) => s.type === "prayer")).toBe(true);
        expect(slides.some((s) => s.type === "back")).toBe(false);
    });
});
