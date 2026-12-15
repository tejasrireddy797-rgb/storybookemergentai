export const OCCASION_DETAILS = [
    { title: "Birthday", group: "Celebrations", desc: "Celebrate another year with a joyful, personalized keepsake.", image: "/occasions/birthday.jpg" },
    { title: "Wedding / Anniversary", group: "Celebrations", desc: "Honor love, commitment, and shared memories.", image: "/occasions/wedding.jpg" },
    { title: "Family Milestone", group: "Celebrations", desc: "Mark meaningful family moments with a custom story.", image: "/occasions/family-milestone.jpg" },
    { title: "Celebration", group: "Celebrations", desc: "Create a one-of-a-kind story for any special event.", image: "/occasions/celebration.jpg" },
    { title: "Thank You", group: "Appreciation", desc: "Share heartfelt gratitude in a lasting storybook gift.", image: "/occasions/thank-you.jpg" },
    { title: "New Baby", group: "Family", desc: "Welcome a new little one with a keepsake story.", image: "/occasions/new-baby.jpg" },
    { title: "Graduation", group: "Milestones", desc: "Capture pride and encouragement for a new chapter ahead.", image: "/occasions/graduation.jpg" },
    { title: "Other", group: "Milestones", desc: "Choose this when your occasion doesn’t fit another category.", image: "/occasions/other.jpg" },
];

export const OCCASIONS = OCCASION_DETAILS.map((o) => o.title);

export const OCCASION_GROUPS = [...new Set(OCCASION_DETAILS.map((o) => o.group))];

export const TRADITIONS = [
    "Christian",
    "Non-Christian",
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
    "Patience",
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

export const ART_STYLES_CLASSIC = [
    "Soft Watercolor",
    "Classic Storybook Illustration",
    "Gentle Cartoon",
    "Elegant Family Portrait",
];

export const ART_STYLE_SAMPLES = {
    "Soft Watercolor": "/styles/soft-watercolor.jpg",
    "Classic Storybook Illustration": "/styles/classic-storybook.jpg",
    "Gentle Cartoon": "/styles/gentle-cartoon.jpg",
    "Bible-Inspired Fresco": "/styles/bible-fresco.jpg",
    "Elegant Family Portrait": "/styles/elegant-portrait.jpg",
};

const HERO_OCCASION_TITLES = ["Birthday", "Wedding / Anniversary", "Graduation"];

export const HERO_OCCASIONS = OCCASION_DETAILS
    .filter((o) => HERO_OCCASION_TITLES.includes(o.title))
    .sort((a, b) => HERO_OCCASION_TITLES.indexOf(a.title) - HERO_OCCASION_TITLES.indexOf(b.title))
    .map((o) => ({ title: o.title, desc: o.desc, url: o.image }));

// Stories We Wrote offers exactly one product: the printed Storybook — 20 pages
// in total including the front and back covers (18 illustrated story pages).
// Keep in sync with backend/pricing.py (STORYBOOK_PAGE_COUNT / STORYBOOK_RETAIL_PRICE).
export const STORYBOOK_PAGE_COUNT = 20; // total pages including both covers
export const STORYBOOK_STORY_PAGES = STORYBOOK_PAGE_COUNT - 2; // illustrated story pages
export const STORYBOOK_PRICE = 35.99;
export const BACK_COVER_MESSAGE_MAX = 300;

export const STORYBOOK = {
    id: "storybook",
    name: "Storybook",
    pages: STORYBOOK_PAGE_COUNT,
    storyPages: STORYBOOK_STORY_PAGES,
    price: STORYBOOK_PRICE,
    features: [
        `${STORYBOOK_STORY_PAGES} illustrated story pages, printed`,
        "Front cover with your photo and their name",
        "Back cover with a photo and your occasion message",
        "Standard shipping included",
    ],
};

export const isCurrentStorybookFormat = (book) => Number(book?.page_count) === STORYBOOK_PAGE_COUNT;

export const bookPrice = () => STORYBOOK_PRICE;

export const money = (n) => `$${Number(n).toFixed(2)}`;
