from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.tag.interface import TagCreateCommand, TagCreationResult, TagModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    name: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: TagCreationResult


class CreateTag(BaseUseCase[Input, Output]):
    def __init__(self, module: TagModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        form = TagCreateCommand(name=data.name)
        return Output(await self._module.create(data.user_id, form))
