import asyncio
from unittest.mock import AsyncMock

import pytest

from app.modules.community.account.exceptions import BoardOwnershipRequired, InterestNotAvailable
from app.modules.community.account.module import CommunityAccountModuleImpl
from app.modules.community.account.repository import CommunityAccountRepository
from app.modules.user.profile.exceptions import InvalidHandle
from app.modules.user.profile.module import ProfileModuleImpl
from app.modules.user.profile.repository import ProfileRepository


@pytest.mark.parametrize(
    ("handle", "expected"), [(" @Ab_가  ", "ab_가"), ("  ", None), (None, None)]
)
def test_profile_normalizes_handle_without_mutating_changes(handle, expected):
    """Scenario: internal callers follow the same normalization as the HTTP form."""
    repository = AsyncMock(spec=ProfileRepository)
    changes = {"handle": handle}

    asyncio.run(ProfileModuleImpl(repository).update_profile(42, changes))

    repository.update_profile.assert_awaited_once_with(42, {"handle": expected})
    assert changes == {"handle": handle}


@pytest.mark.parametrize("value", ["@@handle", "x", "name with spaces", "a" * 25, 12])
def test_invalid_handle_prevents_profile_write(value):
    """Scenario: direct module calls cannot persist a malformed handle."""
    repository = AsyncMock(spec=ProfileRepository)

    with pytest.raises(InvalidHandle):
        asyncio.run(ProfileModuleImpl(repository).update_profile(42, {"handle": value}))

    repository.update_profile.assert_not_awaited()


def test_interest_selection_preserves_order_and_rejects_unavailable_entries():
    """Scenario: the selected order is independent of the catalog order."""
    repository = AsyncMock(spec=CommunityAccountRepository)
    repository.active_interest_ids.return_value = {"coding": 2, "daily": 1}
    module = CommunityAccountModuleImpl(repository)

    asyncio.run(module.replace_interests(42, ["daily", "coding", "daily"]))
    with pytest.raises(InterestNotAvailable):
        asyncio.run(module.replace_interests(42, ["daily", "coding", "disabled"]))

    repository.replace_interests.assert_awaited_once_with(42, [1, 2])


def test_account_owner_must_transfer_or_delete_boards_before_leaving():
    """Scenario: board ownership is checked again on each deletion attempt."""
    repository = AsyncMock(spec=CommunityAccountRepository)
    repository.owns_board.side_effect = [True, False]
    module = CommunityAccountModuleImpl(repository)

    with pytest.raises(BoardOwnershipRequired):
        asyncio.run(module.authorize_deletion(42))
    asyncio.run(module.authorize_deletion(42))

    assert repository.owns_board.await_count == 2
