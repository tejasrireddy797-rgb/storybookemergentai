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
    default: { get: jest.fn(), post: jest.fn() }, formatApiErrorDetail: () => "Request failed",
}), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("sonner", () => ({ toast: { success: jest.fn(), warning: jest.fn(), error: jest.fn() } }));

const Admin = require("./Admin").default;
const api = require("@/lib/api").default;

test("regenerating a flagged page refreshes its stable private thumbnail URL and revokes the old blob", async () => {
    global.IS_REACT_ACT_ENVIRONMENT = true;
    const container = document.createElement("div");
    const root = createRoot(container);
    const originalFetch = global.fetch;
    localStorage.setItem("fs_token", "admin-token");
    global.fetch = jest.fn().mockResolvedValue({ ok: true, blob: async () => new Blob(["thumbnail"]) });
    URL.createObjectURL = jest.fn().mockReturnValueOnce("blob:original").mockReturnValueOnce("blob:regenerated");
    URL.revokeObjectURL = jest.fn();
    const thumbnail = "/api/admin/flagged/book/thumbnail/1";
    api.get.mockImplementation((path) => Promise.resolve({
        data: path === "/admin/stats" ? {} : path === "/admin/flagged" ? [{
            id: "book", status: "ready", review_flags: [{ page: 1, issues: ["Needs review"] }],
            flagged_images: { "1": thumbnail },
        }] : [],
    }));
    api.post.mockResolvedValue({ data: { image: thumbnail, review: { ok: false, issues: ["Needs review"] } } });
    try {
        await act(async () => root.render(<Admin />));
        await act(async () => container.querySelector('[data-testid="admin-tab-flagged"]').click());
        expect(container.querySelector("img").getAttribute("src")).toBe("blob:original");
        await act(async () => container.querySelector('[data-testid="admin-flagged-regen-book-1"]').click());
        expect(fetch).toHaveBeenCalledTimes(2);
        expect(fetch).toHaveBeenLastCalledWith(`https://backend.example${thumbnail}`, expect.objectContaining({
            headers: { Authorization: "Bearer " + "admin-token" },
        }));
        expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:original");
        expect(container.querySelector("img").getAttribute("src")).toBe("blob:regenerated");
    } finally {
        await act(async () => root.unmount());
        global.fetch = originalFetch;
        localStorage.clear();
    }
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:regenerated");
});
