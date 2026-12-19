"""Sums hours and completion up the objective tree. Totals are never stored."""

from collections.abc import Iterable
from dataclasses import dataclass

from .models import Objective, ObjectivesDocument


@dataclass(frozen=True)
class Totals:
    """Hours and completion of an objective, or of a whole project."""

    estimated: float = 0
    spent: float = 0
    remaining: float = 0
    """Hours still to work on open leaves. An overspent leaf counts as 0, so it does
    not hide the work left on others."""
    leaves: int = 0
    completed_leaves: int = 0
    unestimated_leaves: int = 0
    """Leaves counted as 0 hours for lack of an estimate. Unless this is 0, the
    estimated hours are incomplete."""

    @property
    def completed(self) -> bool:
        """True when there are leaves and all of them are completed."""
        return 0 < self.leaves == self.completed_leaves


@dataclass(frozen=True)
class ProjectTotals:
    project: Totals
    """Sum of all root objectives."""
    side: Totals
    """The part of it for side objectives."""
    objectives: dict[str, Totals]
    """Totals of every objective by id."""


def calculate_totals(document: ObjectivesDocument) -> ProjectTotals:
    """Calculate the totals of every objective in a validated document."""
    by_id: dict[str, Totals] = {}
    roots = [_calculate(objective, by_id) for objective in document.objectives]
    side = [by_id[objective.id] for objective in document.objectives if objective.side]
    return ProjectTotals(_sum(roots), _sum(side), by_id)


def _calculate(objective: Objective, by_id: dict[str, Totals]) -> Totals:
    """Calculate the totals of an objective, adding it and all below it to by_id."""
    if objective.is_leaf:
        totals = _leaf_totals(objective)
    else:
        totals = _sum([_calculate(child, by_id) for child in objective.children])
    by_id[objective.id] = totals
    return totals


def _leaf_totals(leaf: Objective) -> Totals:
    hours = leaf.hours
    return Totals(
        estimated=hours.estimated,
        spent=hours.spent,
        remaining=0 if leaf.completed else max(hours.estimated - hours.spent, 0),
        leaves=1,
        completed_leaves=int(leaf.completed),
        unestimated_leaves=int(not hours.estimated),
    )


def _sum(parts: Iterable[Totals]) -> Totals:
    total = Totals()
    for part in parts:
        total = Totals(
            # Rounding removes noise such as 0.1 + 0.2 = 0.30000000000000004.
            estimated=round(total.estimated + part.estimated, 6),
            spent=round(total.spent + part.spent, 6),
            remaining=round(total.remaining + part.remaining, 6),
            leaves=total.leaves + part.leaves,
            completed_leaves=total.completed_leaves + part.completed_leaves,
            unestimated_leaves=total.unestimated_leaves + part.unestimated_leaves,
        )
    return total
