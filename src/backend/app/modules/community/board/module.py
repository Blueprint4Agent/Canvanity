"""Board application policies and orchestration; persistence belongs to the model Repository."""

import base64
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from app.common.community_errors import AuthErrorCode, BoardErrorCode
from app.common.domain.community.board_fields import (
    MAX_DESCRIPTION_LENGTH,
    normalize_text,
    validate_join_policy,
)
from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.modules.community.board.interface import (
    BoardCoverData,
    BoardDeleteCommand,
    BoardHomeResult,
    BoardIntroData,
    BoardOwnershipTransferCommand,
    BoardOwnershipTransferResult,
    BoardPageResult,
    BoardSummary,
    BoardUpdateResult,
    CanvasCollectionData,
    ShelfNavigationData,
)
from app.modules.community.common.domain.board_permission import BoardPermissionPolicy
from app.modules.community.common.domain.entity import Board
from app.modules.community.common.exceptions import AuthException, BoardException
from app.modules.community.common.interface import (
    BoardCreateCommand,
    BoardMediaSummary,
    BoardSettingsPatchCommand,
    GradeSummary,
    MembershipSummary,
    ShelfSummary,
)
from app.modules.community.common.repository.board import BoardRepository

from .domain.interest_selection import InterestSelection
from .domain.name import BoardName
from .domain.slug import BoardSlug
from .interface import BoardModule


class BoardModuleImpl(BoardModule):
    def __init__(
        self,
        permissions: BoardPermissionPolicy,
        repository: BoardRepository,
    ):
        self.permissions = permissions
        self.repository = repository

    async def create(self, user_id: int, form: BoardCreateCommand) -> BoardSummary:
        try:
            validate_join_policy(form.visibility, form.join_policy)
            description = normalize_text(form.description, MAX_DESCRIPTION_LENGTH)
        except ValueError as error:
            raise BoardException(BoardErrorCode.INVALID_SETTINGS) from error
        form = replace(
            form,
            description=description,
            name=BoardName(form.name).value,
            slug=BoardSlug(form.slug).value,
            interest_ids=list(InterestSelection(form.interest_ids).value),
        )
        async with self.repository.transaction(create_slug=form.slug) as tx:
            if not await tx.lock_creator(user_id):
                raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
            if await tx.owned_count(user_id) >= 20:
                raise BoardException(BoardErrorCode.LIMIT_REACHED)
            if await tx.slug_exists(form.slug):
                raise BoardException(BoardErrorCode.SLUG_TAKEN)
            by_slug = await tx.active_interests(form.interest_ids)
            if len(by_slug) != len(form.interest_ids):
                raise BoardException(BoardErrorCode.INVALID_INTEREST)
            board = await tx.create_board(user_id, form)
            await tx.initialize(board, user_id, [by_slug[key].id for key in form.interest_ids])
            result = self._summary(board, form.interest_ids)
        return result

    async def update(
        self, user_id: int, board_id: UUID, form: BoardSettingsPatchCommand
    ) -> BoardUpdateResult:
        form = replace(
            form,
            name=BoardName(form.name).value if form.name is not None else None,
            interest_ids=list(InterestSelection(form.interest_ids).value)
            if form.interest_ids is not None
            else None,
        )
        async with self.repository.transaction() as tx:
            board = await tx.locked_board(board_id)
            if board is None:
                raise BoardException(BoardErrorCode.NOT_FOUND)
            actor = await tx.member(board_id, user_id)
            self.permissions.check_settings_change(board, actor, form)
            if board.revision != form.expected_revision:
                raise BoardException(BoardErrorCode.CONFLICT, {"current_revision": board.revision})
            visibility = form.visibility if form.visibility is not None else board.visibility
            join_policy = form.join_policy if form.join_policy is not None else board.join_policy
            try:
                validate_join_policy(visibility, join_policy)
            except ValueError as error:
                raise BoardException(BoardErrorCode.INVALID_SETTINGS) from error
            # Switching to private requires a deliberate invitation policy in this update.
            if (
                board.visibility == "public"
                and visibility == "private"
                and form.join_policy is None
            ):
                raise BoardException(BoardErrorCode.INVALID_SETTINGS)
            interests = None
            if form.interest_ids is not None:
                by_slug = await tx.active_interests(form.interest_ids)
                if len(by_slug) != len(form.interest_ids):
                    raise BoardException(BoardErrorCode.INVALID_INTEREST)
                interests = [by_slug[slug] for slug in form.interest_ids]
            slugs = await tx.update_settings(board, user_id, form, interests)
            result = BoardUpdateResult(
                board=self._summary(board, slugs, (await tx.media_batch([board.id]))[board.id]),
                rules=board.rules,
                board_revision=board.revision,
            )
        return result

    @staticmethod
    def _summary(
        board: Board, interests: list[str], media: dict[str, BoardMediaSummary] | None = None
    ) -> BoardSummary:
        media = media or {}
        created = board.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        return BoardSummary(
            id=board.id,
            owner_id=board.owner_id,
            slug=board.slug,
            name=board.name,
            description=board.description,
            visibility=board.visibility,
            join_policy=board.join_policy,
            status=board.status,
            revision=board.revision,
            interest_ids=interests,
            created_at=created,
            avatar_asset_id=media["avatar"].id if "avatar" in media else None,
            cover_asset_id=media["cover"].id if "cover" in media else None,
            avatar=media.get("avatar"),
            cover=media.get("cover"),
        )

    async def list(
        self,
        user_id: int | None,
        *,
        limit: int,
        cursor: str | None,
        q: str,
        interest_id: str | None,
        mine: bool,
    ) -> BoardPageResult:
        if mine and user_id is None:
            raise AuthException(code=AuthErrorCode.INVALID_TOKEN)
        fingerprint = hashlib.sha256(
            json.dumps([q, interest_id, mine], ensure_ascii=False).encode()
        ).hexdigest()
        before = None
        if cursor:
            try:
                decoded = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
                created = datetime.fromisoformat(decoded["created_at"])
                last_id = UUID(decoded["id"])
                if (
                    created.tzinfo is None
                    or decoded["filter"] != fingerprint
                    or decoded["version"] != 1
                ):
                    raise ValueError("Cursor does not match the query.")
                before = (created, last_id)
            except (ValueError, KeyError, TypeError, UnicodeError):
                raise BoardException(BoardErrorCode.INVALID_CURSOR) from None
        boards, interests, media, account_active = await self.repository.list_visible(
            user_id, limit=limit, q=q, interest_id=interest_id, mine=mine, before=before
        )
        if not account_active:
            raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
        items = [
            self._summary(board, interests[board.id], media[board.id]) for board in boards[:limit]
        ]
        next_cursor = None
        if len(boards) > limit:
            last = items[-1]
            next_cursor = (
                base64.urlsafe_b64encode(
                    json.dumps(
                        {
                            "version": 1,
                            "created_at": last.created_at.isoformat(),
                            "id": str(last.id),
                            "filter": fingerprint,
                        }
                    ).encode()
                )
                .decode()
                .rstrip("=")
            )
        return BoardPageResult(items=items, next_cursor=next_cursor)

    async def home(
        self, user_id: int | None, *, board_id: UUID | None = None, slug: str | None = None
    ) -> BoardHomeResult:
        data = await self.repository.home_data(user_id, board_id=board_id, slug=slug)
        if data is None:
            raise BoardException(BoardErrorCode.NOT_FOUND)
        if not data.account_active:
            raise AuthException(code=AuthErrorCode.USER_NOT_FOUND)
        board, member = data.board, data.member
        self.permissions.check_read(board, member)
        by_id = {grade.id: grade for grade in data.grades}
        shelves = []
        readable_shelves = set()
        for shelf in data.shelves:
            capabilities = self.permissions.shelf_capabilities(
                board, member, shelf.id, by_id, data.policies, data.overrides
            )
            if capabilities["read_canvas"]:
                readable_shelves.add(shelf.id)
            if capabilities["read_canvas"] and shelf.is_visible:
                shelves.append(
                    ShelfSummary(
                        id=shelf.id,
                        slug=shelf.slug,
                        name=shelf.name,
                        description=shelf.description,
                        icon=shelf.icon,
                        purpose=shelf.purpose,
                        classification=shelf.classification,
                        sort_order=shelf.sort_order,
                        is_default=shelf.is_default,
                        capabilities=capabilities,
                    )
                )
        if data.layout is None:
            raise BoardException(BoardErrorCode.UNAVAILABLE)
        document = data.layout.document
        widgets, widget_data = [], []
        summary = self._summary(board, data.interests, data.media)
        for widget in document.widgets:
            if widget.type == "canvas_collection":
                source = widget.source
                # Missing/deleted and unreadable sources both disappear, including custom IDs.
                if source.shelf_id is not None and source.shelf_id not in readable_shelves:
                    continue
                widget_data.append(
                    CanvasCollectionData(
                        id=widget.id,
                        items=data.collections.get(source.shelf_id, [])[: source.limit],
                    )
                )
            elif widget.type == "board_intro":
                widget_data.append(BoardIntroData(id=widget.id, board=summary, rules=board.rules))
            elif widget.type == "board_cover":
                widget_data.append(BoardCoverData(id=widget.id, media=summary.cover))
            else:
                widget_data.append(ShelfNavigationData(id=widget.id, shelves=shelves))
            widgets.append(widget)
        membership = (
            MembershipSummary(
                role=member.role,
                status=member.status,
                grade_id=member.grade_id,
                grade_name=by_id[member.grade_id].name,
            )
            if member
            else None
        )
        return BoardHomeResult(
            board=summary,
            rules=board.rules,
            membership=membership,
            grades=[
                GradeSummary(id=g.id, name=g.name, rank=g.rank, is_default=g.is_default)
                for g in data.grades
            ],
            shelves=shelves,
            layout=BoardLayoutDocument(schema_version=1, widgets=widgets),
            layout_revision=data.layout.revision,
            widget_data=widget_data,
            can_manage_media=self.permissions.can_manage_structure(board, member, write=True),
        )

    async def transfer_ownership(
        self, user_id: int, board_id: UUID, form: BoardOwnershipTransferCommand
    ) -> BoardOwnershipTransferResult:
        async with self.repository.transaction() as tx:
            board = await tx.locked_board(board_id)
            if board is None:
                raise BoardException(BoardErrorCode.NOT_FOUND)
            owner = await tx.member(board_id, user_id)
            self.permissions.check_owner_action(board, owner)
            if board.revision != form.expected_revision:
                raise BoardException(BoardErrorCode.CONFLICT, {"current_revision": board.revision})
            target = await tx.member(board_id, form.target_user_id)
            if (
                target is None
                or target.user_id == user_id
                or target.status != "active"
                or target.role == "owner"
            ):
                raise BoardException(BoardErrorCode.INVALID_OWNERSHIP_TARGET)
            if not await tx.lock_active_user(target.user_id):
                raise BoardException(BoardErrorCode.INVALID_OWNERSHIP_TARGET)
            await tx.transfer_ownership(board, owner, target, form.reason)
            result = BoardOwnershipTransferResult(
                board_id=board_id,
                previous_owner_id=user_id,
                owner_id=target.user_id,
                board_revision=board.revision,
            )
        return result

    async def delete_board(self, user_id: int, board_id: UUID, form: BoardDeleteCommand) -> None:
        async with self.repository.transaction(deleting=True) as tx:
            board = await tx.locked_board(board_id)
            if board is None:
                raise BoardException(BoardErrorCode.NOT_FOUND)
            member = await tx.member(board_id, user_id)
            self.permissions.check_owner_action(board, member)
            if board.revision != form.expected_revision:
                raise BoardException(BoardErrorCode.CONFLICT, {"current_revision": board.revision})
            if board.slug != form.confirm_slug:
                raise BoardException(BoardErrorCode.DELETE_CONFIRMATION)
            if board.status != "archived" and (
                await tx.member_count(board_id) != 1 or await tx.canvas_count(board_id)
            ):
                raise BoardException(BoardErrorCode.NOT_EMPTY)
            await tx.delete_board(board)
