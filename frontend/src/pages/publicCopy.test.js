import { readFileSync } from "fs";
import path from "path";

const read = (relativePath) => readFileSync(path.join(process.cwd(), "src", relativePath), "utf8");

describe("public copy regressions", () => {
    test("viewer generation step uses neutral language", () => {
        const viewer = read("pages/Viewer.js");
        expect(viewer).toContain("Creating your story…");
        expect(viewer).not.toContain("Praying over the details…");
    });

    test("landing hero hides sign-in/create buttons and christian-marketing wording", () => {
        const landing = read("pages/Landing.js");
        expect(landing).not.toContain("data-testid=\"hero-start\"");
        expect(landing).not.toContain("data-testid=\"hero-signin\"");
        expect(landing).not.toContain("Christian");
    });
});
