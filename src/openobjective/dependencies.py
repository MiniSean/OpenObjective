"""Works out which leaf needs which, and in what order leaves can be done.

An objective can depend on a parent, and a parent can depend on something too. Both are
short for all leaves below that parent, so everything here is about leaves.
"""

from collections.abc import Iterable

from .models import Objective, ObjectivePath, ObjectivesDocument

Needs = dict[str, set[str]]
"""For every leaf, the leaves that it directly depends on."""


def leaf_needs(document: ObjectivesDocument) -> Needs:
    """Translate all dependencies to leaves. Every id in them has to exist."""
    objectives = document.by_id()
    return {
        path[-1].id: {
            leaf.id
            for objective in path
            for needed in objective.depends_on
            for leaf in leaves_of(objectives[needed])
        }
        for path in document.paths()
        if path[-1].is_leaf
    }


def leaves_of(objective: Objective) -> list[Objective]:
    """The leaves below an objective, or the objective itself if it is one."""
    if objective.is_leaf:
        return [objective]
    return [leaf for child in objective.children for leaf in leaves_of(child)]


def find_circle(needs: Needs) -> list[str]:
    """Leaves that all wait for each other, each needing the next. Empty if none."""
    finished: set[str] = set()
    for first in needs:
        # The leaves from `first` to the current one, with what is left to follow.
        trail = {first: iter(needs[first])}
        while trail:
            current = next(reversed(trail))
            following = next(trail[current], None)
            if following is None:
                finished.add(current)
                del trail[current]
            elif following in trail:
                ids = list(trail)
                return ids[ids.index(following) :]
            elif following not in finished:
                trail[following] = iter(needs[following])
    return []


def work_order(document: ObjectivesDocument) -> list[Objective]:
    """All leaves in the order in which they are worked on: completed ones first.

    A leaf comes after everything it needs. Within that, main objectives go before side
    objectives and leaves in progress before new ones. A branch that has been started is
    continued before another one is. What remains is decided by the order of the file.
    """
    needs = leaf_needs(document)
    leaves = [path for path in document.paths() if path[-1].is_leaf]
    completed = [path for path in leaves if path[-1].completed]
    still_open = [path for path in leaves if not path[-1].completed]
    return _in_order(completed, needs) + _in_order(still_open, needs)


def _in_order(leaves: list[ObjectivePath], needs: Needs) -> list[Objective]:
    waiting = {path[-1].id: path for path in leaves}
    order: list[Objective] = []
    previous: ObjectivePath = ()

    def priority(path: ObjectivePath) -> tuple[bool, bool, int]:
        leaf = path[-1]
        in_progress = bool(leaf.hours.spent) and not leaf.completed
        return path[0].side, not in_progress, -_shared(path, previous)

    while waiting:
        # A need that is not in this group is either done or comes later anyway.
        ready = [p for i, p in waiting.items() if not needs[i] & waiting.keys()]
        previous = min(ready, key=priority)
        order.append(waiting.pop(previous[-1].id)[-1])
    return order


def _shared(one: Iterable[Objective], other: Iterable[Objective]) -> int:
    """How many objectives two paths have in common, counted from the root."""
    count = 0
    for a, b in zip(one, other):
        if a is not b:
            break
        count += 1
    return count
