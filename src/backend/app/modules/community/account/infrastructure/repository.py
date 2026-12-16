from sqlalchemy import delete, insert, select

from app.infrastructure.database.interface import CurrentSession
from app.modules.community.common.infrastructure.board import Board
from app.modules.community.common.infrastructure.interest import Interest, UserInterest

from ..repository import CommunityAccountRepository


class SqlCommunityAccountRepository(CommunityAccountRepository):
    def __init__(self, session: CurrentSession):
        self._session = session

    async def interests(self, user_id: int) -> tuple[str, ...]:
        rows = await self._session().scalars(
            select(Interest.slug)
            .join(UserInterest, Interest.id == UserInterest.interest_id)
            .where(UserInterest.user_id == user_id, Interest.active.is_(True))
            .order_by(UserInterest.position)
        )
        return tuple(rows)

    async def active_interest_ids(self, slugs: list[str]) -> dict[str, int]:
        if not slugs:
            return {}
        rows = await self._session().execute(
            select(Interest.slug, Interest.id).where(
                Interest.slug.in_(slugs), Interest.active.is_(True)
            )
        )
        return dict(rows.tuples().all())

    async def replace_interests(self, user_id: int, interest_ids: list[int]) -> None:
        db = self._session()
        await db.execute(delete(UserInterest).where(UserInterest.user_id == user_id))
        if interest_ids:
            await db.execute(
                insert(UserInterest),
                [
                    dict(user_id=user_id, interest_id=interest_id, position=position)
                    for position, interest_id in enumerate(interest_ids)
                ],
            )

    async def owns_board(self, user_id: int) -> bool:
        query = select(Board.id).where(Board.owner_id == user_id).limit(1)
        return await self._session().scalar(query) is not None
