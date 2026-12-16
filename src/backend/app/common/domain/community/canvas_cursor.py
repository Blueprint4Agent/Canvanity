"""Shared validation for Canvas list and feed cursors after JSON decoding."""

import re
from dataclasses import fields
from datetime import datetime
from uuid import UUID


def cursor_fields(cursor_type: type, data: dict, timestamp: str) -> tuple[datetime, UUID]:
    if not isinstance(data, dict) or data.keys() != {item.name for item in fields(cursor_type)}:
        raise ValueError("Unexpected cursor fields.")
    if type(data["v"]) is not int or data["v"] != 1:
        raise ValueError("Unsupported cursor version.")
    digest = data["filter_hash"]
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Invalid cursor filter hash.")
    value = data[timestamp]
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)", value
    ):
        raise ValueError("Cursor timestamp must be an explicit UTC RFC3339 string.")
    raw_id = data["canvas_id"]
    if not isinstance(raw_id, str):
        raise ValueError("Invalid cursor ID.")
    canvas_id = UUID(raw_id)
    # UUID() strips even misplaced hyphens. Keep the four previously accepted forms.
    normalized = raw_id.removeprefix("urn:uuid:")
    allowed = (
        {str(canvas_id)}
        if normalized != raw_id
        else {str(canvas_id), canvas_id.hex, f"{{{canvas_id}}}"}
    )
    if normalized.lower() not in allowed:
        raise ValueError("Invalid cursor ID.")
    return datetime.fromisoformat(value), canvas_id
