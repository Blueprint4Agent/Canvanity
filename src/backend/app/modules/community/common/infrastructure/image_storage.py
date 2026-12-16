import hashlib

from app.common.community_errors import AssetErrorCode
from app.infrastructure.object_storage.base import ObjectStorage, StorageError, StorageErrorCode
from app.infrastructure.object_storage.identity import StorageLocation
from app.modules.community.common.domain.image import ImageStorage
from app.modules.community.common.exceptions import AssetException


class PrivateImageStorage(ImageStorage):
    def __init__(self, storage: ObjectStorage, location: StorageLocation):
        self._storage = storage
        self._location = location

    @property
    def fingerprint(self) -> str:
        return self._location.fingerprint

    @property
    def descriptor(self) -> dict[str, str]:
        return self._location.descriptor

    async def put(self, key: str, data: bytes) -> None:
        try:
            await self._storage.put(key, data, "image/webp")
        except StorageError as error:
            raise AssetException(
                AssetErrorCode.TOO_LARGE
                if error.code == StorageErrorCode.TOO_LARGE
                else AssetErrorCode.UNAVAILABLE
            ) from None

    async def read(self, key: str, *, size: int, digest: str) -> bytes | None:
        try:
            info = await self._storage.stat(key)
            if info.size != size or info.content_type != "image/webp":
                raise AssetException(AssetErrorCode.UNAVAILABLE)
            stored = await self._storage.get(key)
        except StorageError as error:
            if error.code == StorageErrorCode.NOT_FOUND:
                return None
            raise AssetException(AssetErrorCode.UNAVAILABLE) from None
        if (
            stored.metadata.key != key
            or stored.metadata.content_type != "image/webp"
            or stored.metadata.size != size
            or len(stored.data) != size
            or hashlib.sha256(stored.data).hexdigest() != digest
        ):
            raise AssetException(AssetErrorCode.UNAVAILABLE)
        return stored.data
