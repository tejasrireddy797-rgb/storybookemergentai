const UPDATED = "June 12, 2026";

export const LEGAL_PAGES = {
    privacy: {
        title: "Privacy Policy",
        eyebrow: "Legal",
        intro: "How Living Pages collects, uses, and protects the information you share with us.",
        sections: [
            { h: "Information we collect", p: ["Account details you provide (name, email, password — stored hashed).", "Storybook inputs you enter: recipient names, occasions, personal details, Bible verses you paste, and prayer requests.", "Order and payment records (handled by our payment processor, Stripe — we never see your full card number).", "Basic technical data such as browser type and approximate region, used to keep the service secure."] },
            { h: "How we use it", p: ["To write and illustrate your personalized storybook and deliver your downloads.", "To keep you signed in, show your library and orders, and respond to support requests.", "To protect the service from misuse and to meet legal obligations."] },
            { h: "AI processing", p: ["Story text and illustration prompts are processed by third-party AI providers solely to generate your storybook. We do not use your personal details to train AI models."] },
            { h: "Sharing", p: ["We share data only with service providers needed to run Living Pages (hosting, database, AI generation, payments). We never sell personal information."] },
            { h: "Children", p: ["Living Pages is intended for adults (18+) who create gifts for others. We do not knowingly collect data directly from children under 13. If you believe a child has provided information, contact us and we will remove it."] },
            { h: "Your choices", p: ["You may delete any storybook from your library at any time, and you may request deletion of your account and data by contacting us."] },
            { h: "Contact", p: ["Questions about privacy? Use our Contact page and we will respond promptly."] },
        ],
    },
    terms: {
        title: "Terms of Service",
        eyebrow: "Legal",
        intro: "The agreement between you and Living Pages when you use our storybook service.",
        sections: [
            { h: "The service", p: ["Living Pages generates personalized, faith-based storybooks using AI, based on the details you provide. You may preview any storybook on screen for free; downloads (PDF and image files) are unlocked after purchase."] },
            { h: "Your account", p: ["You must be at least 18 years old to create an account. Keep your credentials secure — you are responsible for activity under your account."] },
            { h: "Acceptable use", p: ["You agree to request only wholesome, family-friendly content consistent with our Christian content promise. We may refuse or remove requests that are vulgar, hateful, violent, sexual, or otherwise inappropriate, and may suspend accounts that repeatedly attempt such requests.", "You must have permission to use the names and personal details of any person you include in a storybook."] },
            { h: "Scripture", p: ["We never invent Bible quotations. Any verse in your storybook is text you supplied. You are responsible for the accuracy of verses you paste and for respecting the copyright of the Bible translation you use."] },
            { h: "Purchases", p: ["Prices are shown in USD before checkout. Payment is processed by Stripe. Because storybooks are personalized digital products, refunds are governed by our Refund Policy."] },
            { h: "Availability & changes", p: ["We work hard to keep Living Pages available but cannot guarantee uninterrupted service. We may update features, pricing, or these terms; continued use after changes means you accept them."] },
            { h: "Limitation of liability", p: ["Living Pages is provided 'as is'. To the fullest extent permitted by law, our liability is limited to the amount you paid for the affected storybook."] },
        ],
    },
    "refund-policy": {
        title: "Refund Policy",
        eyebrow: "Legal",
        intro: "Fair, simple terms for personalized digital storybooks.",
        sections: [
            { h: "Preview before you pay", p: ["Every storybook can be read in full on screen — text and illustrations — before you purchase. Please review it carefully; payment unlocks the download of the exact storybook you previewed."] },
            { h: "When we refund", p: ["A download that is corrupt or missing pages and cannot be fixed by our team.", "Duplicate charges for the same storybook.", "A technical failure that prevented you from ever accessing your download."] },
            { h: "When we can't refund", p: ["Change of mind after downloading a storybook you previewed.", "Dissatisfaction with creative choices (story direction, illustration style) that were visible in the preview."] },
            { h: "How to request", p: ["Contact us within 14 days of purchase with your order number. Approved refunds are returned to your original payment method within 5–10 business days."] },
        ],
    },
    copyright: {
        title: "Copyright Policy",
        eyebrow: "Legal",
        intro: "Who owns what, and how we handle copyright concerns.",
        sections: [
            { h: "Your storybook", p: ["Once purchased, you receive a personal, non-commercial license to print, share, and enjoy your storybook with family and friends. You may not resell storybooks or use them commercially without written permission."] },
            { h: "Your inputs", p: ["You keep ownership of the personal details and text you provide. You grant us a limited license to process them only to create your storybook."] },
            { h: "Scripture translations", p: ["Bible translations may be protected by copyright. You are responsible for ensuring your use of any pasted verse complies with the translation publisher's terms."] },
            { h: "Our platform", p: ["The Living Pages name, design, prompts, and software are our property and may not be copied or reverse-engineered."] },
            { h: "Reporting infringement", p: ["If you believe content on Living Pages infringes your copyright, contact us with a description of the work, the location of the material, and your contact details. We respond to good-faith notices promptly."] },
        ],
    },
    "ai-disclosure": {
        title: "AI Disclosure",
        eyebrow: "Transparency",
        intro: "An honest explanation of how artificial intelligence is used to create your storybook.",
        sections: [
            { h: "What AI does", p: ["Story text is written by a large language model guided by a detailed Christian content policy and the details you provide.", "Illustrations are generated by an image model from scene descriptions that accompany each page.", "A custom prayer or message page, when purchased, is composed by AI from the words you share."] },
            { h: "Our guardrails", p: ["Three layers of protection: your request is screened, generation follows strict wholesome-content rules, and the finished story is reviewed against our content promise. Requests that violate our policy are declined with a wholesome alternative.", "The AI is instructed never to invent Bible verses or chapter-and-verse references. Any Scripture in your book is text you supplied."] },
            { h: "Limitations", p: ["AI can make mistakes. Please read your preview carefully before purchasing. Illustrations are artistic interpretations and will not depict real people photographically."] },
            { h: "Your data", p: ["Your inputs are sent to AI providers only to generate your storybook and are not used by us to train models."] },
        ],
    },
    "cookie-policy": {
        title: "Cookie Policy",
        eyebrow: "Legal",
        intro: "The small files we use to keep Living Pages working for you.",
        sections: [
            { h: "Essential cookies & storage", p: ["A secure sign-in token so you stay logged in.", "A local preference that remembers you have seen our cookie notice."] },
            { h: "Payments", p: ["When you check out, Stripe sets its own cookies to process payment securely and prevent fraud. See Stripe's privacy policy for details."] },
            { h: "Analytics & advertising", p: ["We do not currently use advertising cookies or third-party tracking pixels."] },
            { h: "Managing cookies", p: ["You can clear or block cookies in your browser settings. Blocking essential cookies will sign you out and may prevent purchases."] },
        ],
    },
};

export const LEGAL_UPDATED = UPDATED;
