PRINT_PROVIDER_BASE_PRICE = 13.00
PRINT_SHIPPING_PRICE = 7.60

PRINT_RETAIL_PRICE_BY_PAGE_COUNT = {
    5: 26.99,
    10: 26.99,
    15: 26.99,
    20: 26.99,
}

TIERS = {
    "blessing_5": {
        "id": "blessing_5",
        "name": "Little Blessing",
        "pages": 5,
        "print_amount": int(round(PRINT_RETAIL_PRICE_BY_PAGE_COUNT[5] * 100)),
        "tagline": "A short, heartfelt keepsake.",
        "features": ["5 illustrated story pages + cover & closing page", "Personalized names & details", "Dedication included", "One printed copy with standard shipping"],
    },
    "storybook_10": {
        "id": "storybook_10",
        "name": "Heartfelt Story",
        "pages": 10,
        "print_amount": int(round(PRINT_RETAIL_PRICE_BY_PAGE_COUNT[10] * 100)),
        "tagline": "Our most-loved keepsake.",
        "popular": True,
        "features": ["10 illustrated story pages + cover & closing page", "Personalized names & details", "Your chosen quote or message", "Dedication included", "One printed copy with standard shipping"],
    },
    "premium_15": {
        "id": "premium_15",
        "name": "Beautiful Keepsake",
        "pages": 15,
        "print_amount": int(round(PRINT_RETAIL_PRICE_BY_PAGE_COUNT[15] * 100)),
        "tagline": "A fuller keepsake journey.",
        "features": ["15 illustrated story pages + cover & closing page", "Richer, multi-chapter narrative", "Your chosen quote or message", "Dedication included", "One printed copy with standard shipping"],
    },
    "deluxe_20": {
        "id": "deluxe_20",
        "name": "Treasured Story",
        "pages": 20,
        "print_amount": int(round(PRINT_RETAIL_PRICE_BY_PAGE_COUNT[20] * 100)),
        "tagline": "The complete heirloom edition.",
        "features": ["20 illustrated story pages + cover & closing page", "Epic, chapter-style narrative", "Your chosen quote or message", "Dedication included", "One printed copy with standard shipping"],
    },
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
        "print_shipping_price": PRINT_SHIPPING_PRICE,
        "tiers": [{
            **t,
            "price": t["print_amount"] / 100,
            "print_price": t["print_amount"] / 100,
        } for t in TIERS.values()],
        "addons": [{**a, "price": a["amount"] / 100} for a in ADDONS.values()],
    }
