"""Gives every objective an id.

An id points at one objective, and keeps doing so when its title or place in the
tree changes. That is its only purpose, so it has no meaning of its own: nothing
may be read from it. Being random, it can be made without knowing about other
objectives, projects, branches or objectives that were removed before.
"""

import secrets
from collections.abc import Iterator
from typing import Any

from ruamel.yaml.comments import CommentedMap

_LETTERS = "abcdefghjkmnpqrstuvwxyz"  # Without i, l and o, which look like digits.
_DIGITS = "23456789"


def new_id() -> str:
    """Make a new id. It starts with a letter, so YAML never reads it as a number."""
    rest = (secrets.choice(_LETTERS + _DIGITS) for _ in range(7))
    return secrets.choice(_LETTERS) + "".join(rest)


def assign_missing_ids(data: object) -> list[str]:
    """Give every objective without an id a new one, and return the new ids.

    Works on the document as read from file, before validation, and changes it in
    place. Anything malformed is left for validation to report.
    """
    assigned: list[str] = []
    for node in _walk(data):
        if node.get("id") in (None, ""):
            assigned.append(new_id())
            if isinstance(node, CommentedMap) and "id" not in node:
                node.insert(0, "id", assigned[-1])  # People look for it first.
            else:
                node["id"] = assigned[-1]
    return assigned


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
