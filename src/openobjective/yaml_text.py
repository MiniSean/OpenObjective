"""Converts between YAML text and data, keeping comments and layout."""

import io
import re

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

# ruamel.yaml drops a '---' line and every comment above it. Such a line is turned
# into this comment while the document is in memory.
_START_MARKER = re.compile(r"\A((?:[ \t]*(?:#.*)?\n)*)---(?=[ \t]*(?:#.*)?(?:\n|\Z))")
_START_COMMENT = "#openobjective:document-start"


def parse_yaml(text: str) -> object:
    """Parse YAML. Raises YAMLError if it is invalid."""
    data: object = _yaml().load(_START_MARKER.sub(rf"\1{_START_COMMENT}", text))
    return data


def format_yaml(data: CommentedMap, offset: int) -> str:
    """Write YAML, with the given number of spaces before the dashes of lists."""
    yaml = _yaml()
    yaml.indent(mapping=2, sequence=offset + 2, offset=offset)
    stream = io.StringIO()
    yaml.dump(data, stream)
    return stream.getvalue().replace(_START_COMMENT, "---", 1)


def list_offset(data: CommentedMap) -> int:
    """Spaces before the dashes of the root list, to keep the style of the file."""
    objectives = data.get("objectives")
    if not isinstance(objectives, CommentedSeq) or not objectives:
        return 2
    if objectives.fa.flow_style():
        return 2
    column = objectives.lc.col
    return column if isinstance(column, int) else 2


def _yaml() -> YAML:
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 1_000_000  # Never wrap long lines.
    return yaml
