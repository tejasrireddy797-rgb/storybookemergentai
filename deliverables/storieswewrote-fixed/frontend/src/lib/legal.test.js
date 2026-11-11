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

    test("refund copy promises a complete free preview and explicit print approval", () => {
        const text = JSON.stringify(LEGAL_PAGES["refund-policy"]);
        expect(text).toContain("complete 20-page storybook preview");
        expect(text).toContain("edit basic details before paying");
        expect(text).toContain("Review the completed 20-page storybook and approve it before printing");
        expect(text).not.toMatch(/sample|remaining illustrations|not the fully illustrated storybook/i);
        expect(text).toContain("Your statutory rights are not affected");
    });

    test("AI imperfections advice asks for complete free preview and final print review", () => {
        const imperfections = LEGAL_PAGES["ai-disclosure"].sections.find((section) => section.h === "Imperfections").p.join(" ");
        expect(imperfections).toContain("complete 20-page storybook preview and covers before purchasing");
        expect(imperfections).toContain("completed storybook after payment and before approving it for printing");
    });
});
