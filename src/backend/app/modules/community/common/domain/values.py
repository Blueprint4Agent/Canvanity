from dataclasses import InitVar, dataclass

from app.common.domain.community.values import MAX_REASON_LENGTH


@dataclass(frozen=True, slots=True)
class Revision:
    value: int
    maximum: InitVar[int | None] = None

    def __post_init__(self, maximum: int | None) -> None:
        if type(self.value) is not int or self.value < 0:
            raise ValueError("Revision must be a non-negative integer.")
        if maximum is not None and self.value > maximum:
            raise ValueError("Revision is out of range.")


@dataclass(frozen=True, slots=True)
class AuditReason:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not 1 <= len(self.value.strip()) <= MAX_REASON_LENGTH:
            raise ValueError("Provide an audit reason.")
        object.__setattr__(self, "value", self.value.strip())


@dataclass(frozen=True, slots=True, kw_only=True)
class AuditedChange:
    expected_revision: int
    reason: str

    def __post_init__(self) -> None:
        Revision(self.expected_revision)
        object.__setattr__(self, "reason", AuditReason(self.reason).value)
