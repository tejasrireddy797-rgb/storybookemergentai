TIERS = {
    "blessing_5": {
        "id": "blessing_5",
        "name": "Little Blessing",
        "pages": 5,
        "amount": 799,
        "lookup_key": "lp_blessing_5",
        "tagline": "A short, heartfelt keepsake.",
        "features": ["5 illustrated story pages + cover & closing blessing", "Personalized names & details", "Dedication & closing blessing", "Print-ready PDF + image download", "Order physical keepsake copies after unlock"],
    },
    "storybook_10": {
        "id": "storybook_10",
        "name": "Heartfelt Story",
        "pages": 10,
        "amount": 1499,
        "lookup_key": "lp_storybook_10",
        "tagline": "Our most-loved keepsake.",
        "popular": True,
        "features": ["10 illustrated story pages + cover & closing blessing", "Personalized names & details", "Your chosen Bible verse", "Dedication & closing blessing", "Print-ready PDF + image download", "Order physical keepsake copies after unlock"],
    },
    "premium_15": {
        "id": "premium_15",
        "name": "Beautiful Keepsake",
        "pages": 15,
        "amount": 2499,
        "lookup_key": "lp_premium_15",
        "tagline": "A fuller journey of faith.",
        "features": ["15 illustrated story pages + cover & closing blessing", "Richer, multi-chapter narrative", "Your chosen Bible verse", "Dedication & closing blessing", "Print-ready PDF + image download", "Order physical keepsake copies after unlock"],
    },
    "deluxe_20": {
        "id": "deluxe_20",
        "name": "Treasured Story",
        "pages": 20,
        "amount": 3499,
        "lookup_key": "lp_deluxe_20",
        "tagline": "The complete heirloom edition.",
        "features": ["20 illustrated story pages + cover & closing blessing", "Epic, chapter-style narrative", "Your chosen Bible verse", "Dedication & closing blessing", "Print-ready PDF + image download", "Order physical keepsake copies after unlock"],
    },
}

PRINT_RETAIL_PRICE_BY_PAGE_COUNT = {
    5: 24.99,
    10: 34.99,
    15: 44.99,
    20: 54.99,
}

ADDONS = {
    "custom_prayer": {
        "id": "custom_prayer",
        "name": "Custom Prayer / Message Page",
        "amount": 299,
        "lookup_key": "lp_addon_custom_prayer",
        "description": "A personalized prayer or message page written from your own words.",
    },
}

PAGE_COUNTS = sorted(t["pages"] for t in TIERS.values())


def tier_for_pages(pages: int) -> dict:
    for t in TIERS.values():
        if t["pages"] == pages:
            return t
    raise ValueError("Unsupported page count")


def public_pricing() -> dict:
    return {
        "currency": "usd",
        "tiers": [{**t, "price": t["amount"] / 100, "print_price": PRINT_RETAIL_PRICE_BY_PAGE_COUNT.get(t["pages"])} for t in TIERS.values()],
        "addons": [{**a, "price": a["amount"] / 100} for a in ADDONS.values()],
    }
