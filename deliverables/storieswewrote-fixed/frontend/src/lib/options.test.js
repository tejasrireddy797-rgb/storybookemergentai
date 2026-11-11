import * as options from "./options";
import { BACK_COVER_MESSAGE_MAX, HERO_OCCASIONS, OCCASION_DETAILS, OCCASIONS, STORYBOOK, STORYBOOK_PAGE_COUNT, STORYBOOK_PRICE, TRADITIONS, bookPrice, isCurrentStorybookFormat } from "./options";

describe("storybook pricing helpers", () => {
    test("offers a single 20-page Storybook at one price", () => {
        expect(STORYBOOK_PAGE_COUNT).toBe(20);
        expect(STORYBOOK).toMatchObject({ id: "storybook", name: "Storybook", pages: 20, price: 35.99 });
        expect(STORYBOOK_PRICE).toBe(35.99);
        expect(bookPrice({ page_count: 20 })).toBe(35.99);
        expect(BACK_COVER_MESSAGE_MAX).toBe(300);
    });

    test("no longer exposes selectable page tiers or add-ons", () => {
        expect(options.PAGE_TIERS).toBeUndefined();
        expect(options.tierForPages).toBeUndefined();
        expect(options.CUSTOM_PRAYER_PRICE).toBeUndefined();
        expect(STORYBOOK.features.join(" ")).toMatch(/front cover/i);
        expect(STORYBOOK.features.join(" ")).toMatch(/back cover/i);
    });

    test("recognises legacy page counts as earlier formats", () => {
        expect(isCurrentStorybookFormat({ page_count: 20 })).toBe(true);
        expect(isCurrentStorybookFormat({ page_count: 10 })).toBe(false);
        expect(isCurrentStorybookFormat({})).toBe(false);
    });

    test("exposes the two supported faith traditions", () => {
        expect(TRADITIONS).toEqual(["Christian", "Non-Christian"]);
    });

    test("limits public occasion options to common options", () => {
        expect(OCCASIONS).toEqual([
            "Birthday",
            "Wedding / Anniversary",
            "Family Milestone",
            "Celebration",
            "Thank You",
            "New Baby",
            "Graduation",
            "Other",
        ]);
    });

    test("gives every occasion card a distinct image", () => {
        const images = OCCASION_DETAILS.map((o) => o.image);
        expect(images.every((image) => typeof image === "string" && image.length > 0)).toBe(true);
        expect(new Set(images).size).toBe(images.length);
    });

    test("landing occasion highlights reuse neutral occasion copy and imagery", () => {
        expect(HERO_OCCASIONS.map((o) => o.title)).toEqual(["Birthday", "Wedding / Anniversary", "Graduation"]);
        for (const hero of HERO_OCCASIONS) {
            const occasion = OCCASION_DETAILS.find((o) => o.title === hero.title);
            expect(hero.desc).toBe(occasion.desc);
            expect(hero.url).toBe(occasion.image);
        }
    });
});
