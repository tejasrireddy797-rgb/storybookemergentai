import { HERO_OCCASIONS, OCCASION_DETAILS, OCCASIONS, PAGE_TIERS, PRINT_PROVIDER_BASE_PRICE, PRINT_RETAIL_PRICE_BY_PAGE_COUNT, PRINT_SHIPPING_PRICE, TRADITIONS, tierForPages, bookPrice } from "./options";

describe("storybook pricing helpers", () => {
    test("charges the printed copy price at checkout", () => {
        expect(bookPrice({ page_count: 10, custom_prayer: false })).toBe(30.99);
    });

    test("exposes print pricing metadata for marketing pages", () => {
        const tier = tierForPages(10);
        expect(tier).toMatchObject({ pages: 10, price: 30.99, printPrice: 30.99 });
        expect(PAGE_TIERS.every((entry) => typeof entry.printPrice === "number")).toBe(true);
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

    test("keeps print retail shipping-inclusive above provider costs", () => {
        const providerTotal = PRINT_PROVIDER_BASE_PRICE + PRINT_SHIPPING_PRICE;
        for (const retail of Object.values(PRINT_RETAIL_PRICE_BY_PAGE_COUNT)) {
            const margin = Number((retail - providerTotal).toFixed(2));
            expect(margin).toBeGreaterThan(0);
        }
    });
});
