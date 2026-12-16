from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.domain.community import tag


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
        return tag.normalize_tag_name(value)[0] if isinstance(value, str) else value

    def to_domain(self) -> tag.TagCreateForm:
        return tag.TagCreateForm(name=self.name)


class TagSearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=40)
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("q", mode="before")
    @classmethod
    def normalized_query(cls, value: object) -> object:
        return (
            tag.normalize_tag_name(value, allow_empty=True)[0] if isinstance(value, str) else value
        )

    def to_domain(self) -> tag.TagSearchQuery:
        return tag.TagSearchQuery(q=self.q, limit=self.limit)
