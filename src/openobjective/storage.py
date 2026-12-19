"""Finds, loads and saves the YAML documents of a data repository."""

import os
import re
import tempfile
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypeVar

from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import MarkedYAMLError, YAMLError

from .ids import assign_missing_ids
from .models import ObjectivesDocument, Project, Schedule, Settings
from .models.base import Model
from .validation import (
    InvalidDataError,
    Location,
    Problem,
    Severity,
    Validated,
    validate_objectives,
    validate_project,
    validate_schedule,
    validate_settings,
)
from .yaml_text import format_yaml, list_offset, parse_yaml

T = TypeVar("T", bound=Model)

DATA_FOLDER_VARIABLE = "OPENOBJECTIVE_DATA"

_PROJECT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class StorageError(Exception):
    """A folder, project or file cannot be found or safely written."""


@dataclass(frozen=True)
class ObjectivesFile:
    """The objectives of one project, as loaded from its file."""

    project_name: str
    path: Path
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
        raise StorageError(f"{folder} has no 'projects' folder")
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

    def create_project(self, name: str, project: Project) -> None:
        """Create a project without objectives. The name becomes its folder name."""
        if not _PROJECT_NAME.fullmatch(name):
            raise StorageError(
                f"'{name}' cannot be a project name: use letters, digits, - and _"
            )
        folder = self.folder / "projects" / name
        try:
            folder.mkdir()
        except FileExistsError as error:
            raise StorageError(f"{folder} already exists") from error
        _write(folder / "objectives.yaml", CommentedMap(objectives=CommentedSeq()))
        # Last, because this file is what makes the folder a project.
        fields = CommentedMap(project.model_dump(exclude_defaults=True))
        _write(folder / "project.yaml", fields)

    def project_names(self) -> list[str]:
        """Folder names of all projects, sorted."""
        paths = (self.folder / "projects").glob("*/project.yaml")
        return sorted(path.parent.name for path in paths)

    def load_project(self, name: str) -> Project:
        path = self._project_folder(name) / "project.yaml"
        return _validate(path, _read(path), validate_project).value

    def load_schedule(self, name: str) -> Schedule | None:
        """Load the schedule of a project. None if it has no schedule file."""
        path = self._project_folder(name) / "schedule.yaml"
        if not path.is_file():
            return None
        return _validate(path, _read(path), validate_schedule).value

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
        validate_objectives(file.data)
        _write(file.path, file.data)

    def _read_objectives(self, name: str) -> ObjectivesFile:
        path = self._project_folder(name) / "objectives.yaml"
        data = _read(path)
        assigned_ids = assign_missing_ids(data)
        validated = _validate(path, data, validate_objectives)
        assert isinstance(data, CommentedMap)  # Anything else fails validation.
        return ObjectivesFile(
            name,
            path,
            data,
            validated.value,
            validated.warnings,
            tuple(assigned_ids),
        )

    def _project_folder(self, name: str) -> Path:
        names = self.project_names()
        if name not in names:
            known = ", ".join(names) or "none"
            raise StorageError(f"There is no project '{name}'. Projects: {known}")
        return self.folder / "projects" / name


def _read(path: Path) -> object:
    """Parse a YAML file, keeping comments and layout."""
    try:
        return parse_yaml(path.read_text(encoding="utf-8-sig"))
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
    """Save a YAML file, making sure that it still holds the same data."""
    text = format_yaml(data, list_offset(data))
    if parse_yaml(text) != data:
        raise StorageError(f"{path} was not saved: its data would have been changed")

    replace_file(path, text.encode("utf-8"))


def replace_file(path: Path, contents: bytes) -> None:
    """Write a file in one step, so that it is never half written."""
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with open(descriptor, "wb") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        _replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def _replace(temporary: str, path: Path) -> None:
    """Replace a file, waiting up to about a second for other programs.

    Windows refuses while another program, such as a virus scanner, has it open.
    """
    for wait in (0.01, 0.05, 0.2, 0.8):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            time.sleep(wait)
    try:
        os.replace(temporary, path)
    except PermissionError as error:
        raise StorageError(
            f"{path} was not saved: it is in use by another program or read-only"
        ) from error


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
