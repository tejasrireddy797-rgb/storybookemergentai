import { act } from "react";
import { createRoot } from "react-dom/client";

const mockNavigate = jest.fn();
jest.mock("react-router-dom", () => ({
    Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    useParams: () => ({ id: "book-1" }),
    useNavigate: () => mockNavigate,
    useSearchParams: () => [new URLSearchParams()],
}), { virtual: true });
jest.mock("@/lib/api", () => ({
    __esModule: true,
    default: { get: jest.fn(), put: jest.fn(), post: jest.fn() },
    formatApiErrorDetail: (err) => typeof err === "string" ? err : err.response?.data?.detail || "Request failed",
}), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("@/lib/options", () => require("../lib/options"), { virtual: true });
jest.mock("@/components/ui/button", () => ({ Button: (props) => <button {...props} /> }), { virtual: true });
jest.mock("@/components/ui/input", () => ({ Input: (props) => <input {...props} /> }), { virtual: true });
jest.mock("@/components/ui/textarea", () => ({ Textarea: (props) => <textarea {...props} /> }), { virtual: true });
jest.mock("@/components/ui/label", () => ({ Label: (props) => <label {...props} /> }), { virtual: true });
jest.mock("@/components/ui/select", () => ({
    Select: ({ children }) => <div>{children}</div>,
    SelectContent: ({ children }) => <div>{children}</div>,
    SelectItem: ({ children }) => <span>{children}</span>,
    SelectTrigger: ({ children }) => <div>{children}</div>,
    SelectValue: () => null,
}), { virtual: true });
jest.mock("@/components/Navbar", () => () => <nav />, { virtual: true });
jest.mock("@/components/Footer", () => () => <footer />, { virtual: true });
jest.mock("@/components/PhotoUploader", () => () => null, { virtual: true });
jest.mock("@/lib/photoMetadata", () => require("../lib/photoMetadata"), { virtual: true });
jest.mock("@/lib/storybookPayload", () => require("../lib/storybookPayload"), { virtual: true });
jest.mock("@/components/BookReader", () => ({ book, locked }) => (
    <div data-testid="reader" data-locked={String(locked)} data-back-message={book.back_cover_message}>{book.recipient_name} · {book.occasion} · {book.dedication} · {book.closing_blessing}</div>
), { virtual: true });
jest.mock("@/components/PreviewMetadataEditor", () => require("../components/PreviewMetadataEditor"), { virtual: true });
jest.mock("@/pages/Viewer", () => require("./Viewer"), { virtual: true });
jest.mock("@/pages/printOrder", () => require("./printOrder"), { virtual: true });
jest.mock("@/context/AuthContext", () => ({ useAuth: () => ({ user: { email: "reader@example.com" } }) }), { virtual: true });
jest.mock("sonner", () => ({ toast: { error: jest.fn(), warning: jest.fn(), success: jest.fn() } }));

const api = require("@/lib/api").default;
const PreviewBeforePay = require("./PreviewBeforePay").default;
const PrintStorybook = require("./PrintStorybook").default;
const Create = require("./Create").default;
const { toast } = require("sonner");
const book = {
    id: "book-1", title: "Original title", recipient_name: "Grace", occasion: "Birthday",
    dedication: "For you", closing_blessing: "With love", page_count: 20,
    pages: Array.from({ length: 20 }, (_, i) => ({ text: `Story ${i + 1}`, image_base64: `page-image-${i + 1}` })),
    status: "ready", is_preview: false, is_paid: false,
};

describe("preview and final print review", () => {
    let container;
    let root;
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        container = document.createElement("div");
        document.body.appendChild(container);
        root = createRoot(container);
        api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
            ? { tiers: [{ id: "storybook", print_amount: 3599 }] } : book }));
    });
    afterEach(async () => {
        await act(async () => root.unmount());
        container.remove();
        jest.clearAllMocks();
        jest.useRealTimers();
    });
    const render = async (component) => act(async () => root.render(component));
    const edit = async (selector, value) => {
        const input = container.querySelector(selector);
        await act(async () => {
            Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value").set.call(input, value);
            input.dispatchEvent(new Event("input", { bubbles: true }));
            input.dispatchEvent(new Event("change", { bubbles: true }));
        });
    };

    test("preview edits metadata in place, saves only allowed fields, then continues to existing checkout", async () => {
        await render(<PreviewBeforePay />);
        expect(api.get).toHaveBeenCalledWith("/storybooks/book-1");
        expect(container.querySelector('[data-testid="preview-limitation"]').textContent).toContain("Free preview: your complete 20-page storybook.");
        expect(container.querySelector('[data-testid="reader"]').dataset.locked).toBe("true");
        expect(container.querySelector("#preview-recipient").maxLength).toBe(60);
        expect(container.querySelector("#preview-occasion").tagName).toBe("INPUT");
        expect(container.querySelector("#preview-occasion").maxLength).toBe(100);
        expect(container.querySelector("#preview-dedication").maxLength).toBe(300);
        expect(container.querySelector("#preview-blessing").maxLength).toBe(300);
        await edit("#preview-recipient", "Hope");
        await edit("#preview-occasion", "Graduation");
        await edit("#preview-dedication", "New dedication");
        await edit("#preview-blessing", "New blessing");
        expect(container.querySelector('[data-testid="reader"]').textContent).toContain("Hope · Graduation · New dedication · New blessing");
        expect(container.querySelector('[data-testid="reader"]').dataset.backMessage).toBe("Graduation");
        const pay = container.querySelector('[data-testid="viewer-pay-print"]');
        expect(pay.textContent).toContain("Proceed to checkout");
        expect(pay.disabled).toBe(true);
        expect(api.put).not.toHaveBeenCalled();
        const metadata = { recipient_name: "Hope", occasion: "Graduation", dedication: "New dedication", closing_blessing: "New blessing" };
        api.put.mockResolvedValue({ data: { ...book, ...metadata, back_cover_message: metadata.occasion } });
        await act(async () => container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(api.put).toHaveBeenCalledWith("/storybooks/book-1/preview-edit", metadata);
        expect(api.post).not.toHaveBeenCalled();
        expect(container.querySelector('[data-testid="reader"]').dataset.backMessage).toBe("Graduation");
        expect(pay.disabled).toBe(false);
        await act(async () => pay.click());
        expect(mockNavigate).toHaveBeenCalledWith("/checkout/book-1");
    });

    test("creation posts the fixed 20-page product and navigates to the preview route", async () => {
        api.post.mockResolvedValue({ data: { id: "new-preview" } });
        await render(<Create />);
        expect(container.querySelector('[data-testid="create-total"]').textContent).toBe("$35.99");
        await edit('[data-testid="input-recipient"]', "Grace");
        await act(async () => container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(api.post).toHaveBeenCalledWith("/storybooks", expect.objectContaining({ recipient_name: "Grace", page_count: 20 }));
        expect(mockNavigate).toHaveBeenCalledWith("/preview/new-preview");
    });

    test("creation displays the configured price rather than the default", async () => {
        api.get.mockResolvedValue({ data: { tiers: [{ id: "storybook", print_amount: 4200 }] } });
        await render(<Create />);
        expect(container.querySelector('[data-testid="create-total"]').textContent).toBe("$42.00");
        expect(container.textContent).not.toContain("$35.99");
    });

    test("creation keeps free preview available without inventing a price when pricing fails", async () => {
        api.get.mockRejectedValue(new Error("Unavailable"));
        await render(<Create />);
        expect(container.querySelector('[data-testid="create-total"]').textContent).toBe("Pricing unavailable");
        expect(container.textContent).not.toContain("$35.99");
        expect(container.querySelector('[data-testid="generate-button"]').disabled).toBe(false);
    });

    test("creation displays backend preview-limit errors without imposing a local limit", async () => {
        api.post.mockRejectedValue({ response: { status: 429, data: { detail: "You have reached the free preview limit." } } });
        await render(<Create />);
        await edit('[data-testid="input-recipient"]', "Grace");
        await act(async () => container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(toast.error).toHaveBeenCalledWith("You have reached the free preview limit.");
        expect(mockNavigate).not.toHaveBeenCalled();
        expect(container.querySelector('[data-testid="generate-button"]').disabled).toBe(false);
    });

    test("backend save errors are displayed and unsaved changes cannot proceed to payment", async () => {
        await render(<PreviewBeforePay />);
        await edit("#preview-recipient", "Hope");
        api.put.mockRejectedValue({ response: { data: { detail: "Preview is no longer editable." } } });
        await act(async () => container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(container.querySelector('[role="alert"]').textContent).toBe("Preview is no longer editable.");
        expect(container.querySelector('[data-testid="viewer-pay-print"]').disabled).toBe(true);
    });

    test("name and dedication edits preserve custom back-cover wishes when occasion is unchanged", async () => {
        const customBook = { ...book, back_cover_message: "We love you more than words can say." };
        api.get.mockResolvedValue({ data: customBook });
        await render(<PreviewBeforePay />);
        await edit("#preview-recipient", "Hope");
        await edit("#preview-dedication", "New dedication");
        expect(container.querySelector('[data-testid="reader"]').dataset.backMessage).toBe(customBook.back_cover_message);
        api.put.mockResolvedValue({ data: { ...customBook, recipient_name: "Hope", dedication: "New dedication" } });
        await act(async () => container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(api.put).toHaveBeenCalledWith("/storybooks/book-1/preview-edit", {
            recipient_name: "Hope", occasion: "Birthday", dedication: "New dedication", closing_blessing: "With love",
        });
        expect(container.querySelector('[data-testid="reader"]').dataset.backMessage).toBe(customBook.back_cover_message);
    });

    test("cancel restores editor fields and the reader without requesting another preview", async () => {
        await render(<PreviewBeforePay />);
        await edit("#preview-recipient", "Hope");
        await edit("#preview-occasion", "Congratulations on your new chapter!");
        await edit("#preview-dedication", "New dedication");
        await edit("#preview-blessing", "New blessing");
        expect(container.querySelector('[data-testid="viewer-pay-print"]').disabled).toBe(true);
        await act(async () => container.querySelector('[data-testid="preview-cancel"]').click());
        expect(container.querySelector("#preview-recipient").value).toBe("Grace");
        expect(container.querySelector("#preview-occasion").value).toBe("Birthday");
        expect(container.querySelector("#preview-dedication").value).toBe("For you");
        expect(container.querySelector("#preview-blessing").value).toBe("With love");
        expect(container.querySelector('[data-testid="reader"]').textContent).toBe("Grace · Birthday · For you · With love");
        expect(container.querySelector('[data-testid="viewer-pay-print"]').disabled).toBe(false);
        expect(api.put).not.toHaveBeenCalled();
        expect(api.post).not.toHaveBeenCalled();
    });

    test("start over links to creation with a quota warning and cancellation, never a bypass endpoint", async () => {
        await render(<PreviewBeforePay />);
        expect(container.textContent).toContain("New previews are limited; editing these details doesn't use another preview");
        const startOver = container.querySelector('[data-testid="preview-start-over"]');
        expect(startOver.getAttribute("href")).toBe("/create");
        const confirm = jest.spyOn(window, "confirm").mockReturnValue(false);
        try {
            let allowed;
            await act(async () => { allowed = startOver.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true })); });
            expect(allowed).toBe(false);
            expect(confirm).toHaveBeenCalledWith(expect.stringContaining("counts toward your account's preview limit"));
            expect(api.post).not.toHaveBeenCalled();
        } finally {
            confirm.mockRestore();
        }
    });

    test("paid generation polls until ready, then presents final review instead of preview editing", async () => {
        jest.useFakeTimers();
        api.get.mockResolvedValueOnce({ data: { ...book, is_paid: true, status: "generating" } })
            .mockResolvedValueOnce({ data: { ...book, is_paid: true, is_preview: false } });
        await render(<PreviewBeforePay />);
        expect(container.querySelector('[data-testid="generating-overlay"]')).not.toBeNull();
        expect(container.textContent).toContain("Review the finished book before approving it for print");
        expect(container.querySelector('[data-testid="viewer-print"]')).toBeNull();
        await act(async () => jest.advanceTimersByTime(4000));
        expect(api.get).toHaveBeenCalledTimes(2);
        expect(container.querySelector('[data-testid="reader"]').dataset.locked).toBe("false");
        expect(container.querySelector('[data-testid="preview-edit-form"]')).toBeNull();
        expect(container.textContent).toContain("Explicit approval is required before printing");
        expect(container.querySelector('[data-testid="viewer-request-changes"]').getAttribute("href")).toBe("/contact");
        expect(container.querySelector('[data-testid="preview-start-over"]')).toBeNull();
        await act(async () => container.querySelector('[data-testid="viewer-print"]').click());
        expect(mockNavigate).toHaveBeenCalledWith("/print/book-1");
    });

    test("paid preview marked ready still waits for all illustrations before final review", async () => {
        jest.useFakeTimers();
        api.get.mockResolvedValue({ data: { ...book, is_paid: true, is_preview: true } });
        await render(<PreviewBeforePay />);
        expect(container.querySelector('[data-testid="generating-overlay"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="reader"]')).toBeNull();
        expect(container.querySelector('[data-testid="viewer-print"]')).toBeNull();
    });

    test("load errors preserve the backend error detail", async () => {
        api.get.mockRejectedValue({ response: { data: { detail: "Preview limit reached." } } });
        await render(<PreviewBeforePay />);
        expect(container.querySelector('[role="alert"]').textContent).toBe("Preview limit reached.");
    });

    test("paid generation failure directs to support, not a new unpaid preview", async () => {
        api.get.mockResolvedValue({ data: { ...book, is_paid: true, status: "failed", error: "Illustrations could not be completed." } });
        await render(<PreviewBeforePay />);
        expect(container.textContent).toContain("Your payment is recorded");
        expect(container.querySelector('[data-testid="viewer-try-again"]')).toBeNull();
        await act(async () => container.querySelector('[data-testid="viewer-support"]').click());
        expect(mockNavigate).toHaveBeenCalledWith("/contact");
    });

    test("failed preview illustrations offer a free retry that polls until the preview is ready", async () => {
        jest.useFakeTimers();
        const failed = { ...book, status: "failed", needs_review: true, error: "Illustration generation failed for page 4 and page 9." };
        const states = [failed, { ...book, status: "generating" }, failed, { ...book, status: "generating" }, book];
        api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
            ? { tiers: [{ id: "storybook", print_amount: 3599 }] } : states.shift() }));
        api.post.mockResolvedValue({ data: { ...book, status: "generating" } });
        await render(<PreviewBeforePay />);
        expect(container.querySelector('[data-testid="viewer-error-message"]').textContent).toContain("page 4 and page 9");
        expect(container.querySelector('[data-testid="viewer-support"]').getAttribute("href")).toBe("/contact");
        expect(container.querySelector('[data-testid="viewer-try-again"]')).not.toBeNull();
        await act(async () => container.querySelector('[data-testid="viewer-retry-generation"]').click());
        expect(api.post).toHaveBeenCalledWith("/storybooks/book-1/retry-generation");
        expect(container.querySelector('[data-testid="generating-overlay"]')).not.toBeNull();
        await act(async () => jest.advanceTimersByTime(4000));
        expect(container.querySelector('[data-testid="viewer-retry-generation"]')).not.toBeNull();
        await act(async () => container.querySelector('[data-testid="viewer-retry-generation"]').click());
        expect(api.post).toHaveBeenCalledTimes(2);
        await act(async () => jest.advanceTimersByTime(4000));
        expect(container.querySelector('[data-testid="reader"]')).not.toBeNull();
        expect(mockNavigate).not.toHaveBeenCalledWith("/create");
    });

    test("retry errors are shown and the retry button stays available", async () => {
        api.get.mockResolvedValue({ data: { ...book, status: "failed", needs_review: true, error: "Illustration generation failed for page 4." } });
        api.post.mockRejectedValue({ response: { data: { detail: "You already have storybooks being created." } } });
        await render(<PreviewBeforePay />);
        await act(async () => container.querySelector('[data-testid="viewer-retry-generation"]').click());
        expect(container.querySelector('[data-testid="viewer-retry-error"]').textContent).toBe("You already have storybooks being created.");
        expect(container.querySelector('[data-testid="viewer-retry-generation"]').disabled).toBe(false);
    });

    test("failures without failed illustrations keep the start again flow", async () => {
        api.get.mockResolvedValue({ data: { ...book, status: "failed", needs_review: false, error: "Our story engine is temporarily unavailable." } });
        await render(<PreviewBeforePay />);
        expect(container.querySelector('[data-testid="viewer-retry-generation"]')).toBeNull();
        await act(async () => container.querySelector('[data-testid="viewer-try-again"]').click());
        expect(mockNavigate).toHaveBeenCalledWith("/create");
    });

    test("print approval is explicitly unchecked, blocks submission, and is included only after checking", async () => {
        api.get.mockImplementation((path) => Promise.resolve({ data: path === "/print-orders" ? [] : { ...book, is_paid: true, is_preview: false } }));
        api.post.mockResolvedValue({ data: { orderId: "print-1", status: "submitted" } });
        await render(<PrintStorybook />);
        const summary = container.querySelector('[data-testid="print-pricing-summary"]');
        expect(summary.textContent).toContain("No payment due");
        expect(summary.textContent).not.toContain("$35.99");
        const submit = container.querySelector('[data-testid="print-order-submit"]');
        const approval = container.querySelector('[data-testid="print-approval"]');
        expect(approval.checked).toBe(false);
        expect(submit.disabled).toBe(true);
        const form = container.querySelector('[data-testid="print-order-form"]');
        await act(async () => form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(api.post).not.toHaveBeenCalled();
        await act(async () => approval.click());
        expect(submit.disabled).toBe(false);
        await act(async () => form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
        expect(api.post).toHaveBeenCalledWith("/checkout", expect.objectContaining({ approved_for_print: true, storybook_id: "book-1", page_count: 20 }));
    });

    test("a paid but still generating book cannot expose a print submission form", async () => {
        api.get.mockImplementation((path) => Promise.resolve({ data: path === "/print-orders" ? [] : { ...book, is_paid: true, status: "generating" } }));
        await render(<PrintStorybook />);
        expect(container.querySelector('[data-testid="print-not-ready"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="print-order-form"]')).toBeNull();
        expect(container.querySelector('a[href="/book/book-1"]')).not.toBeNull();
    });

    test("a paid preview cannot be approved for print until the full book is complete", async () => {
        api.get.mockImplementation((path) => Promise.resolve({ data: path === "/print-orders" ? [] : { ...book, is_paid: true, is_preview: true } }));
        await render(<PrintStorybook />);
        expect(container.querySelector('[data-testid="print-not-ready"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="print-order-form"]')).toBeNull();
        expect(api.post).not.toHaveBeenCalled();
    });
});
