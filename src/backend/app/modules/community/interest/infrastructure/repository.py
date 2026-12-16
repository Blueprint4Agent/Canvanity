from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.common.community_errors import AuthErrorCode, AuthException
from app.common.domain.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestResponse,
    InterestUpdateForm,
)
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.infrastructure.schema import Interest, InterestAlias

from ..repository import InterestRepository


class SqlInterestRepository(InterestRepository):
    def __init__(self, db: OpenSession):
        self._open = db

    async def list_active(self) -> InterestCatalogResponse:
        async with self._open() as db:
            items = (
                await db.scalars(
                    select(Interest)
                    .where(Interest.active.is_(True))
                    .options(selectinload(Interest.aliases))
                    .order_by(Interest.sort_order, Interest.id)
                )
            ).all()
            return InterestCatalogResponse(
                items=[
                    InterestResponse(
                        id=item.slug,
                        name_ko=item.name_ko,
                        name_en=item.name_en,
                        aliases=[alias.alias for alias in item.aliases],
                    )
                    for item in items
                ]
            )

    async def create(self, form: InterestCreateForm) -> InterestAdminResponse:
        try:
            async with self._open() as db:
                item = Interest(
                    slug=form.id,
                    name_ko=form.name_ko,
                    name_en=form.name_en,
                    active=True,
                    sort_order=form.sort_order,
                )
                terms = form.search_terms()
                item.aliases = [InterestAlias(alias=term) for term in terms]
                db.add(item)
                await db.commit()
                return InterestAdminResponse(
                    id=item.slug,
                    name_ko=item.name_ko,
                    name_en=item.name_en,
                    active=item.active,
                    sort_order=item.sort_order,
                    aliases=terms,
                )
        except IntegrityError as error:
            raise AuthException(code=AuthErrorCode.INTEREST_ALREADY_EXISTS) from error

    async def update(self, slug: str, form: InterestUpdateForm) -> InterestAdminResponse | None:
        try:
            async with self._open() as db:
                item = await db.scalar(
                    select(Interest)
                    .where(Interest.slug == slug)
                    .options(selectinload(Interest.aliases))
                )
                if item is None:
                    return None
                for field in ("name_ko", "name_en", "active", "sort_order"):
                    if (value := getattr(form, field)) is not None:
                        setattr(item, field, value)
                existing = {alias.alias: alias for alias in item.aliases}
                terms = form.search_terms(list(existing))
                item.aliases = [existing.get(term) or InterestAlias(alias=term) for term in terms]
                await db.commit()
                return InterestAdminResponse(
                    id=item.slug,
                    name_ko=item.name_ko,
                    name_en=item.name_en,
                    active=item.active,
                    sort_order=item.sort_order,
                    aliases=terms,
                )
        except IntegrityError as error:
            raise AuthException(code=AuthErrorCode.INTEREST_ALREADY_EXISTS) from error

    async def list_admin(self) -> list[InterestAdminResponse]:
        async with self._open() as db:
            items = (
                await db.scalars(
                    select(Interest)
                    .options(selectinload(Interest.aliases))
                    .order_by(Interest.sort_order, Interest.id)
                )
            ).all()
            return [
                InterestAdminResponse(
                    id=item.slug,
                    name_ko=item.name_ko,
                    name_en=item.name_en,
                    active=item.active,
                    sort_order=item.sort_order,
                    aliases=[alias.alias for alias in item.aliases],
                )
                for item in items
            ]
