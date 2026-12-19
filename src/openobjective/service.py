"""The operations on projects and objectives. Every interface goes through here.

Wherever a project is asked for, an empty name means the default one. Wherever an
objective id is asked for, its first characters are enough if no other id has them.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from functools import partial
from typing import Any, TypedDict

from .editing import DocumentEditor, EditError
from .ids import new_id
from .models import Objective, ObjectivesDocument, Project
from .report.content import Report, make_report
from .rollup import ProjectTotals, calculate_totals
from .storage import DataRepository, ObjectivesFile, StorageError
from .validation import InvalidDataError, Problem, validate_project


class ObjectiveFields(TypedDict, total=False):
    """Fields to set on an objective. Those left out stay as they are.

    An empty text or list clears a field.
    """

    title: str
    side: bool
    specific: str
    measurable: list[str]
    achievable: str
    relevant: str
    depends_on: list[str]
    estimated: float
    spent: float
    result: str


@dataclass(frozen=True)
class Overview:
    """A project with its objectives and their totals."""

    project: Project
    file: ObjectivesFile
    totals: ProjectTotals


@dataclass(frozen=True)
class Change:
    """The result of an operation on an objective."""

    objective: Objective
    """The objective after the change, or as it was if it has been removed."""
    file: ObjectivesFile
    """The objectives of the project after the change."""
    dropped_estimate: float = 0
    """Estimated hours removed from a leaf, because it has become a parent."""


@dataclass(frozen=True)
class FileProblem:
    """A problem and the file it is in."""

    path: str
    problem: Problem


@dataclass(frozen=True)
class Check:
    """The result of checking files."""

    problems: list[FileProblem]
    files: list[ObjectivesFile]
    """The objectives of every project that could be loaded."""


class ObjectiveService:
    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    # Projects

    def create_project(self, name: str, title: str, description: str = "") -> Project:
        """Create a project in a folder with the given name."""
        project = validate_project({"name": title, "description": description}).value
        self.repository.create_project(name, project)
        return project

    def projects(self) -> dict[str, Project]:
        """All projects by name."""
        names = self.repository.project_names()
        return {name: self.repository.load_project(name) for name in names}

    def overview(self, project: str = "") -> Overview:
        name = self.project_name(project)
        file = self.repository.load_objectives(name)
        totals = calculate_totals(file.document)
        return Overview(self.repository.load_project(name), file, totals)

    def report(self, project: str, today: date) -> Report:
        """Everything that a report of a project shows on a certain day."""
        overview = self.overview(project)
        return make_report(
            overview.project.name,
            overview.file.document,
            overview.totals,
            self.repository.load_schedule(overview.file.project_name),
            today,
        )

    def check(self, project: str = "") -> Check:
        """Check one project, or everything in the data folder if ''."""
        result = Check([], [])
        if not project:
            self._check_file(self.repository.load_settings, result)
        for name in [project] if project else self.repository.project_names():
            self._check_file(partial(self.repository.load_project, name), result)
            self._check_file(partial(self.repository.load_objectives, name), result)
            self._check_file(partial(self.repository.load_schedule, name), result)
        return result

    def _check_file(self, load: Callable[[], object], result: Check) -> None:
        try:
            loaded = load()
        except InvalidDataError as error:
            result.problems.extend(FileProblem(error.source, p) for p in error.problems)
            return
        if isinstance(loaded, ObjectivesFile):
            path = str(loaded.path)
            result.problems.extend(FileProblem(path, p) for p in loaded.warnings)
            result.files.append(loaded)

    # Objectives

    def add_objective(
        self, project: str, fields: ObjectiveFields, parent_id: str = ""
    ) -> Change:
        """Add an objective below a parent, or as a root objective if ''."""
        file, editor = self._open(project)
        parent_id, dropped = self._prepare_parent(file, editor, parent_id)
        objective_id = new_id()
        given = _cleaned(fields, file.document)
        editor.add(_new_objective(objective_id, given), parent_id)
        return self._save(file, editor, objective_id, dropped)

    def edit_objective(
        self, project: str, objective_id: str, fields: ObjectiveFields
    ) -> Change:
        """Change fields of an objective."""
        file, editor = self._open(project)
        objective_id = find_objective(file.document, objective_id).id
        for field, value in _cleaned(fields, file.document).items():
            if field in Objective.__pydantic_fields__:
                if value:
                    editor.set_field(objective_id, field, value)
                else:
                    editor.remove_field(objective_id, field)
            else:
                editor.set_hours(objective_id, field, value)
        return self._save(file, editor, objective_id)

    def move_objective(
        self, project: str, objective_id: str, parent_id: str = ""
    ) -> Change:
        """Move an objective, with all below it, to the end of another parent.

        With '' as parent it becomes the last root objective.
        """
        file, editor = self._open(project)
        objective = find_objective(file.document, objective_id)
        parent_id, dropped = self._prepare_parent(file, editor, parent_id)
        if parent_id in _ids_from(objective):
            raise EditError(f"{_name(objective)} cannot move below itself")
        editor.move(objective.id, parent_id)
        return self._save(file, editor, objective.id, dropped)

    def remove_objective(
        self, project: str, objective_id: str, with_children: bool = False
    ) -> Change:
        """Remove an objective. One with children needs explicit confirmation."""
        file, editor = self._open(project)
        objective = find_objective(file.document, objective_id)
        below = len(_ids_from(objective)) - 1
        if below and not with_children:
            raise EditError(
                f"{_name(objective)} has {below} objective(s) below it; "
                "remove it with children if those should go too"
            )
        _refuse_if_needed(file.document, objective)
        editor.remove(objective.id)
        return self._save(file, editor, objective.id)

    def set_completed(
        self, project: str, objective_id: str, completed: bool
    ) -> Change:
        """Flag a leaf as completed or not."""
        file, editor = self._open(project)
        leaf = find_objective(file.document, objective_id)
        if not leaf.is_leaf:
            raise EditError(
                f"{_name(leaf)} has objectives below it; "
                "it is completed when all of those are"
            )
        if leaf.completed == completed:
            return Change(leaf, file)
        editor.set_field(leaf.id, "completed", completed)
        return self._save(file, editor, leaf.id)

    def add_spent_hours(self, project: str, objective_id: str, hours: float) -> Change:
        """Add hours worked to a leaf."""
        if not hours > 0:
            raise EditError("Hours to add must be more than 0")
        file, editor = self._open(project)
        leaf = find_objective(file.document, objective_id)
        if not leaf.is_leaf:
            raise EditError(
                f"{_name(leaf)} has objectives below it; add the hours to one of those"
            )
        # Rounding removes noise such as 0.1 + 0.2 = 0.30000000000000004.
        spent = _number(round(leaf.hours.spent + hours, 6))
        editor.set_hours(leaf.id, "spent", spent)
        return self._save(file, editor, leaf.id)

    def project_name(self, project: str) -> str:
        """The given project, else the default one, else the only one there is."""
        name = project or self.repository.load_settings().default_project
        if name:
            return name
        names = self.repository.project_names()
        if len(names) == 1:
            return names[0]
        raise StorageError(f"Choose a project. Projects: {', '.join(names) or 'none'}")

    def _open(self, project: str) -> tuple[ObjectivesFile, DocumentEditor]:
        file = self.repository.load_objectives(self.project_name(project))
        return file, DocumentEditor(file.data)

    def _save(
        self,
        file: ObjectivesFile,
        editor: DocumentEditor,
        objective_id: str,
        dropped_estimate: float = 0,
    ) -> Change:
        self.repository.save_objectives(replace(file, data=editor.data))
        saved = self.repository.load_objectives(file.project_name)
        objectives = file.document.by_id() | saved.document.by_id()
        return Change(
            objectives[objective_id],
            replace(saved, assigned_ids=file.assigned_ids),
            dropped_estimate,
        )

    def _prepare_parent(
        self, file: ObjectivesFile, editor: DocumentEditor, parent_id: str
    ) -> tuple[str, float]:
        """Make sure an objective can get a child.

        Returns its full id and the estimate it loses by no longer being a leaf.
        """
        if not parent_id:
            return "", 0
        parent = find_objective(file.document, parent_id)
        if not parent.is_leaf:
            return parent.id, 0
        if parent.completed or parent.hours.spent:
            raise EditError(
                f"{_name(parent)} is completed or has spent hours, which a parent "
                "cannot have; reopen it and move its spent hours first"
            )
        editor.remove_field(parent.id, "hours")
        editor.remove_field(parent.id, "completed")
        return parent.id, parent.hours.estimated


def find_objective(document: ObjectivesDocument, objective_id: str) -> Objective:
    """Find an objective by its id, or by the first characters of it."""
    objectives = document.by_id()
    if objective_id in objectives:
        return objectives[objective_id]
    matches = [o for o in objectives.values() if o.id.startswith(objective_id)]
    if not objective_id or not matches:
        raise EditError(f"There is no objective '{objective_id}'")
    if len(matches) > 1:
        names = ", ".join(_name(match) for match in matches)
        raise EditError(f"'{objective_id}' can mean more than one objective: {names}")
    return matches[0]


def _name(objective: Objective) -> str:
    return f"{objective.id} '{objective.title}'"


def _ids_from(objective: Objective) -> list[str]:
    """Ids of an objective and everything below it."""
    ids = [objective.id]
    for child in objective.children:
        ids += _ids_from(child)
    return ids


def _refuse_if_needed(document: ObjectivesDocument, objective: Objective) -> None:
    """Make sure that nothing else depends on an objective or on what is below it."""
    removed = set(_ids_from(objective))
    waiting = [
        _name(other)
        for other in document.by_id().values()
        if other.id not in removed and removed & set(other.depends_on)
    ]
    if waiting:
        raise EditError(
            f"{_name(objective)} is needed by {', '.join(waiting)}; "
            "change what those depend on first"
        )


def _cleaned(fields: ObjectiveFields, document: ObjectivesDocument) -> dict[str, Any]:
    """Texts without spaces around them, plain numbers and full ids."""
    unknown = set(fields) - ObjectiveFields.__annotations__.keys()
    if unknown:
        raise EditError(f"Cannot set {', '.join(sorted(unknown))}")

    def clean(value: Any) -> Any:
        if isinstance(value, str):
            return value.replace("\r\n", "\n").strip()
        if isinstance(value, list):
            return [text for text in map(clean, value) if text]
        return _number(value) if isinstance(value, float) else value

    cleaned = {field: clean(value) for field, value in fields.items()}
    if "depends_on" in cleaned:
        needed = [find_objective(document, i).id for i in cleaned["depends_on"]]
        cleaned["depends_on"] = needed
    return cleaned


def _new_objective(objective_id: str, given: dict[str, Any]) -> dict[str, Any]:
    """The given fields of a new objective in the order of the model."""
    hours = {key: given.pop(key) for key in ("estimated", "spent") if key in given}
    given |= {"id": objective_id, "hours": hours}
    order = Objective.__pydantic_fields__
    return {key: given[key] for key in order if given.get(key)}


def _number(value: float) -> float:
    """Write whole hours without decimals."""
    return int(value) if value.is_integer() else value
