import unicodedata

MAX_CANVAS_TAGS = 10


def normalize_tag_name(value: str, *, allow_empty: bool = False) -> tuple[str, str]:
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("Tag names must contain valid UTF-8.") from error
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
        raise ValueError("Tag names cannot contain control or format characters.")
    name = unicodedata.normalize("NFC", value).strip()
    key = unicodedata.normalize("NFC", name.casefold())
    if (not name and not allow_empty) or len(name) > 40 or len(key) > 80:
        raise ValueError("Tag names must contain 1-40 characters and a normalized key up to 80.")
    return name, key
