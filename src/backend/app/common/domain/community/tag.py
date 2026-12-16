import unicodedata
from dataclasses import dataclass, field
from uuid import UUID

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


@dataclass(frozen=True, slots=True)
class TagResponse:
    id: UUID
    name: str


@dataclass(frozen=True, slots=True)
class TagCatalogResponse:
    items: list[TagResponse]


@dataclass(frozen=True, slots=True)
class TagCreateForm:
    name: str
    normalized_name: str = field(init=False)

    def __post_init__(self) -> None:
        name, key = normalize_tag_name(self.name)
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "normalized_name", key)


@dataclass(frozen=True, slots=True)
class TagSearchQuery:
    q: str = ""
    limit: int = 20
    normalized_query: str = field(init=False)

    def __post_init__(self) -> None:
        if not 1 <= self.limit <= 50:
            raise ValueError("Tag search limit must be between 1 and 50.")
        name, key = normalize_tag_name(self.q, allow_empty=True)
        object.__setattr__(self, "q", name)
        object.__setattr__(self, "normalized_query", key)


@dataclass(frozen=True, slots=True)
class TagCreationResult:
    tag: TagResponse
    created: bool
