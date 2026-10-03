export const COMPANY = {
    brand: "Stories We Wrote",
    legalName: "Stories We Wrote",
    website: "https://storieswewrote.com",
    contact: "our Contact page",
    state: "Texas",
};

const C = COMPANY;
const UPDATED = "June 12, 2026";

export const LEGAL_PAGES = {
    privacy: {
        title: "Privacy Policy",
        eyebrow: "Legal",
        intro: `This Privacy Policy explains how ${C.legalName}, doing business as ${C.brand} ("Company," "we," "us," or "our") collects, uses, discloses, stores, and protects information when you visit or use ${C.website} (the "Website") and our personalized digital content services (the "Services"). By using the Website or Services, you acknowledge that you have read this Privacy Policy.`,
        sections: [
            { h: "1. Information We Collect", p: [
                "Information you provide directly: name; email address; billing information; account information; names, ages, relationships, and other information you provide for a personalized story; photos and images uploaded by you; text, messages, descriptions, preferences, and story instructions; customer service communications.",
                "We do not store your payment-card number on our servers. Payment is processed through a third-party payment processor (Stripe).",
                "Information collected automatically: IP address, browser type, device type, operating system, Website pages visited, approximate location derived from IP address, date and time of access, and cookies and similar technologies.",
            ] },
            { h: "2. How We Use Information", p: [
                "To create and personalize your requested story or animation; process orders and payments; deliver purchased Services; provide customer support; maintain customer accounts; improve the Website and Services; detect fraud, abuse, and security incidents; maintain and secure our systems; comply with legal obligations; communicate with you about your orders; and send marketing communications where permitted by law and subject to your choices.",
                "We will not use uploaded customer photos to create unrelated advertising or publicly display them without an appropriate legal basis or permission.",
            ] },
            { h: "3. Photos and Uploaded Content", p: [
                "When you upload photographs or other content, you represent that you own the content or have permission to use it; you have the necessary rights and permissions to provide the content to us; and your upload does not knowingly violate another person's rights.",
                "We use uploaded content to provide the Services you request. We may use service providers that process uploaded content on our behalf, including cloud-storage, artificial-intelligence, image-processing, payment, hosting, analytics, and customer-support providers.",
            ] },
            { h: "4. AI Processing", p: [
                "Our Services use artificial-intelligence technologies to generate or modify stories, illustrations, and other content. Information submitted by you may be processed by third-party AI or technology providers solely as necessary to provide the requested Service. We take reasonable steps to select service providers whose practices are appropriate for the Services we provide.",
            ] },
            { h: "5. Children's Information", p: [
                "Our Services may create stories featuring children or containing photographs of children. Our Services are intended to be purchased and controlled by adults. We do not knowingly require children to create accounts or directly provide personal information to purchase our Services. If you believe a child has provided personal information directly to us without appropriate parental involvement, please contact us through " + C.contact + ". We will review the request and take appropriate action as required by applicable law.",
            ] },
            { h: "6. Sharing Information", p: [
                "We may share information with service providers that help us operate our business, including payment processors, website hosting providers, cloud-storage providers, AI/image processing providers, email providers, customer support providers, security and fraud-prevention providers, and analytics providers.",
                "We may also disclose information when reasonably necessary to comply with law, legal process, governmental requests, protect our rights, prevent fraud, or protect the safety of users. We do not sell customer-uploaded photographs as a business practice.",
            ] },
            { h: "7. Data Retention", p: [
                "We retain information only for as long as reasonably necessary for the purposes described in this Privacy Policy, including providing the Services, maintaining business records, resolving disputes, preventing fraud, enforcing agreements, and complying with legal obligations.",
                "Your finished storybook (text and illustrations) remains available in your account. You may delete uploaded photographs and storybooks from your account at any time.",
                "Customers may contact us to request deletion, subject to applicable legal requirements and legitimate business needs.",
            ] },
            { h: "8. Security", p: ["We use reasonable administrative, technical, and organizational safeguards designed to protect personal information. However, no internet transmission or electronic storage system can be guaranteed to be completely secure."] },
            { h: "9. Cookies", p: ["We may use cookies and similar technologies for essential Website functionality, authentication, security, analytics, preferences, and marketing where permitted. You may be able to control cookies through your browser and, where applicable, our cookie-preference tools. See our Cookie Policy."] },
            { h: "10. Marketing Communications", p: ["Where permitted by law, we may send promotional communications. You may unsubscribe from marketing emails by using the unsubscribe mechanism included in the communication or by contacting us. Transactional and service-related communications may continue even if you opt out of marketing communications."] },
            { h: "11. Your Privacy Rights", p: [
                "Depending on where you live, you may have rights regarding your personal information, including rights to request access, correction, deletion, and information about how personal information is used; to opt out of certain forms of sale, sharing, or targeted advertising where applicable; and to appeal certain privacy decisions where required by law.",
                "To submit a privacy request, contact us through " + C.contact + ". We may need to verify your identity before completing certain requests.",
            ] },
            { h: "12. California Residents", p: ["If California privacy law applies to our business, California residents may have additional rights regarding their personal information. Additional disclosures and rights will be provided where required by applicable California law. California residents may contact us with the subject line: California Privacy Request."] },
            { h: "13. Do Not Sell or Share", p: ["We do not sell customer-uploaded photographs. If our practices change in a way that constitutes a sale or sharing of personal information under applicable law, we will provide legally required disclosures and opt-out mechanisms."] },
            { h: "14. Third-Party Services", p: ["Our Website may contain links to or integrations with third-party services. Those third parties have their own privacy policies and terms. We are not responsible for the privacy practices of third-party websites or services that we do not control."] },
            { h: "15. International Users", p: ["Our Services are operated from the United States and information may be processed in the United States or other locations where our service providers operate. If you use the Services from outside the United States, your information may be transferred to jurisdictions with different privacy laws."] },
            { h: "16. Changes to This Privacy Policy", p: ["We may update this Privacy Policy periodically. When we make material changes, we will update the effective date and provide additional notice when required by law."] },
            { h: "17. Contact Us", p: [`Company: ${C.legalName}. Reach us through ${C.contact}.`] },
        ],
    },
    terms: {
        title: "Terms of Service",
        eyebrow: "Legal",
        intro: `These Terms of Service ("Terms") govern your use of ${C.brand} and our personalized digital story services. By accessing or using our Services, you agree to these Terms.`,
        sections: [
            { h: "1. The Services", p: ["We provide personalized digital stories, books, illustrations, and related products based on information and content submitted by customers. The exact features and deliverables may vary depending on the product purchased."] },
            { h: "2. Eligibility", p: ["You must be legally capable of entering into a binding agreement to purchase our Services. If you are purchasing a Service involving a child, you represent that you are the child's parent, legal guardian, or otherwise have appropriate authorization to provide the information and photographs submitted."] },
            { h: "3. Customer Content", p: ["You retain ownership of photographs, text, and other materials you submit to us. You grant us a limited, non-exclusive license to use, reproduce, modify, process, transmit, and store that content only as reasonably necessary to provide, maintain, secure, and improve the Services, subject to our Privacy Policy."] },
            { h: "4. Customer Representations", p: ["You represent that you own or have permission to use submitted content; you have permission to provide photographs of other individuals where required; your content does not knowingly violate another person's copyright, trademark, privacy, publicity, or other rights; your content does not contain unlawful material; and you will not upload malicious code or attempt to interfere with the Website."] },
            { h: "5. Prohibited Content", p: ["You may not submit content that is unlawful, fraudulent, threatening, abusive, defamatory, sexually exploitative, or intended to facilitate illegal activity. We create only wholesome, faith-centered, family-friendly content and may refuse or remove content that violates these Terms, our content promise, or applicable law."] },
            { h: "6. AI-Generated Content", p: ["Our Services use artificial-intelligence systems. AI-generated content may occasionally contain errors, unexpected visual elements, inaccurate text, or other imperfections. We do not guarantee that every AI-generated element will be perfect. We will make commercially reasonable efforts to provide the purchased Service according to its description. See our AI Disclosure."] },
            { h: "7. Personalized Products", p: ["Because personalized products are created specifically for individual customers, cancellation and refund rights differ from ordinary merchandise. Our Refund Policy forms part of these Terms."] },
            { h: "8. Printed Storybook Delivery", p: ["After payment, provide an accurate delivery address and contact email to place your printed storybook order. You can track your order from your account."] },
            { h: "9. Intellectual Property", p: ["Our Website, software, templates, original artwork, branding, designs, text, and other Company-created materials are owned by or licensed to us and are protected by applicable intellectual-property laws. Except for the rights expressly granted in these Terms, no ownership rights are transferred to you."] },
            { h: "10. Customer License to Final Product", p: ["After payment, we grant you a personal, non-exclusive license to use the completed personalized product for personal, non-commercial purposes unless your purchase expressly includes commercial rights. You may not resell, redistribute, sublicense, or commercially exploit our underlying templates, software, characters, or production system."] },
            { h: "11. Copyright Complaints", p: ["If you believe content available through our Services infringes your copyright, contact us through " + C.contact + " with sufficient information for us to evaluate the claim. See our Copyright Policy."] },
            { h: "12. Third-Party Services", p: ["Our Services depend on third-party technology providers. We are not responsible for outages or failures caused solely by third-party services beyond our reasonable control."] },
            { h: "13. Payments", p: ["Prices are displayed before purchase. You authorize our payment processor to charge the selected payment method for the amount displayed at checkout. Applicable taxes may be added where required."] },
            { h: "14. Refunds", p: ["Refund eligibility is governed by our separate Refund Policy."] },
            { h: "15. Disclaimer", p: ["To the extent permitted by applicable law, the Services are provided on an \"as available\" basis. We do not guarantee uninterrupted or error-free operation of the Website. Nothing in these Terms excludes rights that cannot legally be excluded."] },
            { h: "16. Limitation of Liability", p: ["To the maximum extent permitted by applicable law, our liability arising from a particular purchase will not exceed the amount paid by the customer for that purchase, except where applicable law prohibits such limitation. Nothing in these Terms limits liability that cannot legally be limited."] },
            { h: "17. Indemnification", p: ["To the extent permitted by law, you agree to defend and hold harmless the Company from claims arising from your violation of these Terms or your submission of content that infringes another person's rights."] },
            { h: "18. Governing Law", p: [`These Terms are governed by the laws of the State of ${C.state}, without regard to conflict-of-law principles, except where applicable law requires otherwise.`] },
            { h: "19. Changes", p: ["We may update these Terms periodically. Updated Terms become effective when posted unless otherwise required by law."] },
            { h: "20. Contact", p: [`Company: ${C.legalName}. Reach us through ${C.contact}.`] },
        ],
    },
    "refund-policy": {
        title: "Refund and Cancellation Policy",
        eyebrow: "Legal",
        intro: "Because our products are personalized and generated specifically for each customer, the following policy applies.",
        sections: [
            { h: "Preview Before You Pay", p: ["The free preview includes one illustrated sample page and your covers, not the fully illustrated storybook. You can edit basic details before paying. Payment covers one printed copy, including standard shipping, and generates the remaining illustrations. Review the completed 20-page storybook and approve it before printing."] },
            { h: "Personalized Print Orders", p: ["Because each storybook is customized and created specifically for you, please make sure the names, details, and completed story are exactly as you want them before approving it for printing. Contact us if you need help with an order or refund. Your statutory rights are not affected."] },
            { h: "Quality Problems", p: ["If your final product contains a significant technical problem, missing content, a corrupted file, or a material failure to match the purchased product description, contact us within 14 days of purchase. We may, at our discretion and subject to applicable law, correct the product, regenerate the product, provide a replacement, or provide an appropriate refund."] },
            { h: "Customer Input Errors", p: ["We are not responsible for errors caused by incorrect information supplied by the customer, including misspelled names, incorrect dates, incorrect photographs, or incorrect instructions. Check your sample, covers, and basic details before paying, then check every page of the completed book after payment and before approving it for printing."] },
            { h: "Duplicate Purchases", p: ["If you accidentally purchase the same storybook more than once, contact us as soon as possible and we will refund the duplicate charge."] },
            { h: "No Waiver of Legal Rights", p: ["Nothing in this policy is intended to limit any refund, cancellation, chargeback, or consumer right that cannot legally be waived."] },
            { h: "Contact", p: ["Refund requests: reach us through " + C.contact + " and include your order number from My Orders."] },
        ],
    },
    copyright: {
        title: "Copyright Policy",
        eyebrow: "Legal",
        intro: `${C.brand} respects the intellectual-property rights of others.`,
        sections: [
            { h: "Reporting Infringement", p: ["If you believe material made available through our Services infringes your copyright, please send a written notice through " + C.contact + "."] },
            { h: "Your Notice Should Include", p: [
                "Identification of the copyrighted work;",
                "Identification of the material you believe is infringing;",
                "Information reasonably sufficient for us to locate the material;",
                "Your contact information;",
                "A statement that you have a good-faith belief that the disputed use is not authorized;",
                "A statement that the information in your notice is accurate; and",
                "An electronic or physical signature of the copyright owner or authorized representative.",
            ] },
            { h: "Our Response", p: ["We may remove or restrict access to material that is reasonably alleged to infringe copyright and may take other appropriate action. We may terminate accounts of repeat infringers where appropriate."] },
            { h: "Your Storybook", p: ["After payment you receive a personal, non-commercial license to your completed storybook. Bible translations may be protected by copyright; you are responsible for ensuring your use of any verse you provide complies with the translation publisher's terms."] },
        ],
    },
    "ai-disclosure": {
        title: "AI-Generated Content Disclosure",
        eyebrow: "Transparency",
        intro: `Products offered by ${C.brand} use artificial-intelligence technology to generate or transform stories, illustrations, and other creative elements.`,
        sections: [
            { h: "How AI Is Used", p: [
                "Story text is written by a large language model guided by a detailed Christian content policy and the details you provide.",
                "Illustrations are generated by an image model from scene descriptions that accompany each page.",
                "Front and back covers are composed from the photos you choose, the recipient's name, and the occasion message you write; the name and message are typeset exactly as entered, not generated by AI.",
            ] },
            { h: "Imperfections", p: ["AI technology can occasionally produce unexpected results, including inaccurate text, unusual visual details, or other imperfections. We review or provide reasonable quality-control processes for generated content as appropriate for the selected product. Please review your free sample and covers before purchasing, then review the completed storybook after payment and before approving it for printing."] },
            { h: "Scripture", p: ["Our AI is instructed never to invent or misrepresent Scripture. When a Bible verse is included, we use verified Scripture text or the exact text you provide."] },
            { h: "Acknowledgement", p: ["By purchasing an AI-assisted product, you acknowledge that portions of the final product may have been generated or modified using AI technology."] },
        ],
    },
    "photo-policy": {
        title: "Customer Content and Photo Upload Policy",
        eyebrow: "Legal",
        intro: `When you upload photographs, text, names, or other content to ${C.brand}, you remain responsible for having the necessary rights and permissions to provide that content to us.`,
        sections: [
            { h: "By Uploading Content, You Confirm That", p: [
                "You own the content or have permission to use it;",
                "You have appropriate permission to upload photographs of other individuals where required;",
                "You have appropriate authority to provide photographs or information relating to children;",
                "The content does not knowingly violate another person's intellectual-property, privacy, publicity, or other rights.",
            ] },
            { h: "How We Use Uploads", p: ["We use uploaded content to provide the personalized Services you request. We do not claim ownership of your personal photographs merely because you upload them. We may temporarily process and store uploaded content through third-party technology providers necessary to provide the Service. You can delete uploaded photographs from your account."] },
            { h: "You Should Not Upload", p: [
                "Government identification documents;",
                "Credit-card information;",
                "Passwords;",
                "Social Security numbers;",
                "Medical records unless specifically required for a lawful and appropriate service;",
                "Other sensitive information that is unnecessary for creating the requested product.",
            ] },
            { h: "Removal", p: ["We may refuse or remove content that violates our Terms of Service or applicable law. If you believe your content has been used improperly, contact us through " + C.contact + "."] },
        ],
    },
    "cookie-policy": {
        title: "Cookie Policy",
        eyebrow: "Legal",
        intro: "The small files we use to keep Stories We Wrote working for you.",
        sections: [
            { h: "Essential Cookies & Storage", p: ["A secure sign-in token so you stay logged in.", "A local preference that remembers you have seen our cookie notice."] },
            { h: "Payments", p: ["When you check out, Stripe sets its own cookies to process payment securely and prevent fraud. See Stripe's privacy policy for details."] },
            { h: "Analytics & Advertising", p: ["We do not currently use advertising cookies or third-party tracking pixels. If this changes, we will update this policy and provide any required consent tools."] },
            { h: "Managing Cookies", p: ["You can clear or block cookies in your browser settings. Blocking essential cookies will sign you out and may prevent purchases."] },
        ],
    },
};

export const LEGAL_UPDATED = UPDATED;
