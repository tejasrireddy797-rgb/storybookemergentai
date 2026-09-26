import { PAGE_TIERS, tierForPages, bookPrice } from "./options";

describe("storybook pricing helpers", () => {
    test("retains digital unlock pricing for checkout calculations", () => {
        expect(bookPrice({ page_count: 10, custom_prayer: false })).toBe(14.99);
    });

    test("exposes print pricing metadata for marketing pages", () => {
        const tier = tierForPages(10);
        expect(tier).toMatchObject({ pages: 10, price: 14.99, printPrice: 34.99 });
        expect(PAGE_TIERS.every((entry) => typeof entry.printPrice === "number")).toBe(true);
    });
});
