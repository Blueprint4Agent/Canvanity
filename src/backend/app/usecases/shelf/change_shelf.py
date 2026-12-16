from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import ShelfPatchCommand
from app.modules.community.shelf.interface import ShelfModule, ShelfResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    shelf_id: UUID
    expected_revision: int
    reason: str
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    icon: str | None = None
    purpose: Literal["general", "notice"] | None = None
    classification: Literal["manual"] | None = None
    is_visible: bool | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelfResult


class ChangeShelf(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = ShelfPatchCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            name=data.name,
            slug=data.slug,
            description=data.description,
            icon=data.icon,
            purpose=data.purpose,
            classification=data.classification,
            is_visible=data.is_visible,
        )
        return Output(await self._module.change(data.user_id, data.shelf_id, command))
