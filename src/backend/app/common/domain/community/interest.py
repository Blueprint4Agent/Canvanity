MAX_INTEREST_NAME_LENGTH = 40
MAX_INTEREST_ALIASES = 20
MAX_INTEREST_ALIAS_LENGTH = 80
MAX_INTEREST_SORT_ORDER = 10000


def strip_name(value: str) -> str:
    if not isinstance(value, str) or len(value) > MAX_INTEREST_NAME_LENGTH:
        raise ValueError("Name must contain 1-40 characters.")
    if not value.strip():
        raise ValueError("Name cannot be blank.")
    return value.strip()


def normalize_aliases(values: list[str]) -> list[str]:
    if not isinstance(values, list) or len(values) > MAX_INTEREST_ALIASES:
        raise ValueError("Provide up to 20 aliases.")
    aliases = []
    for item in values:
        if not isinstance(item, str) or len(item) > MAX_INTEREST_ALIAS_LENGTH:
            raise ValueError("Aliases must contain 1-80 characters.")
        alias = item.strip().casefold()
        if not alias or len(alias) > MAX_INTEREST_ALIAS_LENGTH:
            raise ValueError("Aliases must contain 1-80 characters.")
        aliases.append(alias)
    return list(dict.fromkeys(aliases))
