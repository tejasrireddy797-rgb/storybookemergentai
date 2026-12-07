from datetime import datetime, timezone
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, conlist, field_validator

PyObjectId = Annotated[str, BeforeValidator(str)]


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class BaseDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)
    id: Optional[PyObjectId] = Field(default=None, alias="_id")

    @classmethod
    def from_mongo(cls, doc: Optional[dict]):
        if not doc:
            return None
        return cls(**doc)

    def to_mongo(self) -> dict:
        data = self.model_dump(by_alias=True, exclude_none=True)
        data.pop("_id", None)
        return data


# ---------- Auth ----------
class RegisterInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginInput(BaseModel):
    email: EmailStr
    password: str


# ---------- Storybook ----------
class StoryPage(BaseModel):
    page_number: int
    text: str
    illustration_prompt: str = ""
    image_base64: str = ""
    image_reviewed: bool = False


class PhotoMetadata(BaseModel):
    photo_id: str = Field(default="", max_length=80)
    person_name: str = Field(default="", max_length=80)
    role: str = Field(default="", max_length=80)
    description: str = Field(default="", max_length=200)


class CreateStoryInput(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=60)
    occasion: str = Field(min_length=1, max_length=100)
    tradition: str
    values: List[str] = Field(default_factory=list)
    tone: str = "Warm & Heartfelt"
    relationship: str = ""
    details: str = ""
    bible_verse: str = ""
    bible_reference: str = ""
    page_count: Literal[20] = 20
    art_style: str = "Soft Watercolor"
    custom_prayer_request: str = Field(default="", max_length=1000)
    photo_ids: conlist(str, max_length=5) = Field(default_factory=list)
    photo_notes: str = Field(default="", max_length=300)
    photo_metadata: conlist(PhotoMetadata, max_length=5) = Field(default_factory=list)
    photo_consent: bool = False
    front_cover_photo_id: str = Field(default="", max_length=80)
    back_cover_photo_id: str = Field(default="", max_length=80)
    back_cover_message: str = Field(default="", max_length=300)
    no_forehead_marks: bool = False


class Storybook(BaseDocument):
    user_id: str
    title: str = ""
    subtitle: str = ""
    dedication: str = ""
    recipient_name: str
    occasion: str
    tradition: str
    values: List[str] = Field(default_factory=list)
    tone: str = ""
    art_style: str = ""
    bible_verse: str = ""
    bible_reference: str = ""
    page_count: int = 20
    tier_id: str = ""
    custom_prayer_request: str = ""
    custom_prayer: str = ""
    photo_ids: List[str] = Field(default_factory=list)
    photo_notes: str = ""
    photo_metadata: List[PhotoMetadata] = Field(default_factory=list)
    front_cover_photo_id: str = ""
    back_cover_photo_id: str = ""
    back_cover_message: str = ""
    photos_deleted_at: Optional[str] = None
    share_token: Optional[str] = None
    share_message: str = ""
    share_enabled: bool = False
    cover_image: str = ""
    back_cover_image: str = ""
    cover_prompt: str = ""
    pages: List[StoryPage] = Field(default_factory=list)
    closing_blessing: str = ""
    review_flags: List[dict] = Field(default_factory=list)
    needs_review: bool = False
    status: str = "generating"
    error: str = ""
    is_paid: bool = False
    is_preview: bool = False
    generation_input: dict = Field(default_factory=dict)
    repainting_page: Optional[int] = None
    repaint_count: int = 0
    metadata_revision: int = 0
    paid_at: Optional[str] = None
    order_id: Optional[str] = None
    created_at: str = Field(default_factory=utcnow_iso)


class Photo(BaseDocument):
    user_id: str
    storage_path: str
    original_filename: str = ""
    content_type: str = "image/jpeg"
    size: int = 0
    storybook_id: Optional[str] = None
    is_deleted: bool = False
    created_at: str = Field(default_factory=utcnow_iso)


class ShareInput(BaseModel):
    message: str = Field(default="", max_length=600)


class PreviewEditInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient_name: str = Field(default="", min_length=1, max_length=60)
    occasion: str = Field(default="", min_length=1, max_length=100)
    dedication: str = Field(default="", max_length=300)
    closing_blessing: str = Field(default="", max_length=300)
    back_cover_message: str = Field(default="", max_length=300)

    @field_validator("recipient_name", "occasion")
    @classmethod
    def strip_nonblank_fields(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value


class ContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    subject: str = Field(default="", max_length=120)
    message: str = Field(min_length=5, max_length=3000)


# ---------- Print orders ----------
class ShippingAddress(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    street1: str = Field(min_length=1, max_length=120)
    street2: str = Field(default="", max_length=120)
    city: str = Field(min_length=1, max_length=80)
    state_code: str = Field(default="", max_length=40)
    country_code: str = Field(min_length=2, max_length=2)
    postcode: str = Field(min_length=1, max_length=20)
    phone_number: str = Field(default="", max_length=30)


class PrintOrderLineItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    external_id: str = Field(alias="externalId")
    pod_package_id: str = Field(alias="podPackageId")
    quantity: int = Field(ge=1, le=100)
    page_count: int = Field(ge=3, le=20, alias="pageCount")
    unit_price: float = Field(ge=0, alias="unitPrice")
    total_price: float = Field(ge=0, alias="totalPrice")
    interior_source_url: str = Field(alias="interiorSourceUrl")
    interior_source_md5sum: str = Field(alias="interiorSourceMd5sum")
    cover_source_url: str = Field(alias="coverSourceUrl")
    cover_source_md5sum: str = Field(alias="coverSourceMd5sum")
    sku: str = ""


class CreatePrintOrderInput(BaseModel):
    storybook_id: str
    page_count: Literal[20] = 20
    quantity: Literal[1] = 1
    approved_for_print: bool = Field(default=False, strict=True)
    shipping_address: ShippingAddress
    contact_email: EmailStr | None = None
    shipping_level: str = "MAIL"


class CheckoutPayload(CreatePrintOrderInput):
    stripe_payment_id: str | None = Field(default=None, min_length=1, max_length=200)


class PrintOrder(BaseDocument):
    order_id: str = Field(alias="orderId")
    storybook_id: str = Field(default="", alias="storybookId")
    customer_id: str = Field(alias="customerId")
    email: EmailStr
    shipping_address: ShippingAddress = Field(alias="shippingAddress")
    line_items: list[PrintOrderLineItem] = Field(alias="lineItems")
    printful_order_id: str = Field(default="", alias="printfulOrderId")
    printify_order_id: str = Field(default="", alias="printifyOrderId")
    prodigi_job_id: str = Field(default="", alias="prodigiJobId")
    rpi_order_id: str = Field(default="", alias="rpiOrderId")
    provider: str = ""
    approved_for_print: bool = False
    approved_at: Optional[str] = None
    approved_by: str = ""
    status: str = "CREATED"
    status_message: str = Field(default="", alias="statusMessage")
    asset_token: str = Field(default="", alias="assetToken")
    tracking_info: dict = Field(default_factory=dict, alias="trackingInfo")
    created_at: str = Field(default_factory=utcnow_iso, alias="createdAt")
    updated_at: str = Field(default_factory=utcnow_iso, alias="updatedAt")
