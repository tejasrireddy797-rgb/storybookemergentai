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
    password: str = Field(min_length=6, max_length=128)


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
    page_count: int = Field(default=5, ge=3, le=7)
    art_style: str = "Soft Watercolor"


class Storybook(BaseDocument):
    user_id: str
    title: str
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
    cover_image: str = ""
    pages: List[StoryPage] = []
    closing_blessing: str = ""
    created_at: str = Field(default_factory=utcnow_iso)
