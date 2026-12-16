from .exceptions import BoardOwnershipRequired, InterestNotAvailable
from .interface import CommunityAccountModule
from .repository import CommunityAccountRepository


class CommunityAccountModuleImpl(CommunityAccountModule):
    def __init__(self, repository: CommunityAccountRepository):
        self._repository = repository

    async def interests(self, user_id: int) -> tuple[str, ...]:
        return await self._repository.interests(user_id)

    async def replace_interests(self, user_id: int, interests: list[str]) -> None:
        selected = list(dict.fromkeys(interests))
        available = await self._repository.active_interest_ids(selected)
        if len(available) != len(selected):
            raise InterestNotAvailable()
        await self._repository.replace_interests(user_id, [available[slug] for slug in selected])

    async def authorize_deletion(self, user_id: int) -> None:
        if await self._repository.owns_board(user_id):
            raise BoardOwnershipRequired()
