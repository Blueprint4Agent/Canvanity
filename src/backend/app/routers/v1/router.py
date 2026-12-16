"""Compose URL groups before mounting the versioned API."""

from fastapi import APIRouter

from app.routers.v1 import (
    api_keys,
    asset,
    board_media,
    events,
    inbox,
    inquiries,
    interest,
    shelf,
    tag,
)
from app.routers.v1.admin import demo, status
from app.routers.v1.auth import admin, login, me, oauth, recovery, session, signup
from app.routers.v1.billing import account, catalog, invoices, portal, subscription, webhook
from app.routers.v1.board import (
    boards,
    grades,
    layout,
    members,
    membership,
    subscription as board_subscription,
)
from app.routers.v1.canvas import (
    comments,
    documents,
    drafts,
    feed,
    lifecycle,
    likes,
    publication,
    stats,
)

auth_router = APIRouter(prefix="/auth", tags=["Auth"])
auth_router.include_router(signup.router)
auth_router.include_router(login.router)
auth_router.include_router(oauth.router)
auth_router.include_router(session.router)
auth_router.include_router(me.router)
auth_router.include_router(admin.router)
auth_router.include_router(recovery.router)

admin_router = APIRouter(prefix="/admin", tags=["Admin"])
admin_router.include_router(status.router)
admin_router.include_router(demo.router)

billing_router = APIRouter(prefix="/billing", tags=["Billing"])
billing_router.include_router(webhook.router)
billing_router.include_router(account.router)
billing_router.include_router(subscription.router)
billing_router.include_router(catalog.router)
billing_router.include_router(invoices.router)
billing_router.include_router(portal.router)

board_router = APIRouter(tags=["Boards"])
# 목록과 개설은 빈 상대 경로를 쓰므로 include_router에서 접두사를 지정한다.
for board_routes in (board_subscription, boards, membership, grades, members, layout):
    board_router.include_router(board_routes.router, prefix="/boards")

canvas_router = APIRouter(tags=["Canvases"])
canvas_router.include_router(stats.router)
canvas_router.include_router(comments.router)
canvas_router.include_router(likes.router)
canvas_router.include_router(feed.router)
canvas_router.include_router(drafts.router)
canvas_router.include_router(documents.router)
canvas_router.include_router(publication.router)
canvas_router.include_router(lifecycle.router)
canvas_router.include_router(documents.document_router)

router = APIRouter()
router.include_router(inbox.router, prefix="/inbox", tags=["Inbox"])
router.include_router(inquiries.router, prefix="/inquiries", tags=["Inquiries"])
router.include_router(admin_router)
router.include_router(auth_router)
router.include_router(api_keys.router, prefix="/api-keys", tags=["API Keys"])
router.include_router(billing_router)
router.include_router(events.router, prefix="/events", tags=["Events"])
router.include_router(board_router)
router.include_router(interest.router, prefix="/interests", tags=["Interests"])
router.include_router(shelf.router, tags=["Shelves"])
router.include_router(canvas_router)
router.include_router(asset.router, tags=["Assets"])
router.include_router(board_media.router, tags=["Boards"])
router.include_router(tag.router, prefix="/tags", tags=["Tags"])
