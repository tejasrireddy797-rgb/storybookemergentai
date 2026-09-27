import { renderToStaticMarkup } from "react-dom/server";

jest.mock("react-router-dom", () => ({
    Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    NavLink: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    useNavigate: () => () => {},
    useParams: () => ({ id: "book-1" }),
}), { virtual: true });

jest.mock("@/components/Navbar", () => () => <nav>Navbar</nav>, { virtual: true });
jest.mock("@/components/Footer", () => () => <footer>Footer</footer>, { virtual: true });
jest.mock("@/components/CookieBanner", () => () => <div>CookieBanner</div>, { virtual: true });
jest.mock("@/components/ui/button", () => ({ Button: ({ children, ...props }) => <button {...props}>{children}</button> }), { virtual: true });
jest.mock("@/components/BookReader", () => () => <div>BookReader</div>, { virtual: true });
jest.mock("@/lib/api", () => ({ __esModule: true, default: { get: jest.fn() } }), { virtual: true });
jest.mock("@/lib/options", () => ({
    HERO_OCCASIONS: [
        { title: "Birthdays", desc: "Celebrate another year with a joyful, personalized keepsake.", url: "https://example.com/1.jpg" },
        { title: "Weddings & Anniversaries", desc: "Honor love and commitment with a custom storybook.", url: "https://example.com/2.jpg" },
        { title: "Graduations", desc: "Capture pride and encouragement for the next chapter.", url: "https://example.com/3.jpg" },
    ],
    PAGE_TIERS: [
        { pages: 5, name: "Little Blessing", printPrice: 26.99, popular: false },
        { pages: 10, name: "Heartfelt Story", printPrice: 26.99, popular: true },
    ],
    money: (n) => `$${Number(n).toFixed(2)}`,
    bookPrice: () => 14.99,
}), { virtual: true });

describe("public copy regressions", () => {
    test("viewer generation step uses neutral language", () => {
        const { GEN_STEPS } = require("./Viewer");
        expect(GEN_STEPS[0]).toBe("Creating your story…");
        expect(GEN_STEPS[0]).not.toContain("Praying");
    });

    test("landing hero hides sign-in/create buttons and christian-marketing wording", () => {
        const Landing = require("./Landing").default;
        const markup = renderToStaticMarkup(<Landing />);

        expect(markup).not.toContain("data-testid=\"hero-start\"");
        expect(markup).not.toContain("data-testid=\"hero-signin\"");
        expect(markup.toLowerCase()).not.toContain("christian");
    });
});
