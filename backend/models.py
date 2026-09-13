from datetime import datetime, timezone
from typing import Annotated, List, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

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


class CreateStoryInput(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=60)
    occasion: str
    tradition: str
    values: List[str] = []
    tone: str = "Warm & Heartfelt"
    relationship: str = ""
    details: str = ""
    bible_verse: str = ""
    bible_reference: str = ""
    page_count: int = Field(default=5, ge=5, le=20)
    art_style: str = "Soft Watercolor"
    custom_prayer_request: str = Field(default="", max_length=1000)
    photo_ids: List[str] = Field(default=[], max_length=5)
    photo_notes: str = Field(default="", max_length=300)
    photo_consent: bool = False


class Storybook(BaseDocument):
    user_id: str
    title: str = ""
    subtitle: str = ""
    dedication: str = ""
    recipient_name: str
    occasion: str
    tradition: str
    values: List[str] = []
    tone: str = ""
    art_style: str = ""
    bible_verse: str = ""
    bible_reference: str = ""
    page_count: int = 5
    tier_id: str = ""
    custom_prayer_request: str = ""
    custom_prayer: str = ""
    photo_ids: List[str] = []
    photo_notes: str = ""
    photos_deleted_at: Optional[str] = None
    share_token: Optional[str] = None
    share_message: str = ""
    share_enabled: bool = False
    cover_image: str = ""
    cover_prompt: str = ""
    pages: List[StoryPage] = []
    closing_blessing: str = ""
    review_flags: List[dict] = []
    needs_review: bool = False
    status: str = "generating"
    error: str = ""
    is_paid: bool = False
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


class ContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    subject: str = Field(default="", max_length=120)
    message: str = Field(min_length=5, max_length=3000)
