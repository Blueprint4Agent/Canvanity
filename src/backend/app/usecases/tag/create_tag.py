from dataclasses import dataclass

from app.common.domain.community.tag import TagCreateForm, TagCreationResult
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.tag.interface import TagModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    form: TagCreateForm


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: TagCreationResult


class CreateTag(BaseUseCase[Input, Output]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        return Output(await self._module.create(data.user_id, data.form))
