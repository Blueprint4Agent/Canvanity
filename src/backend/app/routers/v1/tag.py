from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import Field, field_validator

from app.common.community_errors import TagErrorCode
from app.common.domain.community import tag
from app.http.dependencies.authentication import SessionUser
from app.http.dependencies.cache import private_no_store
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import ResponseModel, TagResponse
from app.usecases.tag.create_tag import CreateTag, Input as CreateTagInput
from app.usecases.tag.search_tags import Input as SearchTagsInput, SearchTags


class TagCatalogResponse(ResponseModel):
    items: list[TagResponse]


class TagCreateForm(RequestModel):
    name: str = Field(min_length=1, max_length=40)

    @field_validator("name", mode="before")
    @classmethod
    def normalized_display_name(cls, value: object) -> object:
        return tag.normalize_tag_name(value)[0] if isinstance(value, str) else value


class TagSearchQuery(RequestModel):
    q: str = Field(default="", max_length=40)
    limit: int = Field(default=20, ge=1, le=50)

    @field_validator("q", mode="before")
    @classmethod
    def normalized_query(cls, value: object) -> object:
        return (
            tag.normalize_tag_name(value, allow_empty=True)[0] if isinstance(value, str) else value
        )


router = APIRouter()


@router.get(
    "", response_model=TagCatalogResponse, responses=error_responses(TagErrorCode.UNAVAILABLE)
)
@inject
async def search_tags(
    query: Annotated[TagSearchQuery, Query()], *, operation: SearchTags
) -> TagCatalogResponse:
    output = await operation.execute(SearchTagsInput(q=query.q, limit=query.limit))
    return TagCatalogResponse.model_validate(output.value)


@router.post(
    "",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        TagErrorCode.UNAVAILABLE,
        extra={
            status.HTTP_200_OK: {
                "model": TagResponse,
                "description": "Existing normalized tag reused.",
            }
        },
    ),
    dependencies=[Depends(private_no_store)],
)
@inject
async def create_tag(
    form: TagCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateTag,
) -> TagResponse:
    result = (await operation.execute(CreateTagInput(user.id, name=form.name))).value
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return TagResponse.model_validate(result.tag)
