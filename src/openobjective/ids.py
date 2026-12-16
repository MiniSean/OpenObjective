"""Assigns ids to objectives, so that users never have to."""

import re
from collections.abc import Iterator
from typing import Any

from ruamel.yaml.comments import CommentedMap


def assign_ids(data: object, id_prefix: str) -> list[str]:
    """Give every objective without an id the next free one, in document order.

    Works on the document as read from file, before validation, and changes it in
    place. Anything malformed is left for validation to report. Returns the new ids.
    """
    number = _highest_number(data, id_prefix)
    assigned: list[str] = []
    for node in _walk(data):
        if node.get("id") in (None, ""):
            number += 1
            new_id = f"{id_prefix}-{number}"
            if isinstance(node, CommentedMap) and "id" not in node:
                node.insert(0, "id", new_id)  # First field, where people look for it.
            else:
                node["id"] = new_id
            assigned.append(new_id)
    return assigned


def next_id(data: object, id_prefix: str) -> str:
    """The id for the next new objective."""
    return f"{id_prefix}-{_highest_number(data, id_prefix) + 1}"


def _highest_number(data: object, id_prefix: str) -> int:
    pattern = re.compile(rf"{re.escape(id_prefix)}-([1-9][0-9]*)")
    matches = (pattern.fullmatch(str(node.get("id"))) for node in _walk(data))
    return max((int(match[1]) for match in matches if match), default=0)


def _walk(data: object) -> Iterator[dict[Any, Any]]:
    pending = _children(data, "objectives")
    seen: set[int] = set()
    while pending:
        node = pending.pop()
        # YAML aliases can make an objective contain itself.
        if id(node) not in seen:
            seen.add(id(node))
            yield node
            pending += _children(node, "children")


def _children(node: object, key: str) -> list[dict[Any, Any]]:
    """The objectives listed under a key, last one first."""
    children = node.get(key) if isinstance(node, dict) else None
    if not isinstance(children, list):
        return []
    return [child for child in reversed(children) if isinstance(child, dict)]
