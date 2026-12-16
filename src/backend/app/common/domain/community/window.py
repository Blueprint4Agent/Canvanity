"""One inclusive UTC window for reporting and retention."""

from datetime import UTC, date, datetime, timedelta

from app.common.domain.community.canvas_limits import CANVAS_VIEW_WINDOW_DAYS


def view_window_start(at: datetime) -> date:
    return at.astimezone(UTC).date() - timedelta(days=CANVAS_VIEW_WINDOW_DAYS - 1)
