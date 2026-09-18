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
};

export function matchesStorybookPrintOrder(order, storybookId) {
    return (order?.storybookId || order?.storybook_id) === storybookId;
}

export function buildPrintOrderPayload(form, book) {
    return {
        storybook_id: String(book?.id || book?._id || ""),
        page_count: Number(book?.page_count || 0),
        quantity: Math.max(1, Number(form.quantity) || 1),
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
