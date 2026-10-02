import { STORYBOOK, STORYBOOK_PAGE_COUNT, STORYBOOK_PRICE, bookPrice } from "../lib/options";

describe("pricing metadata", () => {
    test("exposes one shipping-inclusive Storybook price", () => {
        expect(STORYBOOK.name).toBe("Storybook");
        expect(STORYBOOK_PAGE_COUNT).toBe(20);
        expect(STORYBOOK_PRICE).toBe(40.99);
        expect(bookPrice({ page_count: 20 })).toBe(STORYBOOK_PRICE);
        expect(STORYBOOK.features).toContain("Standard shipping included");
    });
});
