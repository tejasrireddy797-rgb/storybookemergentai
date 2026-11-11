import { buildPrintOrderPayload, matchesStorybookPrintOrder } from "./printOrder";

describe("print order helpers", () => {
    test("buildPrintOrderPayload always requests one 20-page Storybook, trims fields, and uppercases country", () => {
        const payload = buildPrintOrderPayload(
            {
                contact_email: " parent@example.com ",
                quantity: "2",
                name: " Parent ",
                street1: " 123 Main ",
                street2: " Apt 4 ",
                city: " Charlotte ",
                state_code: " nc ",
                country_code: "us",
                postcode: " 28202 ",
                phone_number: " 555-1212 ",
                approved_for_print: true,
            },
            { id: "book-1", page_count: 20 },
        );

        expect(payload).toEqual({
            storybook_id: "book-1",
            page_count: 20,
            quantity: 1,
            approved_for_print: true,
            contact_email: "parent@example.com",
            shipping_level: "MAIL",
            shipping_address: {
                name: "Parent",
                street1: "123 Main",
                street2: "Apt 4",
                city: "Charlotte",
                state_code: "nc",
                country_code: "US",
                postcode: "28202",
                phone_number: "555-1212",
            },
        });
    });

    test("buildPrintOrderPayload never sends a legacy page count", () => {
        const payload = buildPrintOrderPayload({ quantity: "1", country_code: "us" }, { id: "book-1", page_count: 10 });
        expect(payload.page_count).toBe(20);
        expect(payload.quantity).toBe(1);
    });

    test("matchesStorybookPrintOrder accepts camelCase and snake_case ids", () => {
        expect(matchesStorybookPrintOrder({ storybookId: "book-1" }, "book-1")).toBe(true);
        expect(matchesStorybookPrintOrder({ storybook_id: "book-1" }, "book-1")).toBe(true);
        expect(matchesStorybookPrintOrder({ storybookId: "book-2" }, "book-1")).toBe(false);
    });

    test("never infers print approval from payment or truthy values", () => {
        expect(buildPrintOrderPayload({}, { id: "book-1", is_paid: true }).approved_for_print).toBe(false);
        expect(buildPrintOrderPayload({ approved_for_print: "true" }, { id: "book-1" }).approved_for_print).toBe(false);
    });
});
