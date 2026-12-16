import unicodedata
from dataclasses import dataclass
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_CANVAS_TAGS = 10


def normalize_tag_name(value: str, *, allow_empty: bool = False) -> tuple[str, str]:
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("Tag names must contain valid UTF-8.") from error
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
        raise ValueError("Tag names cannot contain control or format characters.")
    name = unicodedata.normalize("NFC", value).strip()
    key = unicodedata.normalize("NFC", name.casefold())
    if (not name and not allow_empty) or len(name) > 40 or len(key) > 80:
        raise ValueError("Tag names must contain 1-40 characters and a normalized key up to 80.")
    return name, key


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str


class TagCatalogResponse(BaseModel):
    items: list[TagResponse]


class TagCreateForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40)

    @field_validator("name", mode="before")
    @classmethod
    def normalized_display_name(cls, value: object) -> object:
        return normalize_tag_name(value)[0] if isinstance(value, str) else value


class TagSearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=40)
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("q", mode="before")
    @classmethod
    def normalized_query(cls, value: object) -> object:
        return normalize_tag_name(value, allow_empty=True)[0] if isinstance(value, str) else value


@dataclass(frozen=True)
class TagCreationResult:
    tag: TagResponse
    created: bool
