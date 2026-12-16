from dataclasses import dataclass
from typing import Generic, TypeVar

from app.common.usecase import BaseOutput

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Result(BaseOutput, Generic[T]):
    value: T
