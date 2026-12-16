from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.common.community.errors import TagErrorCode
from app.common.community.tag import TagCatalogResponse, TagCreateForm, TagResponse, TagSearchQuery
from app.http.dependencies.authentication import SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.usecases.tag.create_tag import CreateTag, Input as CreateTagInput
from app.usecases.tag.search_tags import Input as SearchTagsInput, SearchTags

router = APIRouter()


@router.get(
    "", response_model=TagCatalogResponse, responses=error_responses(TagErrorCode.UNAVAILABLE)
)
@inject
async def search_tags(
    query: Annotated[TagSearchQuery, Query()], *, operation: SearchTags
) -> TagCatalogResponse:
    return (await operation.execute(SearchTagsInput(query))).value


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
)
@inject
async def create_tag(
    form: TagCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateTag,
) -> TagResponse:
    result = (await operation.execute(CreateTagInput(user.id, form))).value
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    response.headers["Cache-Control"] = "private, no-store"
    return result.tag
