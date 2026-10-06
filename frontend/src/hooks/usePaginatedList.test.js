import { act } from "react";
import { createRoot } from "react-dom/client";
import usePaginatedList from "./usePaginatedList";
import api from "../lib/api";

jest.mock("../lib/api", () => ({
    __esModule: true, default: { get: jest.fn() }, formatApiErrorDetail: () => "Request failed",
}));

describe("bounded list pagination", () => {
    let root;
    let container;
    let list;
    function List() {
        list = usePaginatedList("/orders");
        return <button disabled={list.loading} onClick={list.loadMore}>{list.items?.map((item) => item.id).join(",")}</button>;
    }
    beforeEach(() => {
        global.IS_REACT_ACT_ENVIRONMENT = true;
        container = document.createElement("div");
        root = createRoot(container);
        api.get.mockReset();
    });
    afterEach(async () => { await act(async () => root.unmount()); });
    const firstPage = Array.from({ length: 50 }, (_, index) => ({ id: String(index) }));

    test("appends pages so every older order remains accessible", async () => {
        api.get.mockResolvedValueOnce({ data: firstPage }).mockResolvedValueOnce({ data: [{ id: "older" }] });
        await act(async () => root.render(<List />));
        expect(api.get).toHaveBeenCalledWith("/orders", { params: { limit: 50, offset: 0 } });
        expect(list.hasMore).toBe(true);
        await act(async () => container.querySelector("button").click());
        expect(api.get).toHaveBeenLastCalledWith("/orders", { params: { limit: 50, offset: 50 } });
        expect(list.items).toHaveLength(51);
        expect(container.textContent).toContain("older");
        expect(list.hasMore).toBe(false);
    });

    test("does not overlap loads and retries failed pages without losing prior items", async () => {
        api.get.mockResolvedValueOnce({ data: firstPage }).mockRejectedValueOnce(new Error("Unavailable")).mockResolvedValueOnce({ data: [] });
        await act(async () => root.render(<List />));
        await act(async () => { list.loadMore(); list.loadMore(); });
        expect(api.get).toHaveBeenCalledTimes(2);
        expect(list.items).toHaveLength(50);
        expect(list.error).toBe("Request failed");
        await act(async () => list.loadMore());
        expect(api.get).toHaveBeenLastCalledWith("/orders", { params: { limit: 50, offset: 50 } });
        expect(list.error).toBe("");
    });

    test("deleting a loaded book adjusts the offset so the next book is not skipped", async () => {
        api.get.mockResolvedValueOnce({ data: firstPage }).mockResolvedValueOnce({ data: [{ id: "older" }] });
        await act(async () => root.render(<List />));
        await act(async () => list.removeItem("0"));
        await act(async () => list.loadMore());
        expect(api.get).toHaveBeenLastCalledWith("/orders", { params: { limit: 50, offset: 49 } });
        expect(list.items).toHaveLength(50);
    });
});
