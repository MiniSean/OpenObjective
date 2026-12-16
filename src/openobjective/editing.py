"""Edits objectives in a YAML document without disturbing the rest of it.

ruamel.yaml attaches a comment to whatever comes before it. Removing or moving an
objective through its data would therefore take along the comment of the next one.
That is why edits are made on the lines of the text. Every edit is also made on a
plain copy of the data; the two must agree, or the edit is refused.

A comment belongs to an objective when it stands directly above it, or is indented
deeper than its dash.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import YAMLError
from ruamel.yaml.scalarstring import LiteralScalarString

from .models import Hours, Objective
from .yaml_text import format_yaml, list_offset, parse_yaml

Node = dict[str, Any]

_UNSAFE = "This cannot be changed safely because of the layout; edit the file by hand"


class EditError(Exception):
    """The requested change is not possible."""


@dataclass(frozen=True)
class _Place:
    """Where an objective is in the tree."""

    node: Node
    parent: Node
    """The objective above it, or the document for a root objective."""
    key: str
    """Key of the parent that lists it: `objectives` or `children`."""
    index: int


class DocumentEditor:
    """Edits a validated objectives document. Read the result from `data`."""

    def __init__(self, data: CommentedMap) -> None:
        data.setdefault("objectives", None)
        self._lines: list[str] = []
        self._offset = list_offset(data)
        self._expected: Node = _plain(data)
        _use_block_style(data)
        self._commit(format_yaml(data, self._offset))

    def add(self, fields: Node, parent_id: str) -> None:
        """Add an objective as last child of a parent, or as last root if ''."""
        text = format_yaml(_styled(fields), self._offset)
        lines = ["  " + line if line else line for line in _split(text)]
        lines[0] = "- " + lines[0][2:]
        self._insert(lines, fields, parent_id)

    def remove(self, objective_id: str) -> None:
        """Remove an objective with everything below it."""
        self._cut(objective_id)

    def move(self, objective_id: str, parent_id: str) -> None:
        """Move an objective to the end of another parent, or of the roots if ''."""
        node = _find(self._expected, objective_id).node
        self._insert(self._cut(objective_id), node, parent_id)

    def set_field(self, objective_id: str, field: str, value: object) -> None:
        order = list(Objective.__pydantic_fields__)
        self._set(lambda data: _find(data, objective_id).node, field, value, order)

    def set_hours(self, objective_id: str, field: str, value: float) -> None:
        if not _find(self.data, objective_id).node.get("hours"):
            self.set_field(objective_id, "hours", {field: value})
            return
        order = list(Hours.__pydantic_fields__)
        self._set(
            lambda data: _find(data, objective_id).node["hours"], field, value, order
        )

    def remove_field(self, objective_id: str, field: str) -> None:
        """Remove a field if it is there."""
        node = _find(self.data, objective_id).node
        if field not in node:
            return
        del _find(self._expected, objective_id).node[field]
        start, column = _position(node, field)
        end = self._end(start, column, of_key=True)
        # If the field shares its line with the dash, the next field takes it over.
        before_field = self._lines[start][:column]
        del self._lines[start:end]
        if before_field.strip():
            first = next(n for n in range(start, len(self._lines)) if self._is_data(n))
            self._lines[first] = before_field + self._lines[first][column:]
        self._commit()

    def _set(
        self,
        locate: Callable[[Node], Node],
        key: str,
        value: object,
        order: list[str],
    ) -> None:
        """Set a key of the mapping found by `locate`, in its place in `order`."""
        node = locate(self.data)
        locate(self._expected)[key] = value

        is_flow = isinstance(node, CommentedMap) and bool(node.fa.flow_style())
        if is_flow or (key in node and _on_one_line(node[key]) and _on_one_line(value)):
            node[key] = value  # Also keeps a comment behind the value.
            self._commit(format_yaml(self.data, self._offset))
            return

        _, column = _position(node, next(iter(node)))
        new = _split(format_yaml(_styled({key: value}), self._offset))
        new = [" " * column + line if line else line for line in new]
        if key in node:
            start, _ = _position(node, key)
            end = self._end(start, column, of_key=True)
            new[0] = self._lines[start][:column] + new[0][column:]
        else:
            earlier = [name for name in order[: order.index(key)] if name in node]
            previous = earlier[-1] if earlier else list(node)[-1]
            start = end = self._end(_position(node, previous)[0], column, of_key=True)
        self._lines[start:end] = new
        self._commit()

    def _cut(self, objective_id: str) -> list[str]:
        """Take an objective out, returning its lines without indentation."""
        place = _find(self.data, objective_id)
        start, column = _position(place.node, next(iter(place.node)))
        column -= 2
        if self._lines[start][column : column + 2] != "- ":
            raise EditError(f"The layout of {objective_id} is not supported")
        end = self._end(start, column, of_key=False)
        while start and self._is_comment(start - 1, column):
            start -= 1

        cut = [_without_indentation(line, column) for line in self._lines[start:end]]
        # Leave one blank line, not two, where the objective was. Leave none if the
        # next one now comes right below the key of the list.
        has_next = len(place.parent[place.key]) > place.index + 1
        if place.index == 0 and has_next and self._lines[start - 1].strip():
            while not self._lines[end].strip():
                end += 1
        while not self._lines[start - 1].strip():
            if end < len(self._lines) and self._lines[end].strip():
                break
            start -= 1
        del self._lines[start:end]

        expected = _find(self._expected, objective_id)
        siblings = expected.parent[expected.key]
        del siblings[expected.index]
        if not siblings:
            expected.parent[expected.key] = None
        self._commit()
        if not siblings and expected.key == "children":
            self.remove_field(expected.parent["id"], "children")
        return cut

    def _insert(self, lines: list[str], fields: Node, parent_id: str) -> None:
        """Insert the unindented lines of an objective below a parent."""
        key = "children" if parent_id else "objectives"
        parent = _find(self.data, parent_id).node if parent_id else self.data
        expected = (
            _find(self._expected, parent_id).node if parent_id else self._expected
        )
        siblings = parent.get(key)

        if siblings:
            last = siblings[-1]
            start, column = _position(last, next(iter(last)))
            column -= 2
            at = self._end(start, column, of_key=False)
            while self._is_comment(start - 1, column):
                start -= 1
            if not self._lines[start - 1].strip():
                lines = ["", *lines]  # Siblings are set apart by blank lines.
        elif key in parent:
            line, key_column = _position(parent, key)
            column = key_column + self._offset
            self._lines[line] = self._lines[line].replace("[]", "", 1).rstrip()
            at = line + 1
        else:
            line, key_column = _position(parent, next(iter(parent)))
            column = key_column + self._offset
            at = self._end(line, key_column - 2, of_key=False)
            self._lines.insert(at, " " * key_column + f"{key}:")
            at += 1

        self._lines[at:at] = [" " * column + line if line else line for line in lines]
        expected[key] = [*(expected.get(key) or []), fields]
        self._commit()

    def _end(self, start: int, column: int, *, of_key: bool) -> int:
        """First line after the part that starts at a line with this indentation."""
        end = start + 1
        passed_comment = False  # One that may belong to what follows instead.
        for number in range(start + 1, len(self._lines)):
            line = self._lines[number]
            text = line.lstrip(" ")
            if not text.strip():
                continue
            indentation = len(line) - len(text)
            # A list may have its dashes right below the first letter of its key.
            is_own_list = of_key and indentation == column and text[:2] in ("-", "- ")
            is_comment = text.startswith("#")
            if indentation > column or is_own_list:
                if not (is_comment and passed_comment):
                    end = number + 1
                    passed_comment = False
            elif is_comment:
                passed_comment = True
            else:
                break
        return end

    def _is_comment(self, number: int, column: int) -> bool:
        """True for a comment line that is not indented deeper than the column."""
        line = self._lines[number]
        text = line.lstrip(" ")
        return text.startswith("#") and len(line) - len(text) <= column

    def _is_data(self, number: int) -> bool:
        text = self._lines[number].strip()
        return bool(text) and not text.startswith("#")

    def _commit(self, text: str = "") -> None:
        """Read the edited text back and check it against the expected data."""
        text = text or "".join(line + "\n" for line in self._lines)
        try:
            data = parse_yaml(text)
        except YAMLError as error:
            raise EditError(_UNSAFE) from error
        if not isinstance(data, CommentedMap) or _plain(data) != self._expected:
            raise EditError(_UNSAFE)
        self.data = data
        self._lines = _split(text)


def _find(data: Node, objective_id: str) -> _Place:
    pending: list[tuple[Node, str]] = [(data, "objectives")]
    while pending:
        parent, key = pending.pop()
        for index, node in enumerate(parent.get(key) or []):
            if node["id"] == objective_id:
                return _Place(node, parent, key, index)
            pending.append((node, "children"))
    raise EditError(f"There is no objective '{objective_id}'")


def _position(node: Node, key: str) -> tuple[int, int]:
    """Line and column of a key, counted from 0."""
    assert isinstance(node, CommentedMap)
    position = (node.lc.data or {}).get(key)
    if not position:
        raise EditError(f"The layout of '{key}' is not supported")
    return position[0], position[1]


def _on_one_line(value: object) -> bool:
    if isinstance(value, str):
        return "\n" not in value and not hasattr(value, "comment")
    return value is None or isinstance(value, (bool, int, float))


def _without_indentation(line: str, column: int) -> str:
    """Remove the indentation up to a column. A comment may have less than that."""
    return line.lstrip(" ") if line[:column].strip() else line[column:]


def _split(text: str) -> list[str]:
    return text.removesuffix("\n").split("\n")


def _plain(value: Any) -> Any:
    """Copy data without comments and layout."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def _styled(fields: Mapping[str, Any]) -> CommentedMap:
    """Copy data for writing, with texts of several lines as block text."""

    def style(value: Any) -> Any:
        if isinstance(value, Mapping):
            return _styled(value)
        if isinstance(value, list):
            return [style(item) for item in value]
        if isinstance(value, str) and "\n" in value:
            return LiteralScalarString(value)
        return value

    return CommentedMap({key: style(value) for key, value in fields.items()})


def _use_block_style(node: CommentedMap) -> None:
    """Give every objective lines of its own, also if written as {...} or [...]."""
    node.fa.set_block_style()
    for key in ("objectives", "children"):
        children = node.get(key)
        if isinstance(children, CommentedSeq) and children:
            children.fa.set_block_style()
            for child in children:
                _use_block_style(child)
