import { PAGE_TIERS, PRINT_SHIPPING_PRICE, printPriceForPages, tierForPages } from "../lib/options";

describe("pricing metadata", () => {
    test("exposes print pricing with shipping included", () => {
        expect(PRINT_SHIPPING_PRICE).toBe(7.6);
        expect(printPriceForPages(10)).toBe(26.99);

        for (const tier of PAGE_TIERS) {
            expect(tier.printPrice).toBe(26.99);
        }
        expect(tierForPages(10).price).toBe(14.99);
    });
});
