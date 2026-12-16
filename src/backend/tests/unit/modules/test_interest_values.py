"""관심사 등록과 부분 수정은 HTTP를 통하지 않아도 같은 값 규칙을 적용한다."""

import asyncio
from unittest.mock import AsyncMock

import pytest

from app.modules.community.interest.interface import InterestCreateCommand, InterestUpdateCommand
from app.usecases.interest import create_interest, update_interest


def _create(**fields):
    values = {"id": "tech-2", "name_ko": " 기술 ", "name_en": " Tech "}
    return InterestCreateCommand(**(values | fields))


def test_create_normalizes_names_and_deduplicates_without_mutating_the_input():
    aliases = [" Straße ", "STRASSE", "TECH", "기술"]
    form = _create(aliases=aliases)
    assert form.name_ko == "기술" and form.name_en == "Tech"
    assert form.aliases == ["strasse", "tech", "기술"]
    assert form.search_terms() == ["tech-2", "기술", "tech", "strasse"]
    assert aliases[0] == " Straße "
    aliases.clear()
    assert len(form.aliases) == 3


@pytest.mark.parametrize(
    "slug", ["", "a", "A0", "아트", "a_b", "-ab", "ab-", "a--b", " ab", "a" * 41, None]
)
def test_create_rejects_invalid_slug(slug):
    with pytest.raises(ValueError):
        _create(id=slug)


@pytest.mark.parametrize("factory", [_create, InterestUpdateCommand])
@pytest.mark.parametrize(
    "invalid",
    [
        {"name_ko": " "},
        {"name_en": ""},
        {"name_en": " " + "a" * 40},
        {"name_ko": 3},
        {"sort_order": -1},
        {"sort_order": 10001},
        {"sort_order": True},
        {"sort_order": 1.5},
        {"aliases": ["a"] * 21},
        {"aliases": [" "]},
        {"aliases": ["a" * 81]},
        {"aliases": ["ß" * 41]},
        {"aliases": [42]},
        {"aliases": "tech"},
    ],
)
def test_input_rejects_out_of_range_or_malformed_values(factory, invalid):
    with pytest.raises(ValueError):
        factory(**invalid)


def test_input_accepts_limits():
    form = _create(
        id="a" * 40,
        name_ko="한" * 40,
        aliases=["a" * 80] + [str(x) for x in range(19)],
        sort_order=10000,
    )
    assert len(form.aliases) == 20
    assert _create(id="ab", sort_order=0).sort_order == 0


@pytest.mark.parametrize("invalid", [{}, {"active": None}, {"active": 1}, {"active": "false"}])
def test_update_requires_a_non_null_change_and_a_boolean_flag(invalid):
    with pytest.raises(ValueError):
        InterestUpdateCommand(**invalid)


def test_update_preserves_explicit_empty_and_falsy_values():
    form = InterestUpdateCommand(sort_order=0, active=False, aliases=[])
    assert form.sort_order == 0 and form.active is False
    assert form.search_terms(["old"]) == []
    renamed = InterestUpdateCommand(name_en="  New ")
    assert renamed.name_en == "New"
    assert renamed.search_terms(["old"]) == ["new", "old"]
    assert InterestUpdateCommand(aliases=[" One ", "ONE"]).aliases == ["one"]


def test_use_cases_build_normalized_commands_and_keep_explicit_changes():
    module = AsyncMock()
    data = create_interest.Input(
        id="tech-2", name_ko=" 기술 ", name_en=" Tech ", aliases=[" Tech ", "TECH"]
    )
    asyncio.run(create_interest.CreateInterest(module).execute(data))
    command = module.create.await_args.args[0]
    assert (command.id, command.name_ko, command.name_en) == ("tech-2", "기술", "Tech")
    assert command.aliases == ["tech"]
    assert data.aliases == [" Tech ", "TECH"]

    change = update_interest.Input(slug=data.id, active=False, sort_order=0, aliases=[])
    asyncio.run(update_interest.UpdateInterest(module).execute(change))
    slug, patch = module.update.await_args.args
    assert slug == data.id
    assert patch.active is False and patch.sort_order == 0 and patch.aliases == []
    assert patch.name_ko is None and patch.name_en is None
