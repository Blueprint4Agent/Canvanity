"""보드와 셸프 입력에 공통으로 적용하는 문자열 및 가입 정책 규칙."""

import re
from collections.abc import Sequence

MAX_BOARD_USER_ID = 2**31 - 1
MAX_BOARD_GRADES = 20
MAX_BOARD_SHELVES = 100
SHELF_FIELDS = ("name", "slug", "description", "icon", "purpose", "classification", "is_visible")
BOARD_SETTING_FIELDS = (
    "name",
    "description",
    "rules",
    "interest_ids",
    "visibility",
    "join_policy",
    "status",
)
MAX_GRADE_RANK = 2**31 - 1
MAX_BOARD_NAME_LENGTH = 80
MAX_GRADE_NAME_LENGTH = 30
MIN_SLUG_LENGTH = 3
MAX_SLUG_LENGTH = 64
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
RESERVED_BOARD_SLUGS = frozenset({"new", "settings", "admin", "by-slug"})
MAX_INTEREST_ID_LENGTH = 40
MAX_BOARD_INTERESTS = 3
MAX_DESCRIPTION_LENGTH = 2000
MAX_RULES_LENGTH = 10000
MAX_SHELF_ICON_LENGTH = 40


def normalize_text(value: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected text.")
    normalized = value.strip()
    if len(normalized) > max_length:
        raise ValueError("Text is too long.")
    return normalized


def normalize_name(value: str, max_length: int) -> str:
    normalized = normalize_text(value, max_length)
    if not normalized:
        raise ValueError("Expected non-empty text.")
    return normalized


def normalize_slug(value: str, *, board: bool) -> str:
    normalized = normalize_text(value, MAX_SLUG_LENGTH)
    if len(normalized) < MIN_SLUG_LENGTH or not re.fullmatch(SLUG_PATTERN, normalized):
        raise ValueError("Invalid address.")
    if board and normalized in RESERVED_BOARD_SLUGS:
        raise ValueError("Reserved board address.")
    return normalized


def normalize_interest_ids(value: Sequence[str]) -> list[str]:
    if not isinstance(value, (list, tuple)) or len(value) > MAX_BOARD_INTERESTS:
        raise ValueError("Select distinct official interests.")
    normalized = [normalize_name(item, MAX_INTEREST_ID_LENGTH) for item in value]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Select distinct official interests.")
    return normalized


def validate_join_policy(visibility: str, join_policy: str) -> None:
    if visibility not in ("private", "public") or join_policy not in ("invite", "open"):
        raise ValueError("Invalid board visibility or join policy.")
    if visibility == "private" and join_policy != "invite":
        raise ValueError("Private boards require invite membership.")
