from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.domain.community import interest


class InterestResponse(BaseModel):
    id: str
    name_ko: str
    name_en: str
    aliases: list[str] = Field(default_factory=list)


class InterestCatalogResponse(BaseModel):
    items: list[InterestResponse]


class InterestCreateForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sort_order: int = Field(default=1000, ge=0, le=10000)
    id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name_ko: str = Field(min_length=1, max_length=40)
    name_en: str = Field(min_length=1, max_length=40)
    aliases: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("name_ko", "name_en")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return interest.strip_name(value)

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, value: list[str]) -> list[str]:
        return interest.normalize_aliases(value)

    def to_domain(self) -> interest.InterestCreateForm:
        return interest.InterestCreateForm(
            id=self.id,
            name_ko=self.name_ko,
            name_en=self.name_en,
            aliases=self.aliases,
            sort_order=self.sort_order,
        )


class InterestUpdateForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sort_order: int | None = Field(default=None, ge=0, le=10000)
    name_ko: str | None = Field(default=None, min_length=1, max_length=40)
    name_en: str | None = Field(default=None, min_length=1, max_length=40)
    aliases: list[str] | None = Field(default=None, max_length=20)
    active: bool | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Provide non-null fields to update.")
        if self.name_ko is not None:
            self.name_ko = interest.strip_name(self.name_ko)
        if self.name_en is not None:
            self.name_en = interest.strip_name(self.name_en)
        if self.aliases is not None:
            self.aliases = interest.normalize_aliases(self.aliases)
        return self

    def to_domain(self) -> interest.InterestUpdateForm:
        return interest.InterestUpdateForm(
            name_ko=self.name_ko,
            name_en=self.name_en,
            active=self.active,
            sort_order=self.sort_order,
            aliases=self.aliases,
        )


class InterestAdminResponse(InterestResponse):
    sort_order: int = 1000
    active: bool
