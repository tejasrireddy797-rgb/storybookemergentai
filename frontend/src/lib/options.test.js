import { OCCASIONS, PAGE_TIERS, PRINT_PROVIDER_BASE_PRICE, PRINT_RETAIL_PRICE_BY_PAGE_COUNT, PRINT_SHIPPING_PRICE, TRADITIONS, isChristianTradition, tierForPages, bookPrice } from "./options";

describe("storybook pricing helpers", () => {
    test("retains digital unlock pricing for checkout calculations", () => {
        expect(bookPrice({ page_count: 10, custom_prayer: false })).toBe(14.99);
    });

    test("exposes print pricing metadata for marketing pages", () => {
        const tier = tierForPages(10);
        expect(tier).toMatchObject({ pages: 10, price: 14.99, printPrice: 26.99 });
        expect(PAGE_TIERS.every((entry) => typeof entry.printPrice === "number")).toBe(true);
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

    test("uses Christian and Non-Christian denomination choices", () => {
        expect(TRADITIONS).toEqual(["Christian", "Non-Christian"]);
        expect(isChristianTradition("Christian")).toBe(true);
        expect(isChristianTradition("Non-Christian")).toBe(false);
    });

    test("keeps print retail shipping-inclusive with a $5-$7 margin over provider costs", () => {
        const providerTotal = PRINT_PROVIDER_BASE_PRICE + PRINT_SHIPPING_PRICE;
        for (const retail of Object.values(PRINT_RETAIL_PRICE_BY_PAGE_COUNT)) {
            const margin = Number((retail - providerTotal).toFixed(2));
            expect(margin).toBeGreaterThanOrEqual(5);
            expect(margin).toBeLessThanOrEqual(7);
        }
    });
});
