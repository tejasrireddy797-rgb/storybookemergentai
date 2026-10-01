export const OCCASION_DETAILS = [
    { title: "Birthday", group: "Celebrations", desc: "Celebrate another year with a joyful, personalized keepsake." },
    { title: "Wedding / Anniversary", group: "Celebrations", desc: "Honor love, commitment, and shared memories." },
    { title: "Family Milestone", group: "Celebrations", desc: "Mark meaningful family moments with a custom story." },
    { title: "Celebration", group: "Celebrations", desc: "Create a one-of-a-kind story for any special event." },
    { title: "Thank You", group: "Appreciation", desc: "Share heartfelt gratitude in a lasting storybook gift." },
    { title: "New Baby", group: "Family", desc: "Welcome a new little one with a keepsake story." },
    { title: "Graduation", group: "Milestones", desc: "Capture pride and encouragement for a new chapter ahead." },
    { title: "Other", group: "Milestones", desc: "Choose this when your occasion doesn’t fit another category." },
];

export const OCCASIONS = OCCASION_DETAILS.map((o) => o.title);

export const OCCASION_GROUPS = [...new Set(OCCASION_DETAILS.map((o) => o.group))];

export const TRADITIONS = [
    "Non-denominational / Broadly Christian",
    "Catholic",
    "Protestant / Evangelical",
    "Baptist",
    "Methodist",
    "Lutheran",
    "Presbyterian",
    "Pentecostal",
    "Orthodox",
    "Anglican / Episcopal",
];

export const VALUES = [
    "Love",
    "Kindness",
    "Forgiveness",
    "Hope",
    "Gratitude",
    "Prayer",
    "Family",
    "Faith in God",
    "Joy",
    "Compassion",
    "Courage",
    "Generosity",
];

export const TONES = ["Warm & Heartfelt", "Playful & Joyful", "Reverent & Gentle", "Celebratory"];

export const ART_STYLES = [
    "Soft Watercolor",
    "Classic Storybook Illustration",
    "Gentle Cartoon",
    "Bible-Inspired Fresco",
    "Elegant Family Portrait",
];

export const HERO_OCCASIONS = [
    {
        title: "Birthdays",
        desc: "Celebrate another year with a joyful, personalized keepsake.",
        url: "https://images.unsplash.com/photo-1607882602950-622c80fff04d?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1NzZ8MHwxfHNlYXJjaHwxfHxjaHJpc3RtYXMlMjB0cmVlJTIwY296eXxlbnwwfHx8fDE3ODkxNzcxODh8MA&ixlib=rb-4.1.0&q=85",
    },
    {
        title: "Weddings & Anniversaries",
        desc: "Honor love and commitment with a custom storybook.",
        url: "https://images.unsplash.com/photo-1566516171511-1c411a59c8ba?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2OTF8MHwxfHNlYXJjaHwxfHxiYWJ5JTIwYmFwdGlzbSUyMGNlcmVtb255fGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85",
    },
    {
        title: "Graduations",
        desc: "Capture pride and encouragement for the next chapter.",
        url: "https://images.unsplash.com/photo-1679594272406-d0dea7db3a17?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2Njl8MHwxfHNlYXJjaHwxfHxlYXN0ZXIlMjBjcm9zcyUyMHNwcmluZ3xlbnwwfHx8fDE3ODkxNzcxODh8MA&ixlib=rb-4.1.0&q=85",
    },
];

export const PRINT_PROVIDER_BASE_PRICE = 13.00;
export const PRINT_SHIPPING_PRICE = 7.60;

export const PRINT_RETAIL_PRICE_BY_PAGE_COUNT = {
    5: 26.99,
    10: 26.99,
    15: 26.99,
    20: 26.99,
};

export const PAGE_TIERS = [
    { pages: 5, name: "Little Blessing", price: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[5], printPrice: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[5] },
    { pages: 10, name: "Heartfelt Story", price: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[10], printPrice: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[10], popular: true },
    { pages: 15, name: "Beautiful Keepsake", price: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[15], printPrice: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[15] },
    { pages: 20, name: "Treasured Story", price: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[20], printPrice: PRINT_RETAIL_PRICE_BY_PAGE_COUNT[20] },
];

export const CUSTOM_PRAYER_PRICE = 2.99;

export const tierForPages = (n) => PAGE_TIERS.find((t) => t.pages === n) || PAGE_TIERS[0];
export const printPriceForPages = (n) => tierForPages(n).printPrice || tierForPages(n).price;

export const bookPrice = (book) =>
    tierForPages(book?.page_count || (book?.pages || []).length).printPrice + (book?.custom_prayer ? CUSTOM_PRAYER_PRICE : 0);

export const money = (n) => `$${Number(n).toFixed(2)}`;
