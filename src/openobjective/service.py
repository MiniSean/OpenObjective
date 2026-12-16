"""The operations on projects and objectives. Every interface goes through here."""

from dataclasses import dataclass, replace
from typing import Any, TypedDict

from .editing import DocumentEditor, EditError
from .ids import next_id
from .models import Objective, Project
from .storage import DataRepository, ObjectivesFile
from .validation import validate_project


class ObjectiveFields(TypedDict, total=False):
    """Fields to set on an objective. Those left out stay as they are.

    An empty text or list clears a field.
    """

    title: str
    specific: str
    measurable: list[str]
    achievable: str
    relevant: str
    estimated: float
    spent: float


@dataclass(frozen=True)
class Change:
    """The result of an operation on an objective."""

    objective_id: str
    file: ObjectivesFile
    """The objectives of the project after the change."""
    dropped_estimate: float = 0
    """Estimated hours removed from a leaf, because it has become a parent."""


class ObjectiveService:
    def __init__(self, repository: DataRepository) -> None:
        self.repository = repository

    def create_project(
        self, name: str, title: str, id_prefix: str, description: str = ""
    ) -> Project:
        """Create a project in a folder with the given name."""
        project = validate_project(
            {"name": title, "id_prefix": id_prefix, "description": description}
        ).value
        self.repository.create_project(name, project)
        return project

    def add_objective(
        self, project: str, fields: ObjectiveFields, parent_id: str = ""
    ) -> Change:
        """Add an objective below a parent, or as a root objective."""
        file, editor = self._open(project)
        dropped = self._prepare_parent(file, editor, parent_id)
        new_id = next_id(file.data, file.id_prefix)
        editor.add(_new_objective(new_id, fields), parent_id)
        return self._save(file, editor, Change(new_id, file, dropped))

    def edit_objective(
        self, project: str, objective_id: str, fields: ObjectiveFields
    ) -> Change:
        """Change fields of an objective."""
        file, editor = self._open(project)
        _get(file, objective_id)
        for field, value in _cleaned(fields).items():
            if field in Objective.__pydantic_fields__:
                if value:
                    editor.set_field(objective_id, field, value)
                else:
                    editor.remove_field(objective_id, field)
            else:
                editor.set_hours(objective_id, field, value)
        return self._save(file, editor, Change(objective_id, file))

    def move_objective(
        self, project: str, objective_id: str, parent_id: str = ""
    ) -> Change:
        """Move an objective, with all below it, to the end of another parent.

        Without a parent it becomes the last root objective.
        """
        file, editor = self._open(project)
        if parent_id in _ids_from(_get(file, objective_id)):
            raise EditError(f"{objective_id} cannot move below itself")
        dropped = self._prepare_parent(file, editor, parent_id)
        editor.move(objective_id, parent_id)
        return self._save(file, editor, Change(objective_id, file, dropped))

    def remove_objective(
        self, project: str, objective_id: str, with_children: bool = False
    ) -> Change:
        """Remove an objective. One with children needs explicit confirmation."""
        file, editor = self._open(project)
        below = len(_ids_from(_get(file, objective_id))) - 1
        if below and not with_children:
            raise EditError(
                f"{objective_id} has {below} objective(s) below it; "
                "confirm that these should be removed too"
            )
        editor.remove(objective_id)
        return self._save(file, editor, Change(objective_id, file))

    def complete(self, project: str, objective_id: str) -> Change:
        """Flag a leaf as completed."""
        return self._flag(project, objective_id, True)

    def reopen(self, project: str, objective_id: str) -> Change:
        """Flag a leaf as not completed."""
        return self._flag(project, objective_id, False)

    def add_spent_hours(self, project: str, objective_id: str, hours: float) -> Change:
        """Add hours worked to a leaf."""
        if not hours > 0:
            raise EditError("Hours to add must be more than 0")
        file, editor = self._open(project)
        leaf = _get(file, objective_id)
        if not leaf.is_leaf:
            raise EditError(
                f"{objective_id} has objectives below it; add the hours to one of those"
            )
        # Rounding removes noise such as 0.1 + 0.2 = 0.30000000000000004.
        editor.set_hours(
            objective_id, "spent", _number(round(leaf.hours.spent + hours, 6))
        )
        return self._save(file, editor, Change(objective_id, file))

    def _flag(self, project: str, objective_id: str, completed: bool) -> Change:
        file, editor = self._open(project)
        leaf = _get(file, objective_id)
        if not leaf.is_leaf:
            raise EditError(
                f"{objective_id} has objectives below it; "
                "it is completed when all of those are"
            )
        if leaf.completed == completed:
            return Change(objective_id, file)
        editor.set_field(objective_id, "completed", completed)
        return self._save(file, editor, Change(objective_id, file))

    def _open(self, project: str) -> tuple[ObjectivesFile, DocumentEditor]:
        file = self.repository.load_objectives(project)
        return file, DocumentEditor(file.data)

    def _save(
        self, file: ObjectivesFile, editor: DocumentEditor, change: Change
    ) -> Change:
        self.repository.save_objectives(replace(file, data=editor.data))
        saved = self.repository.load_objectives(file.project_name)
        return replace(change, file=saved)

    def _prepare_parent(
        self, file: ObjectivesFile, editor: DocumentEditor, parent_id: str
    ) -> float:
        """Make sure an objective can get a child. Returns the estimate it loses."""
        if not parent_id:
            return 0
        parent = _get(file, parent_id)
        if not parent.is_leaf:
            return 0
        if parent.completed or parent.hours.spent:
            raise EditError(
                f"{parent_id} is completed or has spent hours, which a parent cannot "
                "have; reopen it and move its spent hours first"
            )
        editor.remove_field(parent_id, "hours")
        editor.remove_field(parent_id, "completed")
        return parent.hours.estimated


def _get(file: ObjectivesFile, objective_id: str) -> Objective:
    try:
        return file.document.by_id()[objective_id]
    except KeyError:
        raise EditError(f"There is no objective '{objective_id}'") from None


def _ids_from(objective: Objective) -> list[str]:
    """Ids of an objective and everything below it."""
    ids = [objective.id]
    for child in objective.children:
        ids += _ids_from(child)
    return ids


def _cleaned(fields: ObjectiveFields) -> dict[str, Any]:
    unknown = set(fields) - ObjectiveFields.__annotations__.keys()
    if unknown:
        raise EditError(f"Cannot set {', '.join(sorted(unknown))}")

    def clean(value: Any) -> Any:
        if isinstance(value, str):
            return value.replace("\r\n", "\n").strip()
        if isinstance(value, list):
            return [clean(item) for item in value]
        return _number(value) if isinstance(value, float) else value

    return {field: clean(value) for field, value in fields.items()}


def _new_objective(new_id: str, fields: ObjectiveFields) -> dict[str, Any]:
    """The fields of a new objective in the order of the model."""
    given = _cleaned(fields)
    hours = {key: given.pop(key) for key in ("estimated", "spent") if key in given}
    given |= {"id": new_id, "hours": hours}
    order = Objective.__pydantic_fields__
    return {key: given[key] for key in order if given.get(key)}


def _number(value: float) -> float:
    """Write whole hours without decimals."""
    return int(value) if value.is_integer() else value
