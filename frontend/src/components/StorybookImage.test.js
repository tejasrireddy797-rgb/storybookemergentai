import { act } from "react";
import { createRoot } from "react-dom/client";
import StorybookImage, { resolveStorybookImage } from "./StorybookImage";

jest.mock("../lib/api", () => ({ API: "https://backend.example/api" }));

describe("private storybook images", () => {
    let root;
    let container;
    const originalFetch = global.fetch;
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        container = document.createElement("div");
        document.body.appendChild(container);
        root = createRoot(container);
        localStorage.setItem("fs_token", "owner-token");
        global.fetch = jest.fn().mockResolvedValue({ ok: true, blob: async () => new Blob(["image"]) });
        URL.createObjectURL = jest.fn().mockReturnValue("blob:loaded");
        URL.revokeObjectURL = jest.fn();
    });
    afterEach(async () => {
        await act(async () => root.unmount());
        container.remove();
        localStorage.clear();
        global.fetch = originalFetch;
    });
    const render = async (props) => act(async () => root.render(<StorybookImage alt="Story" {...props} />));

    test.each(["/api/storybooks/book/assets/cover", "/api/admin/flagged/book/thumbnail/1"])("resolves relative backend asset %s and fetches with bearer auth", async (src) => {
        await render({ src });
        expect(fetch).toHaveBeenCalledWith(`https://backend.example${src}`, expect.objectContaining({
            headers: { Authorization: "Bearer " + "owner-token" }, credentials: "omit", redirect: "error",
        }));
        expect(container.querySelector("img").getAttribute("src")).toBe("blob:loaded");
        await render({ src: "data:image/png;base64,legacy" });
        expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:loaded");
        expect(container.querySelector("img").getAttribute("src")).toBe("data:image/png;base64,legacy");
    });

    test("anonymous gifts send the scoped share token, never the owner's token", async () => {
        await render({ src: "/api/shared/gift-token/assets/1", shareToken: "gift-token" });
        expect(fetch).toHaveBeenCalledWith("https://backend.example/api/shared/gift-token/assets/1", expect.objectContaining({ headers: {} }));
        await act(async () => root.render(null));
        expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:loaded");
    });

    test("arbitrary external domains never receive credentials or share tokens", async () => {
        await render({ src: "https://other.example/api/image", shareToken: "gift-token" });
        expect(fetch).not.toHaveBeenCalled();
        expect(container.querySelector("img").getAttribute("src")).toBe("https://other.example/api/image");
        expect(resolveStorybookImage("https://backend.example.attacker.test/api/image").privateAsset).toBe(false);
        expect(resolveStorybookImage("javascript:alert(1)").url).toBe("");
    });

    test("failed assets do not fall back to private URLs", async () => {
        fetch.mockResolvedValue({ ok: false });
        await render({ src: "/api/storybooks/book/assets/cover" });
        expect(container.querySelector("img").hasAttribute("src")).toBe(false);
    });

    test("an obsolete response creates no blob after the source changes", async () => {
        let finish;
        fetch.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
        await render({ src: "/api/storybooks/book/assets/cover" });
        await render({ src: "data:image/png;base64,new" });
        await act(async () => finish({ ok: true, blob: async () => new Blob(["old"]) }));
        expect(URL.createObjectURL).not.toHaveBeenCalled();
        expect(container.querySelector("img").getAttribute("src")).toBe("data:image/png;base64,new");
    });
});
