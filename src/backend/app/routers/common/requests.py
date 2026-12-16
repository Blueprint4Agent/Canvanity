from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    PlainValidator,
    StringConstraints,
    field_validator,
)

from app.common.domain.community.board_fields import (
    MAX_BOARD_NAME_LENGTH,
    MAX_BOARD_USER_ID,
    MAX_DESCRIPTION_LENGTH,
    MAX_INTEREST_ID_LENGTH,
    MAX_SLUG_LENGTH,
    MIN_SLUG_LENGTH,
    SLUG_PATTERN,
    normalize_name,
)
from app.common.domain.community.canvas_fields import (
    MAX_CANVAS_SUMMARY_LENGTH,
    MAX_CANVAS_TITLE_LENGTH,
    validate_tag_ids,
)
from app.common.domain.community.tag import MAX_CANVAS_TAGS
from app.common.domain.community.values import MAX_CANVAS_REVISION, MAX_REASON_LENGTH
from app.common.domain.email import Email
from app.common.domain.text import (
    NICKNAME_MAX_LENGTH,
    NICKNAME_MIN_LENGTH,
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    normalize_nickname,
)

EmailInput = Annotated[
    Email,
    PlainValidator(
        Email,
        json_schema_input_type=Annotated[
            str, Field(max_length=Email.MAX_LENGTH, pattern=Email.PATTERN)
        ],
    ),
    PlainSerializer(lambda email: email.value, return_type=str),
]
NicknameInput = Annotated[
    str,
    Field(min_length=NICKNAME_MIN_LENGTH, max_length=NICKNAME_MAX_LENGTH),
    BeforeValidator(lambda v: normalize_nickname(v) if isinstance(v, str) else v),
]
PasswordInput = Annotated[
    str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)
]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BillingSetupForm(RequestModel):
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")


BoardName = Annotated[
    str,
    Field(min_length=1, max_length=MAX_BOARD_NAME_LENGTH),
    AfterValidator(lambda value: normalize_name(value, MAX_BOARD_NAME_LENGTH)),
]


Slug = Annotated[
    str, Field(min_length=MIN_SLUG_LENGTH, max_length=MAX_SLUG_LENGTH, pattern=SLUG_PATTERN)
]


Description = Annotated[str, Field(max_length=MAX_DESCRIPTION_LENGTH)]


BoardUserId = Annotated[int, Field(gt=0, le=MAX_BOARD_USER_ID, strict=True)]


class BoardTextForm(RequestModel):
    model_config = ConfigDict(str_strip_whitespace=True)


def patch_schema(schema: dict, changes: tuple[str, ...]) -> None:
    # Omission preserves a field; explicit null is invalid in the request contract.
    for field in changes:
        schema["properties"][field].pop("default", None)
    schema["allOf"] = [
        {
            "anyOf": [
                {
                    "type": "object",
                    "properties": {field: schema["properties"][field]},
                    "required": [field],
                }
                for field in changes
            ]
        }
    ]


CanvasTitle = Annotated[str, Field(min_length=1, max_length=MAX_CANVAS_TITLE_LENGTH)]


CanvasSummary = Annotated[str, Field(max_length=MAX_CANVAS_SUMMARY_LENGTH)]


class CanvasTagFields(RequestModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    tag_ids: list[UUID] = Field(default_factory=list, max_length=MAX_CANVAS_TAGS)

    @field_validator("tag_ids")
    @classmethod
    def unique_tag_ids(cls, value: list[UUID]) -> list[UUID]:
        return validate_tag_ids(value)


CanvasRevision = Annotated[int, Field(ge=0, le=MAX_CANVAS_REVISION, strict=True)]


class CanvasRevisionForm(RequestModel):
    expected_revision: CanvasRevision


BoardRevision = Annotated[int, Field(ge=0)]


AuditReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_REASON_LENGTH)
]


CanvasCursor = Annotated[str, Field(min_length=1, max_length=2048)]


InterestSlug = Annotated[
    str, Field(min_length=2, max_length=MAX_INTEREST_ID_LENGTH, pattern=SLUG_PATTERN)
]
