from collections.abc import AsyncIterable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NormalizedImage:
    data: bytes
    width: int
    height: int
    frames: int


class ImageEncoder(Protocol):
    async def encode(self, chunks: AsyncIterable[bytes]) -> NormalizedImage: ...


class ImageStorage(Protocol):
    @property
    def fingerprint(self) -> str: ...

    @property
    def descriptor(self) -> dict[str, str]: ...

    async def put(self, key: str, data: bytes) -> None: ...

    async def read(self, key: str, *, size: int, digest: str) -> bytes | None:
        """Return verified WebP bytes, or None if the object no longer exists."""
        ...
