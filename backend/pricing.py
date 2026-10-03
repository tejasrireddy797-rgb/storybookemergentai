# Stories We Wrote sells exactly one product: the printed "Storybook".
# 20 printed interior story pages, plus a separate wraparound hardcover with a
# photo + recipient name on the front and a photo + occasion message on the back.
# The retail price is shipping-inclusive (standard shipping) and is the single
# amount charged at Stripe checkout.
STORYBOOK_ID = "storybook"
STORYBOOK_NAME = "Storybook"
STORYBOOK_PAGE_COUNT = 20
STORYBOOK_RETAIL_PRICE = 35.99
PRINT_PROVIDER_BASE_PRICE = 13.00
PRINT_SHIPPING_PRICE = 7.60
STORYBOOK_PRINT_AMOUNT = int(round(STORYBOOK_RETAIL_PRICE * 100))

STORYBOOK = {
    "id": STORYBOOK_ID,
    "name": STORYBOOK_NAME,
    "pages": STORYBOOK_PAGE_COUNT,
    "print_amount": STORYBOOK_PRINT_AMOUNT,
    "tagline": "One beautiful printed keepsake, made just for them.",
    "features": [
        f"{STORYBOOK_PAGE_COUNT} illustrated, personalized story pages",
        "Front cover with your photo and their name",
        "Back cover with a photo and your occasion message",
        "One printed copy with standard shipping",
    ],
}

PAGE_COUNTS = [STORYBOOK_PAGE_COUNT]


def tier_for_pages(pages: int) -> dict:
    if pages == STORYBOOK_PAGE_COUNT:
        return STORYBOOK
    raise ValueError(f"Storybooks have exactly {STORYBOOK_PAGE_COUNT} pages")


def public_pricing() -> dict:
    return {
        "currency": "usd",
        "print_shipping_price": PRINT_SHIPPING_PRICE,
        "tiers": [{
            **STORYBOOK,
            "price": STORYBOOK_PRINT_AMOUNT / 100,
            "print_price": STORYBOOK_PRINT_AMOUNT / 100,
        }],
        "addons": [],
    }
