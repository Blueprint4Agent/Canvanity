import re
from dataclasses import dataclass, field
from typing import Protocol

from app.common.domain.community.board_fields import MAX_INTEREST_ID_LENGTH, SLUG_PATTERN
from app.common.domain.community.interest import (
    MAX_INTEREST_SORT_ORDER,
    normalize_aliases,
    strip_name,
)


def _validate_sort_order(value: int) -> None:
    if type(value) is not int or not 0 <= value <= MAX_INTEREST_SORT_ORDER:
        raise ValueError("Sort order must be an integer between 0 and 10000.")


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestResult:
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class InterestCatalogResult:
    items: list[InterestResult]


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestAdminResult(InterestResult):
    sort_order: int = 1000
    active: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestCreateCommand:
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = field(default_factory=list)
    sort_order: int = 1000

    def __post_init__(self) -> None:
        if (
            not isinstance(self.id, str)
            or not 2 <= len(self.id) <= MAX_INTEREST_ID_LENGTH
            or not re.fullmatch(SLUG_PATTERN, self.id)
        ):
            raise ValueError("Invalid interest identifier.")
        _validate_sort_order(self.sort_order)
        object.__setattr__(self, "name_ko", strip_name(self.name_ko))
        object.__setattr__(self, "name_en", strip_name(self.name_en))
        object.__setattr__(self, "aliases", normalize_aliases(self.aliases))

    def search_terms(self) -> list[str]:
        return list(
            dict.fromkeys(
                [self.id, self.name_ko.casefold(), self.name_en.casefold(), *self.aliases]
            )
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestUpdateCommand:
    sort_order: int | None = None
    name_ko: str | None = None
    name_en: str | None = None
    aliases: list[str] | None = None
    active: bool | None = None

    def __post_init__(self) -> None:
        if all(
            value is None
            for value in (self.sort_order, self.name_ko, self.name_en, self.aliases, self.active)
        ):
            raise ValueError("Provide non-null fields to update.")
        if self.sort_order is not None:
            _validate_sort_order(self.sort_order)
        if self.active is not None and not isinstance(self.active, bool):
            raise ValueError("Active must be a boolean.")
        if self.name_ko is not None:
            object.__setattr__(self, "name_ko", strip_name(self.name_ko))
        if self.name_en is not None:
            object.__setattr__(self, "name_en", strip_name(self.name_en))
        if self.aliases is not None:
            object.__setattr__(self, "aliases", normalize_aliases(self.aliases))

    def search_terms(self, existing: list[str]) -> list[str]:
        names = [name.casefold() for name in (self.name_ko, self.name_en) if name is not None]
        aliases = self.aliases if self.aliases is not None else existing
        return list(dict.fromkeys([*names, *aliases]))


class InterestModule(Protocol):
    async def catalog(self) -> InterestCatalogResult: ...
    async def create(self, form: InterestCreateCommand) -> InterestAdminResult: ...
    async def update(self, slug: str, form: InterestUpdateCommand) -> InterestAdminResult: ...
    async def list_admin(self) -> list[InterestAdminResult]: ...
