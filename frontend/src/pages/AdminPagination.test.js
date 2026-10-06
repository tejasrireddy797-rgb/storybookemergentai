import { act } from "react";
import { createRoot } from "react-dom/client";

jest.mock("react-router-dom", () => ({
    Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>,
}), { virtual: true });
jest.mock("@/components/PageShell", () => ({ children }) => <main>{children}</main>, { virtual: true });
jest.mock("@/lib/options", () => ({ money: (amount) => String(amount) }), { virtual: true });
jest.mock("@/components/ui/button", () => ({
    Button: ({ variant, size, ...props }) => <button {...props} />,
}), { virtual: true });
jest.mock("@/lib/api", () => ({
    __esModule: true, API: "https://backend.example/api",
    default: { get: jest.fn(), patch: jest.fn() }, formatApiErrorDetail: () => "Request failed",
}), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("sonner", () => ({ toast: { error: jest.fn() } }));

const Admin = require("./Admin").default;
const api = require("@/lib/api").default;
const rowPrefixes = { messages: "admin-message", orders: "admin-order", "print-orders": "admin-print-order", flagged: "admin-flagged" };

describe("admin list pagination", () => {
    let container;
    let root;
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        container = document.createElement("div");
        root = createRoot(container);
        api.get.mockReset();
        api.patch.mockResolvedValue({});
    });
    afterEach(async () => { await act(async () => root.unmount()); });
    const configure = (tab) => {
        const rows = Array.from({ length: 100 }, (_, index) => ({
            id: `${tab}-${index}`, status: "ready", resolved: true, title: "Story",
        }));
        const older = { ...rows[0], id: `${tab}-older` };
        api.get.mockImplementation((path, config) => Promise.resolve({
            data: path === "/admin/stats" ? {} : path === `/admin/${tab}`
                ? config.params.offset === 0 ? rows : [older]
                : [],
        }));
        return { rows, older };
    };
    const open = async (tab) => {
        await act(async () => root.render(<Admin />));
        if (tab !== "messages") await act(async () => container.querySelector(`[data-testid="admin-tab-${tab}"]`).click());
    };
    const more = async (tab) => act(async () => container.querySelector(`[data-testid="admin-load-more-${tab}"]`).click());

    test.each(Object.keys(rowPrefixes))("%s retains its first page and exposes older entries", async (tab) => {
        configure(tab);
        await open(tab);
        expect(api.get).toHaveBeenCalledWith(`/admin/${tab}`, { params: { limit: 100, offset: 0 } });
        await more(tab);
        expect(api.get).toHaveBeenLastCalledWith(`/admin/${tab}`, { params: { limit: 100, offset: 100 } });
        expect(container.querySelector(`[data-testid="${rowPrefixes[tab]}-${tab}-0"]`)).not.toBeNull();
        expect(container.querySelector(`[data-testid="${rowPrefixes[tab]}-${tab}-older"]`)).not.toBeNull();
        expect(container.querySelector(`[data-testid="admin-load-more-${tab}"]`)).toBeNull();
    });

    test("refresh after an admin action reloads all previously loaded pages rather than hiding older messages", async () => {
        configure("messages");
        await open("messages");
        await more("messages");
        await act(async () => container.querySelector('[data-testid="admin-message-toggle-messages-older"]').click());
        const listCalls = api.get.mock.calls.filter(([path]) => path === "/admin/messages");
        expect(listCalls.slice(-2)).toEqual([
            ["/admin/messages", { params: { limit: 100, offset: 0 } }],
            ["/admin/messages", { params: { limit: 100, offset: 100 } }],
        ]);
        expect(container.querySelector('[data-testid="admin-message-messages-older"]')).not.toBeNull();
    });

    test("a failed next page preserves entries and retries at the same offset", async () => {
        configure("orders");
        const normalGet = api.get.getMockImplementation();
        let failed = false;
        api.get.mockImplementation((path, config) => {
            if (path === "/admin/orders" && config.params.offset === 100 && !failed) {
                failed = true;
                return Promise.reject(new Error("Unavailable"));
            }
            return normalGet(path, config);
        });
        await open("orders");
        await more("orders");
        expect(container.querySelector('[role="alert"]').textContent).toBe("Request failed");
        expect(container.querySelector('[data-testid="admin-order-orders-0"]')).not.toBeNull();
        await more("orders");
        expect(api.get).toHaveBeenLastCalledWith("/admin/orders", { params: { limit: 100, offset: 100 } });
        expect(container.querySelector('[data-testid="admin-order-orders-older"]')).not.toBeNull();
    });

    test("duplicate load-more clicks do not overlap requests", async () => {
        configure("flagged");
        await open("flagged");
        const initialCalls = api.get.mock.calls.length;
        let finish;
        api.get.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
        await act(async () => {
            const button = container.querySelector('[data-testid="admin-load-more-flagged"]');
            button.click();
            button.click();
        });
        expect(api.get).toHaveBeenCalledTimes(initialCalls + 1);
        await act(async () => finish({ data: [] }));
    });
});
