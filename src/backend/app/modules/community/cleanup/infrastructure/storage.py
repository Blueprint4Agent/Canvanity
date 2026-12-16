from app.infrastructure.object_storage.base import ObjectStorage, StorageError
from app.infrastructure.object_storage.identity import StorageLocation

from ..domain.storage import CleanupTarget


class CleanupStorage(CleanupTarget):
    def __init__(self, storage: ObjectStorage, location: StorageLocation):
        self._storage = storage
        self._location = location

    @property
    def fingerprint(self) -> str:
        return self._location.fingerprint

    @property
    def descriptor(self) -> dict[str, str]:
        return self._location.descriptor

    async def remove(self, key: str) -> str | None:
        try:
            await self._storage.delete(key)
        except StorageError as exc:
            return exc.code.value
        return None
