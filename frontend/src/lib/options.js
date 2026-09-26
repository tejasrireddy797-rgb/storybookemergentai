export const OCCASION_DETAILS = [
    { title: "Birthday Blessing", group: "Celebrations", desc: "Blessings, prayers, and gratitude for another year of God's goodness." },
    { title: "Wedding", group: "Love & Marriage", desc: "A story of two hearts joined before God, family, and friends." },
    { title: "Anniversary", group: "Love & Marriage", desc: "Celebrate years of faithful love and the promises kept along the way." },
    { title: "Engagement", group: "Love & Marriage", desc: "Mark the joyful 'yes' with a story of hope for the road ahead." },
    { title: "Baby Shower & New Baby", group: "Family Milestones", desc: "Welcome a precious new life with prayers and promises of love." },
    { title: "Baptism / Dedication", group: "Faith Milestones", desc: "Celebrate a child welcomed into faith, family, and the family of God." },
    { title: "First Communion", group: "Faith Milestones", desc: "A gentle story for a child's first steps toward the Lord's table." },
    { title: "Confirmation", group: "Faith Milestones", desc: "Honor a young believer's public affirmation of their faith." },
    { title: "Adoption Day", group: "Family Milestones", desc: "A tender story of a child chosen, loved, and brought home forever." },
    { title: "Graduation", group: "Celebrations", desc: "Send a graduate into the world with courage, wisdom, and God's guidance." },
    { title: "New Home Blessing", group: "Family Milestones", desc: "Bless a new home and the family who will fill it with love." },
    { title: "Retirement", group: "Celebrations", desc: "Honor a lifetime of work and the new season God has prepared." },
    { title: "Christmas", group: "Holidays", desc: "Celebrate the birth of Jesus with wonder, warmth, and family joy." },
    { title: "Easter", group: "Holidays", desc: "Faith-centered stories celebrating hope and new life in Christ." },
    { title: "Thanksgiving", group: "Holidays", desc: "Count blessings together and give thanks for God's provision." },
    { title: "Mother's Day", group: "Family Appreciation", desc: "Honor a mother's love, prayers, and quiet strength." },
    { title: "Father's Day", group: "Family Appreciation", desc: "Celebrate a father's guidance, faithfulness, and gentle heart." },
    { title: "Grandparents' Day", group: "Family Appreciation", desc: "A story of legacy, wisdom, and the faith passed down through generations." },
    { title: "Friendship & Family Appreciation", group: "Family Appreciation", desc: "Say thank you to the people God has placed in your life." },
    { title: "Church Celebration", group: "Church Life", desc: "Anniversaries, dedications, and milestones for your church family." },
    { title: "Pastor & Teacher Appreciation", group: "Church Life", desc: "Honor those who shepherd, teach, and serve with faithful hearts." },
    { title: "Sunday School Story", group: "Church Life", desc: "A lesson-friendly story children will love and teachers can share." },
    { title: "Missionary Send-off", group: "Church Life", desc: "Bless those going out to serve with courage and God's provision." },
    { title: "Healing & Comfort", group: "Encouragement", desc: "Gentle words of comfort for someone walking through illness or hardship." },
    { title: "Christian Encouragement", group: "Encouragement", desc: "Lift up a weary heart with hope, truth, and reminders of God's love." },
    { title: "Prayer & Thanksgiving", group: "Encouragement", desc: "A story-shaped prayer of gratitude for answered prayers and daily grace." },
    { title: "Memorial & Remembrance", group: "Encouragement", desc: "Honor a life well lived and the hope we hold in Christ." },
    { title: "Bible-Inspired Story", group: "Bible Stories", desc: "A children's story inspired by the themes and heroes of Scripture." },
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
        desc: "Blessings, prayers, and gratitude for another year of God's goodness.",
        url: "https://images.unsplash.com/photo-1607882602950-622c80fff04d?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1NzZ8MHwxfHNlYXJjaHwxfHxjaHJpc3RtYXMlMjB0cmVlJTIwY296eXxlbnwwfHx8fDE3ODkxNzcxODh8MA&ixlib=rb-4.1.0&q=85",
    },
    {
        title: "Baptism",
        desc: "Celebrate a precious child welcomed into faith and family.",
        url: "https://images.unsplash.com/photo-1566516171511-1c411a59c8ba?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2OTF8MHwxfHNlYXJjaHwxfHxiYWJ5JTIwYmFwdGlzbSUyMGNlcmVtb255fGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85",
    },
    {
        title: "Easter",
        desc: "Faith-centered stories celebrating hope and new life in Christ.",
        url: "https://images.unsplash.com/photo-1679594272406-d0dea7db3a17?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2Njl8MHwxfHNlYXJjaHwxfHxlYXN0ZXIlMjBjcm9zcyUyMHNwcmluZ3xlbnwwfHx8fDE3ODkxNzcxODh8MA&ixlib=rb-4.1.0&q=85",
    },
];

export const PAGE_TIERS = [
    { pages: 5, name: "Little Blessing", price: 7.99, printPrice: 24.99 },
    { pages: 10, name: "Heartfelt Story", price: 14.99, printPrice: 34.99, popular: true },
    { pages: 15, name: "Beautiful Keepsake", price: 24.99, printPrice: 44.99 },
    { pages: 20, name: "Treasured Story", price: 34.99, printPrice: 54.99 },
];

export const CUSTOM_PRAYER_PRICE = 2.99;
export const PRINT_SHIPPING_PRICE = 7.60;

export const tierForPages = (n) => PAGE_TIERS.find((t) => t.pages === n) || PAGE_TIERS[0];
export const printPriceForPages = (n) => tierForPages(n).printPrice || tierForPages(n).price;

export const bookPrice = (book) =>
    tierForPages(book?.page_count || (book?.pages || []).length).price + (book?.custom_prayer ? CUSTOM_PRAYER_PRICE : 0);

export const money = (n) => `$${Number(n).toFixed(2)}`;
