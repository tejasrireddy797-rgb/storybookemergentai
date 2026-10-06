import { act } from "react";
import { createRoot } from "react-dom/client";

jest.mock("react-router-dom", () => ({
    Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
    useNavigate: () => jest.fn(),
}), { virtual: true });
jest.mock("framer-motion", () => ({
    motion: { div: ({ initial, animate, transition, children, ...props }) => <div {...props}>{children}</div> },
}));
jest.mock("@/components/Navbar", () => () => <nav />, { virtual: true });
jest.mock("@/components/PageShell", () => ({ children }) => <main>{children}</main>, { virtual: true });
jest.mock("@/lib/options", () => ({ money: (amount) => String(amount) }), { virtual: true });
jest.mock("@/context/AuthContext", () => ({ useAuth: () => ({ user: { name: "Grace" } }) }), { virtual: true });
jest.mock("@/components/ui/button", () => ({ Button: (props) => <button {...props} /> }), { virtual: true });
jest.mock("@/components/ui/alert-dialog", () => ({
    AlertDialog: () => null,
    AlertDialogAction: () => null, AlertDialogCancel: () => null, AlertDialogContent: () => null,
    AlertDialogDescription: () => null, AlertDialogFooter: () => null,
    AlertDialogHeader: () => null, AlertDialogTitle: () => null,
}), { virtual: true });
jest.mock("@/lib/api", () => ({
    __esModule: true, default: { get: jest.fn(), delete: jest.fn() }, formatApiErrorDetail: () => "Request failed",
}), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("../components/StorybookImage", () => (props) => <img {...props} />);

const Dashboard = require("./Dashboard").default;
const Orders = require("./Orders").default;
const api = require("@/lib/api").default;

describe("dashboard bounded requests", () => {
    let root;
    let container;
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        jest.useFakeTimers();
        api.get.mockReset();
        container = document.createElement("div");
        root = createRoot(container);
    });
    afterEach(async () => {
        await act(async () => root.unmount());
        jest.useRealTimers();
    });
    const books = Array.from({ length: 50 }, (_, index) => ({ id: String(index), title: "Story", status: index ? "ready" : "generating", is_paid: false }));

    test.each(["queued", "generating"])("polls only displayed %s books without overlapping or reloading the list", async (status) => {
        let finish;
        api.get.mockImplementation((path) => {
            if (path === "/storybooks") return Promise.resolve({ data: books.map((book) => book.id === "0" ? { ...book, status } : book) });
            return new Promise((resolve) => { finish = resolve; });
        });
        await act(async () => root.render(<Dashboard />));
        await act(async () => jest.advanceTimersByTime(6000));
        expect(api.get).toHaveBeenLastCalledWith("/storybooks/0/status");
        await act(async () => jest.advanceTimersByTime(18000));
        expect(api.get).toHaveBeenCalledTimes(2);
        await act(async () => finish({ data: { status: "failed", error: "Failed" } }));
        await act(async () => jest.advanceTimersByTime(6000));
        expect(api.get).toHaveBeenCalledTimes(2);
        expect(container.querySelector('[data-testid="book-status-0"]').textContent).toBe("Failed");
    });

    test("load more preserves existing cards and exposes older books", async () => {
        api.get.mockResolvedValueOnce({ data: books }).mockResolvedValueOnce({ data: [{ id: "older", status: "ready", title: "Older book" }] });
        await act(async () => root.render(<Dashboard />));
        await act(async () => container.querySelector('[data-testid="dashboard-load-more"]').click());
        expect(api.get).toHaveBeenLastCalledWith("/storybooks", { params: { limit: 50, offset: 50 } });
        expect(container.querySelector('[data-testid="book-card-0"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="book-card-older"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="dashboard-load-more"]')).toBeNull();
    });

    test("orders load more keeps existing purchases and exposes older print links", async () => {
        const orders = Array.from({ length: 50 }, (_, index) => ({
            id: String(index), status: "paid", storybook_id: String(index), created_at: "2026-10-01",
        }));
        api.get.mockResolvedValueOnce({ data: orders }).mockResolvedValueOnce({
            data: [{ ...orders[0], id: "older", storybook_id: "older-book" }],
        });
        await act(async () => root.render(<Orders />));
        expect(api.get).toHaveBeenCalledWith("/orders", { params: { limit: 50, offset: 0 } });
        await act(async () => container.querySelector('[data-testid="orders-load-more"]').click());
        expect(api.get).toHaveBeenLastCalledWith("/orders", { params: { limit: 50, offset: 50 } });
        expect(container.querySelector('[data-testid="order-row-0"]')).not.toBeNull();
        expect(container.querySelector('[data-testid="order-row-older"] a').getAttribute("href")).toBe("/print/older-book");
        expect(container.querySelector('[data-testid="orders-load-more"]')).toBeNull();
    });
});
