from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError

from app.common.community_errors import AuthErrorCode, TagErrorCode
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.exceptions import AuthException, TagException
from app.modules.community.common.infrastructure.schema import Tag
from app.modules.community.common.infrastructure.users import users
from app.modules.community.common.interface import TagResult
from app.modules.community.tag.interface import (
    TagCatalogResult,
    TagCreateCommand,
    TagCreationResult,
    TagSearchQuery,
)

from ..repository import TagRepository


class SqlTagRepository(TagRepository):
    def __init__(self, db: OpenSession):
        self._open = db

    async def search(self, query: TagSearchQuery) -> TagCatalogResult:
        try:
            async with self._open() as db:
                rows = (
                    await db.scalars(
                        select(Tag)
                        .where(
                            Tag.normalized_name.contains(query.normalized_query, autoescape=True)
                        )
                        .order_by(Tag.normalized_name, Tag.id)
                        .limit(query.limit)
                    )
                ).all()
                return TagCatalogResult(items=[TagResult(id=row.id, name=row.name) for row in rows])
        except SQLAlchemyError as error:
            raise TagException(TagErrorCode.UNAVAILABLE) from error

    async def get_or_create(self, user_id: int, form: TagCreateCommand) -> TagCreationResult:
        try:
            async with self._open() as db:
                if db.bind.dialect.name == "sqlite":
                    await db.execute(text("BEGIN IMMEDIATE"))
                active = await db.scalar(
                    select(users.c.id)
                    .where(users.c.id == user_id, users.c.is_active.is_(True))
                    .with_for_update(read=True)
                )
                if active is None:
                    raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
                insert = sqlite_insert if db.bind.dialect.name == "sqlite" else pg_insert
                new_id = await db.scalar(
                    insert(Tag)
                    .values(id=uuid4(), name=form.name, normalized_name=form.normalized_name)
                    .on_conflict_do_nothing(index_elements=[Tag.normalized_name])
                    .returning(Tag.id)
                )
                tag = await db.scalar(
                    select(Tag).where(Tag.normalized_name == form.normalized_name)
                )
                if tag is None:
                    raise TagException(TagErrorCode.UNAVAILABLE)
                result = TagCreationResult(
                    TagResult(id=tag.id, name=tag.name), created=new_id is not None
                )
                await db.commit()
                return result
        except SQLAlchemyError as error:
            raise TagException(TagErrorCode.UNAVAILABLE) from error
