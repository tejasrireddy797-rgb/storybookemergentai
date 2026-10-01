import {
    PAGE_TIERS,
    PRINT_RETAIL_PRICE_BY_PAGE_COUNT,
    PRINT_SHIPPING_PRICE,
    printPriceForPages,
    tierForPages,
} from "../lib/options";

describe("pricing metadata", () => {
    test("exposes print pricing with shipping included", () => {
        expect(PRINT_SHIPPING_PRICE).toBe(7.6);
        expect(printPriceForPages(10)).toBe(30.99);

        for (const tier of PAGE_TIERS) {
            expect(tier.printPrice).toBe(PRINT_RETAIL_PRICE_BY_PAGE_COUNT[tier.pages]);
        }
        expect(PRINT_RETAIL_PRICE_BY_PAGE_COUNT).toEqual({ 5: 25.99, 10: 30.99, 15: 35.99, 20: 40.99 });
        expect(tierForPages(10).price).toBe(30.99);
    });
});
