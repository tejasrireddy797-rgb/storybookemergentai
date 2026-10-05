import logging

logger = logging.getLogger(__name__)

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
    return public_pricing_at(STORYBOOK_RETAIL_PRICE)


def public_pricing_at(price: float) -> dict:
    amount = int(round(float(price) * 100))
    storybook = {
        **STORYBOOK,
        "print_amount": amount,
    }
    return {
        "currency": "usd",
        "print_shipping_price": PRINT_SHIPPING_PRICE,
        "tiers": [{
            **storybook,
            "price": amount / 100,
            "print_price": amount / 100,
        }],
        "addons": [],
    }


async def current_storybook_price() -> float:
    from database import db

    if db is None:
        return STORYBOOK_RETAIL_PRICE
    try:
        settings = await db.app_settings.find_one({"_id": "pricing"})
    except Exception:  # noqa: BLE001
        logger.warning("could not load saved pricing; using the default price")
        return STORYBOOK_RETAIL_PRICE
    try:
        price = float(settings.get("storybook_price")) if settings else STORYBOOK_RETAIL_PRICE
    except (TypeError, ValueError):
        return STORYBOOK_RETAIL_PRICE
    return price if 0 < price <= 9999.99 else STORYBOOK_RETAIL_PRICE
