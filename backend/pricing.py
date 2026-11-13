# Stories We Wrote sells exactly one product: the printed "Storybook".
# 20 pages total, counting the covers: an 18-page illustrated story interior,
# plus a front cover (photo + recipient name) and a back cover (photo +
# occasion message), i.e. 20 pages including both covers.
# The retail price is shipping-inclusive (standard shipping) and is the single
# amount charged at Stripe checkout.
STORYBOOK_ID = "storybook"
STORYBOOK_NAME = "Storybook"
STORYBOOK_PAGE_COUNT = 20  # total pages including front + back cover
STORYBOOK_COVER_PAGES = 2  # front cover + back cover
STORYBOOK_STORY_PAGES = STORYBOOK_PAGE_COUNT - STORYBOOK_COVER_PAGES  # illustrated story pages
STORYBOOK_RETAIL_PRICE = 35.99
PRINT_PROVIDER_BASE_PRICE = 13.00
PRINT_SHIPPING_PRICE = 7.60
STORYBOOK_PRINT_AMOUNT = int(round(STORYBOOK_RETAIL_PRICE * 100))
MAX_PRINT_AMOUNT = 999999

STORYBOOK = {
    "id": STORYBOOK_ID,
    "name": STORYBOOK_NAME,
    "pages": STORYBOOK_PAGE_COUNT,
    "print_amount": STORYBOOK_PRINT_AMOUNT,
    "tagline": "One beautiful printed keepsake, made just for them.",
    "features": [
        f"{STORYBOOK_STORY_PAGES} illustrated, personalized story pages",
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


def validate_print_amount(value) -> int:
    if type(value) is not int or not 50 <= value <= MAX_PRINT_AMOUNT:
        raise ValueError(f"print_amount must be an integer between 50 and {MAX_PRINT_AMOUNT} cents")
    return value


async def configured_pricing(database=None) -> dict:
    """Read live retail pricing without changing the fixed Storybook product."""
    if database is None:
        from database import db
        database = db
    settings = await database.settings.find_one({"_id": "pricing"})
    if settings is None:
        legacy = await database.app_settings.find_one({"_id": "pricing"})
        if legacy is not None:
            amount = validate_print_amount(
                legacy["print_amount"] if "print_amount" in legacy
                else int(round(float(legacy["storybook_price"]) * 100))
            )
            # Never overwrite a canonical price saved during this migration.
            await database.settings.update_one(
                {"_id": "pricing"}, {"$setOnInsert": {"print_amount": amount}}, upsert=True,
            )
            settings = await database.settings.find_one({"_id": "pricing"})
            if settings is None:
                raise RuntimeError("Pricing migration did not persist")
    amount = STORYBOOK_PRINT_AMOUNT
    if settings:
        amount = validate_print_amount(settings["print_amount"])
    result = public_pricing()
    result["tiers"][0].update(print_amount=amount, price=amount / 100, print_price=amount / 100)
    return result


async def configured_tier_for_pages(pages: int, database=None) -> dict:
    tier_for_pages(pages)
    return (await configured_pricing(database))["tiers"][0]


async def current_storybook_price() -> float:
    """Compatibility dollar API backed by the same persisted cents as checkout."""
    return (await configured_pricing())["tiers"][0]["print_amount"] / 100
