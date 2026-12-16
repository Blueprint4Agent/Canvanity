from sqlalchemy import Boolean, ForeignKey, Integer, String, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.common.community.errors import AuthErrorCode, AuthException
from app.common.community.interest import (
    InterestAdminResponse,
    InterestCatalogResponse,
    InterestCreateForm,
    InterestResponse,
    InterestUpdateForm,
)
from app.infrastructure.database.base import Base
from app.infrastructure.database.interface import OpenSession
from app.modules.community.common.repository import InterestRepository as InterestRepositoryPort


class Interest(Base):
    __tablename__ = "interests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name_ko: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str] = mapped_column(String(40), nullable=False)
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1000, server_default=text("1000"), nullable=False
    )
    aliases: Mapped[list["InterestAlias"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class InterestAlias(Base):
    __tablename__ = "interest_aliases"
    alias: Mapped[str] = mapped_column(String(80), primary_key=True)
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), nullable=False
    )


class UserInterest(Base):
    __tablename__ = "user_interests"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    interest: Mapped[Interest] = relationship(lazy="joined")


class InterestRepository(InterestRepositoryPort):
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
                terms = list(
                    dict.fromkeys(
                        [form.id, form.name_ko.casefold(), form.name_en.casefold(), *form.aliases]
                    )
                )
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
                    if field in form.model_fields_set:
                        setattr(item, field, getattr(form, field))
                terms = list(
                    dict.fromkeys(
                        [
                            *(
                                [item.name_ko.casefold()]
                                if "name_ko" in form.model_fields_set
                                else []
                            ),
                            *(
                                [item.name_en.casefold()]
                                if "name_en" in form.model_fields_set
                                else []
                            ),
                            *(
                                form.aliases
                                if form.aliases is not None
                                else [alias.alias for alias in item.aliases]
                            ),
                        ]
                    )
                )
                existing = {alias.alias: alias for alias in item.aliases}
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
