const occasionImage = (id) =>
    `https://images.unsplash.com/photo-${id}?crop=entropy&cs=srgb&fm=jpg&q=85&w=1200`;

export const OCCASION_DETAILS = [
    { title: "Birthday", group: "Celebrations", desc: "Celebrate another year with a joyful, personalized keepsake.", image: occasionImage("1464349095431-e9a21285b5f3") },
    { title: "Wedding / Anniversary", group: "Celebrations", desc: "Honor love, commitment, and shared memories.", image: occasionImage("1519741497674-611481863552") },
    { title: "Family Milestone", group: "Celebrations", desc: "Mark meaningful family moments with a custom story.", image: occasionImage("1511895426328-dc8714191300") },
    { title: "Celebration", group: "Celebrations", desc: "Create a one-of-a-kind story for any special event.", image: occasionImage("1530103862676-de8c9debad1d") },
    { title: "Thank You", group: "Appreciation", desc: "Share heartfelt gratitude in a lasting storybook gift.", image: occasionImage("1758687126981-417a59c589a9") },
    { title: "New Baby", group: "Family", desc: "Welcome a new little one with a keepsake story.", image: occasionImage("1555252333-9f8e92e65df9") },
    { title: "Graduation", group: "Milestones", desc: "Capture pride and encouragement for a new chapter ahead.", image: occasionImage("1523050854058-8df90110c9f1") },
    { title: "Other", group: "Milestones", desc: "Choose this when your occasion doesn’t fit another category.", image: occasionImage("1751732347211-212f03325203") },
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

const HERO_OCCASION_TITLES = ["Birthday", "Wedding / Anniversary", "Graduation"];

export const HERO_OCCASIONS = OCCASION_DETAILS
    .filter((o) => HERO_OCCASION_TITLES.includes(o.title))
    .sort((a, b) => HERO_OCCASION_TITLES.indexOf(a.title) - HERO_OCCASION_TITLES.indexOf(b.title))
    .map((o) => ({ title: o.title, desc: o.desc, url: o.image }));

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
