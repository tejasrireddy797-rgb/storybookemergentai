import { renderToStaticMarkup } from "react-dom/server";
import { act } from "react";
import { createRoot } from "react-dom/client";
import fs from "fs";
import path from "path";

const mockNavigate = jest.fn();
jest.mock("react-router-dom", () => ({
    Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    NavLink: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    useNavigate: () => mockNavigate,
    useParams: () => ({ id: "book-1" }),
    useSearchParams: () => [new URLSearchParams("session_id=cs_1&book=book-1")],
}), { virtual: true });

jest.mock("@/components/Navbar", () => () => <nav>Navbar</nav>, { virtual: true });
jest.mock("@/components/Footer", () => () => <footer>Footer</footer>, { virtual: true });
jest.mock("@/components/CookieBanner", () => () => <div>CookieBanner</div>, { virtual: true });
jest.mock("@/components/ui/button", () => ({ Button: ({ children, ...props }) => <button {...props}>{children}</button> }), { virtual: true });
jest.mock("@/components/BookReader", () => () => <div>BookReader</div>, { virtual: true });
jest.mock("@/components/PreviewMetadataEditor", () => () => <div>Preview metadata</div>, { virtual: true });
jest.mock("@/components/PageShell", () => ({ title, intro, children }) => <main><h1>{title}</h1><p>{intro}</p>{children}</main>, { virtual: true });
jest.mock("@/pages/printOrder", () => ({
    blankPrintOrderForm: { quantity: "1", country_code: "US" },
    buildPrintOrderPayload: jest.fn(),
    matchesStorybookPrintOrder: jest.fn(),
}), { virtual: true });
jest.mock("@/components/ui/input", () => ({ Input: (props) => <input {...props} /> }), { virtual: true });
jest.mock("@/components/ui/label", () => ({ Label: (props) => <label {...props} /> }), { virtual: true });
jest.mock("@/components/ui/textarea", () => ({ Textarea: (props) => <textarea {...props} /> }), { virtual: true });
jest.mock("@/lib/api", () => ({ __esModule: true, default: { get: jest.fn() }, formatApiErrorDetail: () => "Error" }), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("@/context/AuthContext", () => ({ useAuth: () => ({ user: { email: "reader@example.com" } }) }), { virtual: true });

const mockOccasionDetails = [
    { title: "Birthday", group: "Celebrations", desc: "Celebrate another year with a joyful, personalized keepsake.", image: "https://example.com/birthday.jpg" },
    { title: "Graduation", group: "Milestones", desc: "Capture pride and encouragement for a new chapter ahead.", image: "https://example.com/graduation.jpg" },
];

jest.mock("@/lib/options", () => ({
    OCCASION_DETAILS: mockOccasionDetails,
    OCCASION_GROUPS: ["Celebrations", "Milestones"],
    HERO_OCCASIONS: [
        { title: "Birthday", desc: "Celebrate another year with a joyful, personalized keepsake.", url: "https://example.com/birthday.jpg" },
        { title: "Wedding / Anniversary", desc: "Honor love, commitment, and shared memories.", url: "https://example.com/wedding.jpg" },
        { title: "Graduation", desc: "Capture pride and encouragement for a new chapter ahead.", url: "https://example.com/graduation.jpg" },
    ],
    STORYBOOK: { id: "storybook", name: "Storybook", pages: 20, price: 35.99, features: ["Standard shipping included"] },
    STORYBOOK_PAGE_COUNT: 20,
    STORYBOOK_PRICE: 35.99,
    BACK_COVER_MESSAGE_MAX: 300,
    money: (n) => `$${Number(n).toFixed(2)}`,
    bookPrice: () => 35.99,
    isCurrentStorybookFormat: (book) => Number(book?.page_count) === 20,
}), { virtual: true });

describe("public copy regressions", () => {
    test("landing hero uses local father-child storybook artwork and keeps the generated sample", () => {
        const Landing = require("./Landing").default;
        const markup = renderToStaticMarkup(<Landing />);

        expect(markup).toContain('src="/hero-illustration.svg"');
        expect(markup).toContain('alt="Illustrated father and child reading a storybook together"');
        expect(markup).toContain('data-testid="hero-sample"');
        expect(markup).not.toContain("images.unsplash.com/photo-1758687126981-417a59c589a9");
        expect(fs.existsSync(path.resolve(__dirname, "../../public/hero-illustration.svg"))).toBe(true);
        const container = document.createElement("div");
        container.innerHTML = markup;
        const artwork = container.querySelector('[data-testid="hero-artwork"]');
        const sample = artwork.querySelector('[data-testid="hero-sample"]');
        expect(artwork.classList.contains("isolate")).toBe(true);
        expect(artwork.classList.contains("sm:pb-64")).toBe(true);
        expect(sample.classList.contains("relative")).toBe(true);
        expect(sample.classList.contains("sm:absolute")).toBe(true);
        expect(sample.classList.contains("sm:right-0")).toBe(true);
        expect(sample.classList.contains("z-20")).toBe(true);
        expect(sample.className).not.toMatch(/-right-|-left-/);
    });

    test("viewer generation step uses neutral language", () => {
        const { GEN_STEPS } = require("./Viewer");
        expect(GEN_STEPS[0]).toBe("Creating your story…");
        expect(GEN_STEPS[0]).not.toContain("Praying");
    });

    describe("print-only purchase pages", () => {
        const book = { id: "book-1", title: "Our Story", recipient_name: "Grace", page_count: 20, pages: [], is_paid: false, status: "ready" };
        const api = require("@/lib/api").default;
        let container;
        let root;

        beforeEach(() => {
            global.IS_REACT_ACT_ENVIRONMENT = true;
            global.IntersectionObserver = class {
                observe() {}
                unobserve() {}
                disconnect() {}
            };
            container = document.createElement("div");
            document.body.appendChild(container);
            root = createRoot(container);
            api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
                ? { tiers: [{ id: "storybook", name: "Storybook", pages: 20, print_amount: 3599, price: 35.99, features: [] }], addons: [] }
                : path.startsWith("/payments/status/")
                    ? { payment_status: "paid" }
                    : path === "/orders" ? [] : book }));
        });
        afterEach(async () => {
            await act(async () => root.unmount());
            container.remove();
            api.get.mockReset();
        });

        test.each([
            ["Checkout", false, "Pay & Print"],
            ["Viewer", false, "Proceed to checkout"],
            ["Download", false, "Pay & Print"],
            ["PrintStorybook", false, "Pay & Print"],
            ["PaymentSuccess", false, "Review completed storybook"],
            ["Pricing", false, "Pay & Print"],
            ["Orders", false, "Pay & Print"],
            ["Viewer", true, "Approve & complete print order"],
            ["Checkout", true, "Review completed storybook"],
            ["Download", true, "View print order"],
            ["PrintStorybook", true, "Place prepaid print order"],
        ])("%s (paid: %s) displays print actions without digital sales copy", async (page, paid, action) => {
            api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
                ? { tiers: [{ id: "storybook", name: "Storybook", pages: 20, print_amount: 3599, price: 35.99, features: [] }], addons: [] }
                : path.startsWith("/payments/status/")
                    ? { payment_status: "paid" }
                    : path === "/orders" || path === "/print-orders" ? [] : { ...book, is_paid: paid } }));
            const Component = require(`./${page}`).default;
            await act(async () => root.render(<Component />));
            expect(container.textContent).toContain(action);
            expect(container.textContent).not.toMatch(/unlock|download|digital files|printable pdf/i);
            expect(container.querySelector('[download]')).toBeNull();
        });

        test.each(["Landing", "Pricing", "Viewer", "Checkout"])("%s shows configured $42 pricing without stale default copy", async (page) => {
            api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
                ? { tiers: [{ id: "storybook", print_amount: 4200 }] } : book }));
            const Component = require(`./${page}`).default;
            await act(async () => root.render(<Component />));
            expect(container.textContent).toContain("$42.00");
            expect(container.textContent).not.toContain("$35.99");
            expect(api.get).toHaveBeenCalledWith("/pricing");
        });

        test.each(["Landing", "Pricing", "Viewer", "Checkout"])("%s preserves the maximum legacy-compatible retail price", async (page) => {
            api.get.mockImplementation((path) => Promise.resolve({ data: path === "/pricing"
                ? { tiers: [{ id: "storybook", print_amount: 999999 }] } : book }));
            const Component = require(`./${page}`).default;
            await act(async () => root.render(<Component />));
            expect(container.textContent).toContain("$9999.99");
            expect(container.textContent).not.toContain("Pricing unavailable");
            if (page === "Checkout") expect(container.querySelector('[data-testid="pay-button"]').disabled).toBe(false);
        });

        test("landing retains its original payment copy at the default configured price", async () => {
            const Landing = require("./Landing").default;
            await act(async () => root.render(<Landing />));
            expect(container.textContent).toContain("Preview your complete 20-page storybook for free. Edit names and wishes on the covers. Pay $35.99 when ready to print.");
        });

        test.each(["Landing", "Pricing", "Viewer", "Checkout"])("%s does not advertise the default when pricing fails", async (page) => {
            api.get.mockImplementation((path) => path === "/pricing" ? Promise.reject(new Error("Unavailable")) : Promise.resolve({ data: book }));
            const Component = require(`./${page}`).default;
            await act(async () => root.render(<Component />));
            expect(container.textContent).not.toContain("$35.99");
            if (page === "Checkout") expect(container.querySelector('[data-testid="pay-button"]').disabled).toBe(true);
            if (page === "Viewer") expect(container.querySelector('[data-testid="viewer-pay-print"]').disabled).toBe(true);
        });

        test("checkout can retry failed pricing before paying", async () => {
            let failed = true;
            api.get.mockImplementation((path) => path !== "/pricing" ? Promise.resolve({ data: book })
                : failed ? Promise.reject(new Error("Unavailable")) : Promise.resolve({ data: { tiers: [{ id: "storybook", print_amount: 4200 }] } }));
            const Checkout = require("./Checkout").default;
            await act(async () => root.render(<Checkout />));
            expect(container.querySelector('[data-testid="pay-button"]').disabled).toBe(true);
            failed = false;
            const retry = [...container.querySelectorAll("button")].find((button) => button.textContent === "Retry");
            await act(async () => retry.click());
            expect(container.textContent).toContain("$42.00");
            expect(container.querySelector('[data-testid="pay-button"]').disabled).toBe(false);
        });
    });

    test("landing hero hides sign-in/create buttons and christian-marketing wording", () => {
        const Landing = require("./Landing").default;
        const markup = renderToStaticMarkup(<Landing />);

        expect(markup).not.toContain("data-testid=\"hero-start\"");
        expect(markup).not.toContain("data-testid=\"hero-signin\"");
        expect(markup.toLowerCase()).not.toContain("christian");
        expect(markup).toContain("Preview &amp; order");
        expect(markup).toContain("Preview your complete 20-page storybook for free. Edit names and wishes on the covers.");
        expect(markup).not.toContain("$35.99");
        expect(markup).not.toMatch(/unlock|download/i);
    });

    test("occasion cards show an image that matches each card title", () => {
        const Occasions = require("./Occasions").default;
        const markup = renderToStaticMarkup(<Occasions />);

        for (const occasion of mockOccasionDetails) {
            expect(markup).toContain(`src="${occasion.image}" alt="${occasion.title}"`);
        }
        expect(markup.toLowerCase()).not.toContain("christian");
    });

    test.each(["Pricing", "Landing"])("%s promises a complete free 20-page preview and explicit print approval", (page) => {
        const Component = require(`./${page}`).default;
        const markup = renderToStaticMarkup(<Component />);
        expect(markup).toContain("Preview your complete 20-page storybook");
        expect(markup).toContain("covers");
        expect(markup).toMatch(/approve.{0,50}before printing/i);
        expect(markup).not.toMatch(/one (?:illustrated )?sample|remaining illustrations|payment generates/i);
    });
});
