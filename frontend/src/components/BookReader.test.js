import { buildSlides } from "./BookReader";
import BookReader from "./BookReader";
import { renderToStaticMarkup } from "react-dom/server";
import { act } from "react";
import { createRoot } from "react-dom/client";

jest.mock("framer-motion", () => ({
    AnimatePresence: ({ children }) => children,
    motion: { div: ({ initial, animate, exit, transition, custom, ...props }) => <div {...props} /> },
}));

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

    test("locked previews show all 20 pages, prayer and personalizable covers", () => {
        const slides = buildSlides({ page_count: 20, pages, custom_prayer: "Prayer" }, true);
        expect(slides.filter((slide) => slide.type === "page")).toHaveLength(20);
        expect(slides[1]).toMatchObject({ page_number: 1, label: "Page 1 of 20", text: "Page 1 text" });
        expect(slides[20]).toMatchObject({ page_number: 20, label: "Page 20 of 20", text: "Page 20 text" });
        expect(slides.slice(-3).map((slide) => slide.type)).toEqual(["prayer", "closing", "back"]);
    });

    test("the legacy preview flag preserves watermarking without hiding story pages", () => {
        const preview = { page_count: 20, pages, is_paid: true, is_preview: true };
        expect(buildSlides(preview, false).filter((slide) => slide.type === "page")).toHaveLength(20);
        const markup = renderToStaticMarkup(<BookReader book={preview} />);
        expect(markup).toContain("watermarked");
    });

    test("front cover renders the edited recipient, occasion and dedication", () => {
        const markup = renderToStaticMarkup(<BookReader locked book={{
            recipient_name: "New recipient", occasion: "Graduation", dedication: "Updated dedication",
            title: "Original story title", page_count: 20, pages,
        }} />);
        expect(markup).toContain("New recipient");
        expect(markup).toContain("Graduation");
        expect(markup).toContain("Updated dedication");
    });

    test("locked navigation exposes every story page and current back-cover metadata", async () => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        const container = document.createElement("div");
        document.body.appendChild(container);
        const root = createRoot(container);
        try {
            await act(async () => root.render(<BookReader locked book={{
                recipient_name: "Hope", occasion: "Graduation", closing_blessing: "Edited blessing",
                cover_image: "data:image/jpeg;base64,front", back_cover_image: "data:image/jpeg;base64,back",
                page_count: 20, pages,
            }} />));
            const frontImage = container.querySelector('img[alt="Front cover photo"]');
            expect(frontImage.getAttribute("src")).toBe("data:image/jpeg;base64,front");
            expect(frontImage.parentElement.classList.contains("hidden")).toBe(false);
            for (let page = 1; page <= 20; page++) {
                await act(async () => container.querySelector('[data-testid="viewer-next"]').click());
                expect(container.querySelector('[data-testid="page-text"]').textContent).toBe(`Page ${page} text`);
            }
            await act(async () => container.querySelector('[data-testid="viewer-next"]').click());
            expect(container.textContent).toContain("Edited blessing");
            await act(async () => container.querySelector('[data-testid="viewer-next"]').click());
            expect(container.querySelector('[data-testid="slide-back-cover"]').textContent).toContain("For Hope");
            const backImage = container.querySelector('img[alt="Back cover photo"]');
            expect(backImage.getAttribute("src")).toBe("data:image/jpeg;base64,back");
            expect(backImage.parentElement.classList.contains("hidden")).toBe(false);
            expect(container.textContent).toContain("Graduation");
            expect(container.textContent).toContain("Edited blessing");
            expect(container.querySelector('[data-testid="viewer-next"]')).toBeNull();
        } finally {
            await act(async () => root.unmount());
            container.remove();
        }
    });

    test.each([
        ["distinct wishes and blessing", "Congratulations on your graduation!", "May hope and joy follow you.", true],
        ["matching wishes and blessing", "May hope and joy follow you.", "May hope and joy follow you.", false],
        ["blessing without separate wishes", "", "May hope and joy follow you.", false],
        ["distinct wishes and blessing without photos", "Congratulations on your graduation!", "May hope and joy follow you.", true, false],
    ])("paid cover review shows %s without duplicating the blessing", async (_, message, blessing, distinct, withPhotos = true) => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        const container = document.createElement("div");
        document.body.appendChild(container);
        const root = createRoot(container);
        const book = {
            recipient_name: "Hope", occasion: "Graduation", dedication: "We are proud of you.",
            back_cover_message: message, closing_blessing: blessing,
            cover_image: withPhotos ? "data:image/jpeg;base64,front" : "", back_cover_image: withPhotos ? "data:image/jpeg;base64,back" : "",
            page_count: 20, pages, is_paid: true, is_preview: false,
        };
        try {
            expect(buildSlides(book).filter((slide) => slide.type === "page")).toHaveLength(20);
            await act(async () => root.render(<BookReader book={book} />));
            expect(container.textContent).toContain("We are proud of you.");
            while (container.querySelector('[data-testid="viewer-next"]')) {
                await act(async () => container.querySelector('[data-testid="viewer-next"]').click());
            }
            const back = container.querySelector('[data-testid="slide-back-cover"]');
            const backPhoto = back.querySelector('img[alt="Back cover photo"]');
            if (withPhotos) expect(backPhoto.getAttribute("src")).toBe(book.back_cover_image);
            else expect(backPhoto).toBeNull();
            expect(back.querySelector('[data-testid="back-cover-message"]').textContent).toBe(message || blessing);
            const extraBlessing = back.querySelector('[data-testid="back-cover-blessing"]');
            if (distinct) expect(extraBlessing.textContent).toBe(blessing);
            else expect(extraBlessing).toBeNull();
            expect(back.textContent.split(blessing)).toHaveLength(2);
        } finally {
            await act(async () => root.unmount());
            container.remove();
        }
    });
});
