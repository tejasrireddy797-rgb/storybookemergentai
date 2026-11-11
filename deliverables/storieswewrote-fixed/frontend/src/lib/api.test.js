describe("api configuration", () => {
    const originalEnv = process.env;
    const originalLocation = window.location;

    const loadApiModule = async () => {
        jest.resetModules();
        return import("./api");
    };

    beforeEach(() => {
        process.env = { ...originalEnv };
        delete process.env.REACT_APP_BACKEND_URL;
        delete process.env.REACT_APP_API_URL;
        Object.defineProperty(window, "location", {
            value: { ...originalLocation, hostname: "www.storieswewrote.com" },
            configurable: true,
        });
    });

    afterAll(() => {
        process.env = originalEnv;
        Object.defineProperty(window, "location", { value: originalLocation, configurable: true });
    });

    test("uses REACT_APP_BACKEND_URL when set", async () => {
        process.env.REACT_APP_BACKEND_URL = "https://storieswewrote-backend.onrender.com/";
        const mod = await loadApiModule();
        expect(mod.resolveBackendUrl()).toBe("https://storieswewrote-backend.onrender.com");
        expect(mod.API).toBe("https://storieswewrote-backend.onrender.com/api");
    });

    test("falls back to REACT_APP_API_URL", async () => {
        process.env.REACT_APP_API_URL = "https://api.example.com";
        const mod = await loadApiModule();
        expect(mod.resolveBackendUrl()).toBe("https://api.example.com");
        expect(mod.API).toBe("https://api.example.com/api");
    });

    test("ignores undefined env values and uses local dev fallback on localhost", async () => {
        process.env.REACT_APP_BACKEND_URL = "undefined";
        Object.defineProperty(window, "location", {
            value: { ...originalLocation, hostname: "localhost" },
            configurable: true,
        });
        const mod = await loadApiModule();
        expect(mod.resolveBackendUrl()).toBe("http://localhost:8000");
        expect(mod.API).toBe("http://localhost:8000/api");
    });

    test("uses deployed backend fallback on the production site hostname", async () => {
        Object.defineProperty(window, "location", {
            value: { ...originalLocation, hostname: "storieswewrote.com", origin: "https://storieswewrote.com" },
            configurable: true,
        });
        const mod = await loadApiModule();
        expect(mod.resolveBackendUrl()).toBe("https://storieswewrote-backend.onrender.com");
        expect(mod.API).toBe("https://storieswewrote-backend.onrender.com/api");
    });

    test("adds bearer token auth header when present", async () => {
        const mod = await loadApiModule();
        const cfg = { headers: {} };
        window.localStorage.setItem("fs_token", "abc123");
        const fulfilled = mod.default.interceptors.request.handlers[0].fulfilled;
        const nextCfg = fulfilled(cfg);
        expect(nextCfg.headers.Authorization).toBe("Bearer " + "abc123");
    });

    test("formats network failures with backend guidance", async () => {
        const mod = await loadApiModule();
        const message = mod.formatApiErrorDetail({ code: "ERR_NETWORK", message: "Network Error" });
        expect(message).toContain("Cannot reach the backend");
    });

    test("formats unexpected HTML backend errors", async () => {
        const mod = await loadApiModule();
        const message = mod.formatApiErrorDetail({
            response: { status: 404, data: "<!doctype html><html><body>Not found</body></html>" },
        });
        expect(message).toContain("unexpected HTML response");
    });

    test("formats backend detail from response object", async () => {
        const mod = await loadApiModule();
        const message = mod.formatApiErrorDetail({
            response: { status: 503, data: { detail: "Authentication is not configured. Set JWT_SECRET." } },
        });
        expect(message).toBe("Authentication is not configured. Set JWT_SECRET.");
    });

    test("formats FastAPI 422 validation arrays as readable edit errors", async () => {
        const mod = await loadApiModule();
        const message = mod.formatApiErrorDetail({
            response: { status: 422, data: { detail: [
                { loc: ["body", "recipient_name"], msg: "Recipient name cannot be blank", type: "value_error" },
                { loc: ["body", "dedication"], msg: "String should have at most 300 characters", type: "string_too_long" },
            ] } },
        });
        expect(message).toBe("Recipient name cannot be blank String should have at most 300 characters");
    });

    test("uses a generic fallback when a 422 response has no validation detail", async () => {
        const mod = await loadApiModule();
        expect(mod.formatApiErrorDetail({ response: { status: 422, data: {} } })).toBe("Something went wrong. Please try again.");
    });

    test("formats 404 backend route errors with deployment guidance", async () => {
        const mod = await loadApiModule();
        const message = mod.formatApiErrorDetail({
            response: { status: 404, data: {} },
        });
        expect(message).toContain("backend route was not found");
    });
});
