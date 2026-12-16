from datetime import UTC, datetime

from app.common.domain.community.board_policy import BoardAction

BOARD_STAFF_ROLES = frozenset({"owner", "admin", "moderator"})


SHELF_AUDIT_ACTIONS = frozenset(
    {"shelf_created", "shelf_updated", "shelves_reordered", "shelf_deleted"}
)


GRADE_AUDIT_ACTIONS = frozenset(
    {"grade_created", "grade_updated", "grades_reordered", "grade_deleted"}
)


ACTIONS: tuple[BoardAction, ...] = ("read_canvas", "create_canvas", "create_comment", "react")


def utc_now() -> datetime:
    return datetime.now(UTC)
