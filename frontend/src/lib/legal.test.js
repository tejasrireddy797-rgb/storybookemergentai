import { COMPANY, LEGAL_PAGES } from "./legal";

describe("legal branding", () => {
    test("uses Stories We Wrote as the public brand", () => {
        expect(COMPANY.brand).toBe("Stories We Wrote");
        expect(COMPANY.legalName).toBe("Stories We Wrote");
        expect(COMPANY.website).toBe("https://storieswewrote.com");
    });

    test("threads the updated brand through public legal copy", () => {
        expect(LEGAL_PAGES.privacy.intro).toContain("Stories We Wrote");
        expect(LEGAL_PAGES["cookie-policy"].intro).toContain("Stories We Wrote");
    });
});
