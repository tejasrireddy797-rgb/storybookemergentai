import { STORYBOOK_PAGE_COUNT } from "../lib/options";

export const blankPrintOrderForm = {
    contact_email: "",
    quantity: "1",
    name: "",
    street1: "",
    street2: "",
    city: "",
    state_code: "",
    country_code: "US",
    postcode: "",
    phone_number: "",
    approved_for_print: false,
};

export function matchesStorybookPrintOrder(order, storybookId) {
    return (order?.storybookId || order?.storybook_id) === storybookId;
}

export function buildPrintOrderPayload(form, book) {
    return {
        storybook_id: String(book?.id || book?._id || ""),
        // Every Storybook is printed as exactly 20 interior pages; the backend rejects anything else.
        page_count: STORYBOOK_PAGE_COUNT,
        // Each paid Storybook covers exactly one printed copy.
        quantity: 1,
        approved_for_print: form.approved_for_print === true,
        contact_email: String(form.contact_email || "").trim(),
        shipping_level: "MAIL",
        shipping_address: {
            name: String(form.name || "").trim(),
            street1: String(form.street1 || "").trim(),
            street2: String(form.street2 || "").trim(),
            city: String(form.city || "").trim(),
            state_code: String(form.state_code || "").trim(),
            country_code: String(form.country_code || "").trim().toUpperCase(),
            postcode: String(form.postcode || "").trim(),
            phone_number: String(form.phone_number || "").trim(),
        },
    };
}
