from dataclasses import dataclass, field
from typing import Protocol

from app.common.domain.community.tag import normalize_tag_name
from app.modules.community.common.interface import TagResult


@dataclass(frozen=True, slots=True)
class TagCatalogResult:
    items: list[TagResult]


@dataclass(frozen=True, slots=True)
class TagCreateCommand:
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
    tag: TagResult
    created: bool


class TagModule(Protocol):
    async def search(self, query: TagSearchQuery) -> TagCatalogResult: ...
    async def create(self, user_id: int, form: TagCreateCommand) -> TagCreationResult: ...
