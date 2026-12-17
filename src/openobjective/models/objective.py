from typing import Any

from pydantic import ConfigDict, Field

from .base import Model, Text


class Hours(Model):
    """Actionable hours of a leaf objective."""

    estimated: float = Field(default=0, ge=0)
    """Total hours needed from start to completion, as a realistic figure without
    hidden padding. Above roughly 20 hours, consider splitting the objective. 0
    means not estimated yet.
    """

    spent: float = Field(default=0, ge=0)
    """Hours actually worked so far. This may exceed the estimate; do not change the
    estimate to hide that.
    """


def _id_not_required(schema: dict[str, Any]) -> None:
    """Authors leave the id out; the engine has assigned it before validation."""
    schema["required"].remove("id")


class Objective(Model):
    """A SMART objective. With children it is a parent, without it is a leaf.

    A leaf needs every SMART field. A parent needs its own specific description; it
    may leave out measurable, achievable and relevant when these follow from its
    children, and it must not have hours or completed.

    An objective must be reachable by doing the work. When the outcome is uncertain,
    as in research, the objective is to get the answer, not the effect that is hoped
    for: "Determine whether the new coating reduces wear" succeeds either way, while
    "Reduce wear with the new coating" fails when the hypothesis is wrong. Keep
    building something and testing its effect as separate objectives.
    """

    model_config = ConfigDict(json_schema_extra=_id_not_required)

    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]*$")
    """Unique id that points at this objective and has no other meaning. Assigned by
    the engine: leave it out when adding an objective and never change it afterwards.
    """

    title: Text
    """Short name."""

    side: bool = False
    """True for a side objective: part of the project, but not needed for its main
    goal. Only for root objectives. Use it for side questions and other work that may be
    skipped when there is no time for it.
    """

    specific: str = ""
    """The single, concrete result this objective delivers. State what will exist or
    be different when it is done, and what is in scope; name who is involved if that
    is not obvious. Use one action verb that describes something observable, such as
    "write", "measure" or "publish", and avoid vague ones such as "understand",
    "improve" or "work on". If it needs several verbs, split it into sub-objectives.
    Someone unfamiliar with the work should be able to tell what is meant. Put the
    reason under relevant and the success criteria under measurable.

    For a test, state the question: "Determine whether X changes Y".
    """

    measurable: list[Text] = []
    """The targets that show the objective is complete. Each target names one metric
    and the absolute goal or threshold it must reach, such as "at least 90% of the
    tests pass" or "3 figures approved by the supervisor". Each must be clearly met
    or not met, based on evidence that can actually be obtained. For a yes/no
    result, name the evidence, such as "manuscript submitted to the journal". Avoid
    relative or subjective wording such as "better", "more" or "good quality".
    Together the targets must cover the whole result under specific. The user
    decides when they are met and flags the objective as completed.

    For a test, the targets describe the evidence and never the hoped-for outcome:
    what is compared, which controls are included, and an uncertainty small enough to
    see the expected effect.
    """

    achievable: str = ""
    """Why this result is realistically within reach. Name the skills, resources,
    data, access and earlier results it relies on and whether they are available,
    plus known constraints, dependencies and risks. The objective may be
    challenging, but there must be a credible way to reach it. If something
    essential is missing, say so, and consider making it a separate objective or
    reducing the scope. Do not just state that it is achievable; give the grounds.
    Put the amount of work under hours.

    For a test, explain why the measurement can detect the expected effect.
    """

    relevant: str = ""
    """Why this result is worth the hours, and why now. Explain how it contributes
    to its parent objective or the purpose of the project, and what would be lost or
    blocked without it. If no such contribution can be named, reconsider the
    objective. Do not repeat what will be done; give the reason for doing it.

    For a test, give the hypothesis and what will be done after each possible answer.
    If every answer leads to the same next step, the test does not belong under this
    parent.
    """

    depends_on: list[Text] = []
    """Ids of the objectives that have to be completed before this one can start, in the
    same project. An id of a parent means everything below it. Leave it out when there
    are none, and do not list what already follows from another dependency. Keep it in
    agreement with achievable, which can explain the dependency in words.
    """

    hours: Hours = Hours()
    """The time limit of the objective, expressed as actionable hours instead of a
    deadline. Actionable hours are hours of focused work, not calendar time: exclude
    waiting, and include preparation, review and expected rework. Never enter dates
    or durations. Only leaf objectives have hours; a parent's hours are the sum of
    its children's.

    For a test or exploration, the estimate is a budget: when it runs out, decide
    again whether to continue.
    """

    completed: bool = False
    """Set by the user once the targets are reached. Leaves only."""

    result: str = ""
    """What came out of it, optional. For a test, give the answer with its evidence,
    also when it is negative or inconclusive. Do not repeat the targets.
    """

    children: list["Objective"] = []
    """Sub-objectives. All of them are needed to complete the parent, and their hours
    count towards it, so an optional objective does not belong here.

    An exploration belongs here only if its answer changes a decision on the way to
    the parent. If it is interesting but not needed, put it under a root objective for
    side questions (side: true), with a small number of hours. If it is needed only after a certain
    result, add it once that result is known.
    """

    @property
    def is_leaf(self) -> bool:
        return not self.children


ObjectivePath = tuple[Objective, ...]
"""The way to an objective: its root objective first, itself last."""


class ObjectivesDocument(Model):
    """All objectives of one project."""

    objectives: list[Objective] = []
    """Root objectives."""

    def by_id(self) -> dict[str, Objective]:
        """Every objective in the tree by its id, in document order."""
        found: dict[str, Objective] = {}
        pending = self.objectives[::-1]
        while pending:
            objective = pending.pop()
            found[objective.id] = objective
            pending += objective.children[::-1]
        return found

    def paths(self) -> list[ObjectivePath]:
        """The path to every objective in the tree, in document order."""
        found: list[ObjectivePath] = []
        pending: list[ObjectivePath] = [(root,) for root in reversed(self.objectives)]
        while pending:
            path = pending.pop()
            found.append(path)
            pending += [(*path, child) for child in reversed(path[-1].children)]
        return found
