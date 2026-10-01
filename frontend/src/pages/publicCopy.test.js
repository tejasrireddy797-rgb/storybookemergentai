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
jest.mock("@/components/PageShell", () => ({ children, testId }) => <div data-testid={testId}>{children}</div>, { virtual: true });
jest.mock("@/components/BookReader", () => () => <div>BookReader</div>, { virtual: true });
jest.mock("@/lib/api", () => ({ __esModule: true, default: { get: jest.fn() } }), { virtual: true });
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

    test("occasion cards show an image that matches each card title", () => {
        const Occasions = require("./Occasions").default;
        const markup = renderToStaticMarkup(<Occasions />);

        for (const occasion of mockOccasionDetails) {
            expect(markup).toContain(`src="${occasion.image}" alt="${occasion.title}"`);
        }
        expect(markup.toLowerCase()).not.toContain("christian");
    });
});
