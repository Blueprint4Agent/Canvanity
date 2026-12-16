from typing import Protocol


class CleanupTarget(Protocol):
    @property
    def fingerprint(self) -> str: ...

    @property
    def descriptor(self) -> dict[str, str]: ...

    async def remove(self, key: str) -> str | None:
        """Return a sanitized failure code, or None after an idempotent deletion."""
        ...
