import { buildPrintOrderPayload, matchesStorybookPrintOrder } from "./printOrder";

describe("print order helpers", () => {
    test("buildPrintOrderPayload normalizes quantity, trims fields, and uppercases country", () => {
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
            },
            { id: "book-1", page_count: 10 },
        );

        expect(payload).toEqual({
            storybook_id: "book-1",
            page_count: 10,
            quantity: 2,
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

    test("matchesStorybookPrintOrder accepts camelCase and snake_case ids", () => {
        expect(matchesStorybookPrintOrder({ storybookId: "book-1" }, "book-1")).toBe(true);
        expect(matchesStorybookPrintOrder({ storybook_id: "book-1" }, "book-1")).toBe(true);
        expect(matchesStorybookPrintOrder({ storybookId: "book-2" }, "book-1")).toBe(false);
    });
});
