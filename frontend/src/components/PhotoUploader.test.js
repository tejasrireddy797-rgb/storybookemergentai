import { act, useState } from "react";
import { createRoot } from "react-dom/client";

jest.mock("@/lib/api", () => ({
    __esModule: true,
    API: "https://backend.example/api",
    default: { delete: jest.fn().mockResolvedValue({}), post: jest.fn() },
    formatApiErrorDetail: () => "Request failed",
}), { virtual: true });
jest.mock("../lib/api", () => require("@/lib/api"));
jest.mock("@/components/ui/label", () => ({ Label: (props) => <label {...props} /> }), { virtual: true });
jest.mock("@/components/ui/input", () => ({ Input: (props) => <input {...props} /> }), { virtual: true });

const PhotoUploader = require("./PhotoUploader").default;
const api = require("@/lib/api").default;

describe("uploaded photo image lifetime", () => {
    let root;
    let container;
    const originalFetch = global.fetch;
    function Uploader() {
        const [photos, setPhotos] = useState([{ id: "one", name: "One" }, { id: "two", name: "Two" }]);
        return <PhotoUploader photos={photos} onChange={setPhotos} consent={false} notes="" />;
    }
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        container = document.createElement("div");
        root = createRoot(container);
        localStorage.setItem("fs_token", "photo-owner");
        global.fetch = jest.fn().mockResolvedValue({ ok: true, blob: async () => new Blob(["photo"]) });
        URL.createObjectURL = jest.fn().mockReturnValueOnce("blob:one").mockReturnValueOnce("blob:two");
        URL.revokeObjectURL = jest.fn();
        api.delete.mockResolvedValue({});
    });
    afterEach(async () => {
        await act(async () => root.unmount());
        global.fetch = originalFetch;
        localStorage.clear();
    });

    test("removing a photo revokes its blob, keeps the other preview and revokes remaining blobs on unmount", async () => {
        await act(async () => root.render(<Uploader />));
        expect(fetch).toHaveBeenCalledWith("https://backend.example/api/photos/one", expect.objectContaining({
            headers: { Authorization: "Bearer " + "photo-owner" },
        }));
        await act(async () => container.querySelector('[data-testid="photo-remove-one"]').click());
        expect(api.delete).toHaveBeenCalledWith("/photos/one");
        expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:one");
        expect(container.querySelector('[data-testid="photo-thumb-one"]')).toBeNull();
        expect(container.querySelector('[data-testid="photo-thumb-two"] img').getAttribute("src")).toBe("blob:two");
        expect(fetch).toHaveBeenCalledTimes(2);
        await act(async () => root.render(null));
        expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:two");
    });

    test("removed photos cannot create orphan blobs from late responses", async () => {
        let finish;
        fetch.mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
        await act(async () => root.render(<PhotoUploader photos={[{ id: "one", name: "One" }]} onChange={() => {}} consent={false} notes="" />));
        await act(async () => root.render(<PhotoUploader photos={[]} onChange={() => {}} consent={false} notes="" />));
        await act(async () => finish({ ok: true, blob: async () => new Blob(["old photo"]) }));
        expect(URL.createObjectURL).not.toHaveBeenCalled();
        expect(container.querySelector("img")).toBeNull();
    });
});
