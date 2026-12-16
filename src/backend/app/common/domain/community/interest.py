from dataclasses import dataclass, field


def strip_name(value: str) -> str:
    if not value.strip():
        raise ValueError("Name cannot be blank.")
    return value.strip()


def normalize_aliases(values: list[str]) -> list[str]:
    if any(not item.strip() or len(item) > 80 for item in values):
        raise ValueError("Aliases must contain 1-80 characters.")
    return list(dict.fromkeys(item.strip().casefold() for item in values))


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestResponse:
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class InterestCatalogResponse:
    items: list[InterestResponse]


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestAdminResponse(InterestResponse):
    sort_order: int = 1000
    active: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestCreateForm:
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = field(default_factory=list)
    sort_order: int = 1000

    def search_terms(self) -> list[str]:
        return list(
            dict.fromkeys(
                [self.id, self.name_ko.casefold(), self.name_en.casefold(), *self.aliases]
            )
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class InterestUpdateForm:
    sort_order: int | None = None
    name_ko: str | None = None
    name_en: str | None = None
    aliases: list[str] | None = None
    active: bool | None = None

    def search_terms(self, existing: list[str]) -> list[str]:
        names = [name.casefold() for name in (self.name_ko, self.name_en) if name is not None]
        aliases = self.aliases if self.aliases is not None else existing
        return list(dict.fromkeys([*names, *aliases]))
