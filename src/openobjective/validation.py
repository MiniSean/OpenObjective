"""Checks data from a data repository and explains what is wrong with it.

Errors mean the data is broken and must not be saved. Warnings mean an objective
is unfinished.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, TypeVar

from pydantic import ValidationError

from .dependencies import find_circle, leaf_needs
from .models import Objective, ObjectivesDocument, Project, Schedule, Settings
from .models.base import Model

M = TypeVar("M", bound=Model)
Location = tuple[str | int, ...]

_MESSAGES = {
    "missing": "Required field is missing",
    "extra_forbidden": "Unknown field",
    "model_type": "Should be a set of named fields",
    "date_type": "Should be a date, such as 2026-03-31",
}


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Problem:
    severity: Severity
    message: str
    location: Location
    """Keys and list positions leading to the problem in the document."""
    objective: str = ""
    """Id of the objective, or its position if it has no usable id. Empty if the
    problem is not about an objective."""
    title: str = ""
    field: str = ""
    """Field with the problem. Empty if it is about the whole."""
    line: int = 0
    """Line in the file, counted from 1. 0 if the data does not come from a file."""

    def __str__(self) -> str:
        line = f"line {self.line}" if self.line else ""
        name = f"{self.objective} '{self.title}'" if self.title else self.objective
        where = ", ".join(part for part in (line, name, self.field) if part)
        return f"{self.severity}: {where + ': ' if where else ''}{self.message}"


@dataclass(frozen=True)
class Validated(Generic[M]):
    """Data without errors, possibly with warnings."""

    value: M
    warnings: tuple[Problem, ...] = ()


class InvalidDataError(ValueError):
    """The data has errors. `problems` lists these and any warnings."""

    def __init__(self, problems: list[Problem], source: str = "") -> None:
        lines = [f"{source}:"] if source else []
        super().__init__("\n".join(lines + [str(problem) for problem in problems]))
        self.problems = tuple(problems)
        self.source = source
        """File the data comes from, if any."""


def validate_project(data: object) -> Validated[Project]:
    """Check a project configuration. Raises InvalidDataError if it has errors."""
    return Validated(_parse(Project, data))


def validate_settings(data: object) -> Validated[Settings]:
    """Check personal settings. Raises InvalidDataError if they have errors."""
    return Validated(_parse(Settings, data))


def validate_schedule(data: object) -> Validated[Schedule]:
    """Check a schedule. Raises InvalidDataError if it has errors."""
    schedule = _parse(Schedule, data)
    problems: list[Problem] = []

    def error(message: str, *location: str | int) -> None:
        field = _field_name(location)
        problems.append(Problem(Severity.ERROR, message, location, field=field))

    if schedule.target_end and schedule.target_end < schedule.start:
        error("Is before the start of the project", "target_end")
    for index, period in enumerate(schedule.periods):
        if period.last_day < period.first_day:
            error("Is before the first day", "periods", index, "last_day")
        elif any(
            other is not period
            and other.first_day <= period.first_day <= other.last_day
            for other in schedule.periods
        ):
            error("Overlaps with another period", "periods", index)
    if problems:
        raise InvalidDataError(problems)
    return Validated(schedule)


def validate_objectives(data: object) -> Validated[ObjectivesDocument]:
    """Check an objectives document. Raises InvalidDataError if it has errors.

    Rules that span several fields or objectives are only checked once every
    field is valid by itself.
    """
    document = _parse(ObjectivesDocument, data)

    problems: list[Problem] = []
    titles_by_id: dict[str, str] = {}
    for objective, location in _walk(document.objectives, ("objectives",)):
        if objective.id in titles_by_id:
            problems.append(
                _problem(
                    Severity.ERROR,
                    f"Id is already used by '{titles_by_id[objective.id]}'; "
                    "remove it to get a new one",
                    objective,
                    location,
                    "id",
                )
            )
        titles_by_id.setdefault(objective.id, objective.title)
        problems.extend(_check_side(objective, location))
        problems.extend(_check_parent(objective, location))
        problems.extend(_check_unfinished(objective, location))

    problems.extend(_check_dependencies(document))
    if any(problem.severity is Severity.ERROR for problem in problems):
        raise InvalidDataError(problems)
    return Validated(document, tuple(problems))


def _check_side(objective: Objective, location: Location) -> Iterator[Problem]:
    if objective.side and len(location) > 2:
        message = "Only a root objective can be a side objective; its parent needs it"
        yield _problem(Severity.ERROR, message, objective, location, "side")


def _check_dependencies(document: ObjectivesDocument) -> Iterator[Problem]:
    objectives = document.by_id()
    locations = {o.id: place for o, place in _walk(document.objectives, ("objectives",))}

    def error(objective: Objective, message: str) -> Problem:
        place = locations[objective.id]
        return _problem(Severity.ERROR, message, objective, place, "depends_on")

    wrong = False
    for *above, objective in document.paths():
        below = {o.id for o in _all_below(objective)}
        for needed in objective.depends_on:
            if needed not in objectives:
                message = f"There is no objective '{needed}' in this project"
            elif needed == objective.id:
                message = "An objective cannot depend on itself"
            elif needed in below or needed in {o.id for o in above}:
                message = (
                    f"Cannot depend on {needed} '{objectives[needed].title}', "
                    "which is above or below it"
                )
            else:
                continue
            wrong = True
            yield error(objective, message)
    if wrong:
        return

    circle = [objectives[leaf] for leaf in find_circle(leaf_needs(document))]
    if circle:
        names = " needs ".join(f"{o.id} '{o.title}'" for o in (*circle, circle[0]))
        yield error(circle[0], f"These wait for each other: {names}")


def _all_below(objective: Objective) -> Iterator[Objective]:
    for child in objective.children:
        yield child
        yield from _all_below(child)


def _check_parent(objective: Objective, location: Location) -> Iterator[Problem]:
    if objective.is_leaf:
        return
    if "hours" in objective.model_fields_set:
        message = "Not allowed on a parent; its hours are the sum of its children"
        yield _problem(Severity.ERROR, message, objective, location, "hours")
    if "completed" in objective.model_fields_set:
        message = "Not allowed on a parent; it is completed when its children are"
        yield _problem(Severity.ERROR, message, objective, location, "completed")


def _check_unfinished(objective: Objective, location: Location) -> Iterator[Problem]:
    missing = [] if objective.specific else ["specific"]
    if objective.is_leaf:
        missing += [
            name
            for name in ("measurable", "achievable", "relevant")
            if not getattr(objective, name)
        ]
        if not objective.hours.estimated:
            missing.append("hours.estimated")
    for name in missing:
        yield _problem(Severity.WARNING, "Not filled in yet", objective, location, name)


def _walk(
    objectives: list[Objective], location: Location
) -> Iterator[tuple[Objective, Location]]:
    for index, objective in enumerate(objectives):
        here = (*location, index)
        yield objective, here
        yield from _walk(objective.children, (*here, "children"))


def _problem(
    severity: Severity,
    message: str,
    objective: Objective,
    location: Location,
    field: str,
) -> Problem:
    return Problem(
        severity,
        message,
        (*location, *field.split(".")),
        objective.id,
        objective.title,
        field,
    )


def _parse(model: type[M], data: object) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as error:
        raise InvalidDataError(
            [
                _from_pydantic(details["type"], details["msg"], details["loc"], data)
                for details in error.errors()
            ]
        ) from error


def _from_pydantic(
    kind: str, message: str, location: Location, data: object
) -> Problem:
    """Translate a pydantic error, finding the objective it is about in the data."""
    objective = title = ""
    field_start = 0
    positions: list[str] = []
    node = data
    for depth, key in enumerate(location):
        try:
            node = node[key]  # type: ignore[index]
        except (KeyError, IndexError, TypeError):
            break
        in_tree = depth > 0 and location[depth - 1] in ("objectives", "children")
        if in_tree and isinstance(key, int):
            positions.append(str(key + 1))
            objective = _text(node, "id") or f"objective {'.'.join(positions)}"
            title = _text(node, "title")
            field_start = depth + 1
    return Problem(
        Severity.ERROR,
        _MESSAGES.get(kind, message),
        location,
        objective,
        title,
        _field_name(location[field_start:]),
    )


def _field_name(keys: Location) -> str:
    """Join keys such as `hours.spent`, counting list positions from 1."""
    if not keys:
        return ""
    rest = (str(key + 1) if isinstance(key, int) else key for key in keys[1:])
    return ".".join((str(keys[0]), *rest))


def _text(node: object, key: str) -> str:
    value = node.get(key) if isinstance(node, dict) else ""
    return value.strip() if isinstance(value, str) else ""
