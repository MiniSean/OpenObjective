"""Finds, loads and saves the YAML documents of a data repository."""

import io
import os
import re
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypeVar

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import MarkedYAMLError, YAMLError

from .ids import assign_ids
from .models import ObjectivesDocument, Project, Settings
from .models.base import Model
from .validation import (
    InvalidDataError,
    Location,
    Problem,
    Severity,
    Validated,
    validate_objectives,
    validate_project,
    validate_settings,
)

T = TypeVar("T", bound=Model)

DATA_FOLDER_VARIABLE = "OPENOBJECTIVE_DATA"

# ruamel.yaml drops a '---' line and every comment above it. Such a line is turned
# into this comment while the document is in memory.
_START_MARKER = re.compile(r"\A((?:[ \t]*(?:#.*)?\n)*)---(?=[ \t]*(?:#.*)?(?:\n|\Z))")
_START_COMMENT = "#openobjective:document-start"


class StorageError(Exception):
    """A folder, project or file cannot be found or safely written."""


@dataclass(frozen=True)
class ObjectivesFile:
    """The objectives of one project, as loaded from its file."""

    project_name: str
    id_prefix: str
    data: CommentedMap
    """The document with its comments and layout. Edit this, then save."""
    document: ObjectivesDocument
    """The same objectives as validated models, for reading."""
    warnings: tuple[Problem, ...]
    assigned_ids: tuple[str, ...] = ()
    """Ids that were missing and have been added to the file by loading it."""


def find_data_folder(option: str, environment: Mapping[str, str]) -> Path:
    """Choose the data folder: the given option, the environment, or here."""
    folder = Path(option or environment.get(DATA_FOLDER_VARIABLE, "") or Path.cwd())
    if not (folder / "projects").is_dir():
        raise StorageError(f"{folder} is not a data folder: it has no 'projects' folder")
    return folder


class DataRepository:
    """Reads and writes the files in a data folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def load_settings(self) -> Settings:
        """Load personal settings. Defaults apply if there is no settings file."""
        path = self.folder / "config" / "settings.yaml"
        if not path.is_file():
            return Settings()
        # A file with only comments holds no data.
        data = _read(path) or CommentedMap()
        return _validate(path, data, validate_settings).value

    def project_names(self) -> list[str]:
        """Folder names of all projects, sorted."""
        paths = (self.folder / "projects").glob("*/project.yaml")
        return sorted(path.parent.name for path in paths)

    def load_project(self, name: str) -> Project:
        path = self._project_folder(name) / "project.yaml"
        return _validate(path, _read(path), validate_project).value

    def load_objectives(self, name: str) -> ObjectivesFile:
        """Load the objectives of a project.

        Objectives without an id get one, which is saved to the file right away.
        """
        file = self._read_objectives(name)
        if not file.assigned_ids:
            return file
        self.save_objectives(file)
        # Read again, because the new ids have moved the lines below them.
        return replace(self._read_objectives(name), assigned_ids=file.assigned_ids)

    def save_objectives(self, file: ObjectivesFile) -> None:
        """Save the edited `data`. Raises InvalidDataError if it has errors."""
        validate_objectives(file.data, file.id_prefix)
        _write(self._objectives_path(file.project_name), file.data)

    def _read_objectives(self, name: str) -> ObjectivesFile:
        id_prefix = self.load_project(name).id_prefix
        path = self._objectives_path(name)
        data = _read(path)
        assigned_ids = assign_ids(data, id_prefix)
        validated = _validate(
            path, data, lambda data: validate_objectives(data, id_prefix)
        )
        assert isinstance(data, CommentedMap)  # Anything else fails validation.
        return ObjectivesFile(
            name,
            id_prefix,
            data,
            validated.value,
            validated.warnings,
            tuple(assigned_ids),
        )

    def _objectives_path(self, name: str) -> Path:
        return self._project_folder(name) / "objectives.yaml"

    def _project_folder(self, name: str) -> Path:
        names = self.project_names()
        if name not in names:
            known = ", ".join(names) or "none"
            raise StorageError(f"There is no project '{name}'. Projects: {known}")
        return self.folder / "projects" / name


def _read(path: Path) -> object:
    """Parse a YAML file, keeping comments and layout."""
    try:
        return _parse(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise StorageError(f"{path} does not exist") from error
    except UnicodeDecodeError as error:
        raise _invalid_yaml(path, "the file is not UTF-8 text", 0) from error
    except MarkedYAMLError as error:
        line = error.problem_mark.line + 1 if error.problem_mark else 0
        raise _invalid_yaml(path, error.problem or str(error), line) from error
    except YAMLError as error:
        raise _invalid_yaml(path, str(error), 0) from error


def _write(path: Path, data: CommentedMap) -> None:
    """Replace a YAML file in one step, so that it is never half written."""
    text = _format(data)
    if _parse(text) != data:
        raise StorageError(f"{path} was not saved: its data would have been changed")

    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with open(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def _yaml() -> YAML:
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 1_000_000  # Never wrap long lines.
    return yaml


def _parse(text: str) -> object:
    data: object = _yaml().load(_START_MARKER.sub(rf"\1{_START_COMMENT}", text))
    return data


def _format(data: CommentedMap) -> str:
    yaml = _yaml()
    offset = _list_offset(data)
    yaml.indent(mapping=2, sequence=offset + 2, offset=offset)
    stream = io.StringIO()
    yaml.dump(data, stream)
    return stream.getvalue().replace(_START_COMMENT, "---", 1)


def _list_offset(data: CommentedMap) -> int:
    """Spaces before the dashes of the root list, to keep the style of the file."""
    objectives = data.get("objectives")
    if not isinstance(objectives, CommentedSeq) or objectives.fa.flow_style():
        return 2
    column = objectives.lc.col
    return column if isinstance(column, int) else 2


def _validate(
    path: Path, data: object, validate: Callable[[object], Validated[T]]
) -> Validated[T]:
    """Validate data just read from a file, adding the file and lines to problems."""
    try:
        result = validate(data)
    except InvalidDataError as error:
        raise InvalidDataError(_with_lines(error.problems, data), str(path)) from error
    return replace(result, warnings=tuple(_with_lines(result.warnings, data)))


def _with_lines(problems: tuple[Problem, ...], data: object) -> list[Problem]:
    """Add line numbers and list the problems in the order of the file."""
    located = [replace(p, line=_line(data, p.location)) for p in problems]
    return sorted(located, key=lambda problem: problem.line)


def _line(data: object, location: Location) -> int:
    """Line of the deepest part of a location that exists in the file."""
    line = 0
    node = data
    for key in location:
        if not isinstance(node, (CommentedMap, CommentedSeq)):
            break
        position = (node.lc.data or {}).get(key)
        if position is None:
            break
        line = position[0] + 1
        node = node[key]
    return line


def _invalid_yaml(path: Path, reason: str, line: int) -> InvalidDataError:
    problem = Problem(Severity.ERROR, f"Invalid YAML: {reason}", (), line=line)
    return InvalidDataError([problem], str(path))
