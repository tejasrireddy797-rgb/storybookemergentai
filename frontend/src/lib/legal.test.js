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

    test("refund copy distinguishes the limited free sample from paid full review and print approval", () => {
        const text = JSON.stringify(LEGAL_PAGES["refund-policy"]);
        expect(text).toContain("one illustrated sample page and your covers");
        expect(text).toContain("edit basic details before paying");
        expect(text).toContain("Review the completed 20-page storybook and approve it before printing");
        expect(text).not.toMatch(/full preview is free|read in full.{0,60}before you purchase|check every page before purchasing/i);
        expect(text).toContain("Your statutory rights are not affected");
    });

    test("AI imperfections advice distinguishes the free sample from completed paid review", () => {
        const imperfections = LEGAL_PAGES["ai-disclosure"].sections.find((section) => section.h === "Imperfections").p.join(" ");
        expect(imperfections).toContain("free sample and covers before purchasing");
        expect(imperfections).toContain("completed storybook after payment and before approving it for printing");
    });
});
