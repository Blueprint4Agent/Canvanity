"""Require matching snapshots. Additive changes only affect test selection."""

import json
from pathlib import Path
import sys

METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def same_json(left, right):
    # Python equality conflates True with 1; JSON contract identity must not.
    try:
        return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
            right, sort_keys=True, allow_nan=False
        )
    except (TypeError, ValueError):
        return False


def additive_contract(consumer, provider):
    """Allow new operations/components, never infer compatibility of changed schemas."""
    if not isinstance(consumer, dict) or not isinstance(provider, dict):
        return False
    if not same_json(
        {k: v for k, v in consumer.items() if k not in {"paths", "components"}},
        {k: v for k, v in provider.items() if k not in {"paths", "components"}},
    ):
        return False
    old_paths, new_paths = consumer.get("paths", {}), provider.get("paths", {})
    if not isinstance(old_paths, dict) or not isinstance(new_paths, dict):
        return False
    for path, item in old_paths.items():
        actual = new_paths.get(path)
        if not isinstance(item, dict) or not isinstance(actual, dict):
            return False
        if any(
            key not in actual or not same_json(actual[key], value)
            for key, value in item.items()
        ):
            return False
        if set(actual) - set(item) - METHODS:
            return (
                False  # New inherited parameters/servers could affect old operations.
            )
    old_components = consumer.get("components", {})
    new_components = provider.get("components", {})
    if not isinstance(old_components, dict) or not isinstance(new_components, dict):
        return False
    for group, entries in old_components.items():
        actual = new_components.get(group)
        if not isinstance(entries, dict) or not isinstance(actual, dict):
            return False
        if any(
            key not in actual or not same_json(actual[key], value)
            for key, value in entries.items()
        ):
            return False
    return True


def check_contract(provider, consumer, source):
    if not isinstance(provider, dict) or not same_json(provider, consumer):
        raise ValueError("제공자와 소비자 OpenAPI가 다릅니다. make contract-sync를 실행하세요.")
    info = provider.get("info")
    if not isinstance(info, dict) or not info.get("version"):
        raise ValueError("제공자 계약의 info.version이 없습니다.")
    if not isinstance(source, dict) or (
        source.get("path") != "src/contracts/openapi.json"
        or source.get("ref") != "same-commit"
        or source.get("apiVersion") != info["version"]
    ):
        raise ValueError("소비자 계약의 source.json이 오래되었습니다. make contract-sync를 실행하세요.")


def main():
    provider, consumer, source = (
        json.loads(Path(name).read_text(encoding="utf-8")) for name in sys.argv[1:]
    )
    check_contract(provider, consumer, source)
    print("제공자와 소비자 OpenAPI 및 계약 출처가 일치합니다.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
