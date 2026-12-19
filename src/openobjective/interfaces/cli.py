"""The `openobjective` command. Reads arguments and prints results, nothing more."""

import argparse
import io
import json
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any, cast

from ..editing import EditError
from ..models import Objective, ObjectivesDocument
from ..rollup import ProjectTotals, Totals
from ..service import Change, ObjectiveFields, ObjectiveService, Overview, find_objective
from ..storage import (
    DataRepository,
    ObjectivesFile,
    StorageError,
    find_data_folder,
    replace_file,
)
from ..validation import InvalidDataError, Severity


def run() -> None:
    """Entry point of the installed command."""
    for stream in (sys.stdout, sys.stderr):
        # Windows would otherwise fail on some characters when output is piped.
        if isinstance(stream, io.TextIOWrapper) and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))


def main(arguments: Sequence[str]) -> int:
    """Run a command. Returns 0 if it succeeded and 1 if not."""
    options = _parser().parse_args(arguments)
    try:
        run_command: Callable[[argparse.Namespace], int] = options.run
        return run_command(options)
    except (EditError, InvalidDataError, StorageError, OSError) as error:
        print(error, file=sys.stderr)
        return 1


# Commands


def _project_add(options: argparse.Namespace) -> int:
    _service(options).create_project(options.name, options.title, options.description)
    print(f"Created project {options.name} '{options.title}'")
    return 0


def _project_list(options: argparse.Namespace) -> int:
    for name, project in _service(options).projects().items():
        print(f"{name} '{project.name}'")
    return 0


def _show(options: argparse.Namespace) -> int:
    overview = _service(options).overview(options.project)
    _report_new_ids(overview.file)
    objectives = overview.file.document.objectives
    if options.id:
        objectives = [find_objective(overview.file.document, options.id)]

    if options.json:
        views = [_as_json(objective, overview.totals) for objective in objectives]
        view = views[0] if options.id else _project_json(overview, views)
        print(json.dumps(view, indent=2))
    elif options.id:
        _print_details(objectives[0], overview)
    else:
        summary = _summary(overview.totals.project)
        if overview.totals.side.leaves:
            side = f"{overview.totals.side.remaining:g} h left on side objectives"
            summary = f"{summary}; {side}"
        print(f"{overview.project.name} ({summary})")
        _print_tree(objectives, overview.totals)
    return 0


def _add(options: argparse.Namespace) -> int:
    change = _service(options).add_objective(
        options.project, _fields(options), options.parent
    )
    return _report("Added", change)


def _edit(options: argparse.Namespace) -> int:
    change = _service(options).edit_objective(
        options.project, options.id, _fields(options)
    )
    return _report("Changed", change)


def _move(options: argparse.Namespace) -> int:
    change = _service(options).move_objective(
        options.project, options.id, options.parent
    )
    return _report("Moved", change)


def _remove(options: argparse.Namespace) -> int:
    change = _service(options).remove_objective(
        options.project, options.id, options.with_children
    )
    return _report("Removed", change)


def _complete(options: argparse.Namespace) -> int:
    change = _service(options).set_completed(options.project, options.id, True)
    return _report("Completed", change)


def _reopen(options: argparse.Namespace) -> int:
    change = _service(options).set_completed(options.project, options.id, False)
    return _report("Reopened", change)


def _spend(options: argparse.Namespace) -> int:
    change = _service(options).add_spent_hours(
        options.project, options.id, options.hours
    )
    return _report(f"Added {options.hours:g} h to", change)


def _validate(options: argparse.Namespace) -> int:
    result = _service(options).check(options.project)
    for file in result.files:
        _report_new_ids(file)
    found = result.problems
    if options.json:
        problems = [{"path": f.path, **asdict(f.problem)} for f in found]
        print(json.dumps(problems, indent=2))
    else:
        path = ""
        for item in found:
            if item.path != path:
                path = item.path
                print(f"{path}:")
            print(f"  {item.problem}")
        if not found:
            print("No problems found")
    return int(any(f.problem.severity is Severity.ERROR for f in found))


def _make_report(options: argparse.Namespace) -> int:
    try:
        from ..report.pdf import create_pdf
    except ModuleNotFoundError as error:
        if error.name != "reportlab":
            raise
        print('Reports need: pip install "openobjective[report]"', file=sys.stderr)
        return 1
    service = _service(options)
    project = service.project_name(options.project)
    pdf = create_pdf(service.report(project, options.date))
    path = Path(options.output)
    if not options.output:
        folder = service.repository.folder / "reports"
        folder.mkdir(exist_ok=True)
        path = folder / f"{project}-{options.date}.pdf"
    replace_file(path, pdf.data)
    print(f"Saved {path}")
    if pdf.missing_characters:
        missing = " ".join(pdf.missing_characters)
        print(f"The font of the report does not have: {missing}", file=sys.stderr)
    return 0


def _schema(options: argparse.Namespace) -> int:
    print(json.dumps(ObjectivesDocument.model_json_schema(), indent=2))
    return 0


# Arguments


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openobjective", description="Keep track of SMART objectives."
    )
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    data = argparse.ArgumentParser(add_help=False)
    data.add_argument(
        "--data",
        default="",
        metavar="FOLDER",
        help="data folder (default: OPENOBJECTIVE_DATA, else the current folder)",
    )
    project = argparse.ArgumentParser(add_help=False, parents=[data])
    project.add_argument(
        "--project",
        default="",
        metavar="NAME",
        help="project (default: default_project in the settings, else the only one)",
    )
    objective = argparse.ArgumentParser(add_help=False, parents=[project])
    objective.add_argument("id", metavar="ID", help="id, or the first characters of it")
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true", help="print JSON")

    def command(
        name: str,
        run_command: Callable[[argparse.Namespace], int],
        help_text: str,
        *parents: argparse.ArgumentParser,
        group: Any = commands,
    ) -> argparse.ArgumentParser:
        added: argparse.ArgumentParser = group.add_parser(
            name, help=help_text, description=help_text, parents=parents
        )
        added.set_defaults(run=run_command)
        return added

    projects = commands.add_parser("project", help="create and list projects")
    group = projects.add_subparsers(required=True, metavar="COMMAND")
    new = command("add", _project_add, "create a project", data, group=group)
    new.add_argument("name", metavar="NAME", help="short name, used as folder name")
    new.add_argument("title", metavar="TITLE")
    new.add_argument("--description", default="")
    command("list", _project_list, "list all projects", data, group=group)

    show = command("show", _show, "show the objectives with totals", project, as_json)
    show.add_argument(
        "id", nargs="?", default="", metavar="ID", help="show only this objective"
    )

    add = command("add", _add, "add an objective", project)
    add.add_argument("title", metavar="TITLE")
    add.add_argument(
        "--parent", default="", metavar="ID", help="objective to add it below"
    )
    _add_field_options(add)

    edit = command("edit", _edit, 'change fields ("" clears one)', objective)
    edit.add_argument("--title", default=argparse.SUPPRESS)
    _add_field_options(edit)

    move = command("move", _move, "move an objective with all below it", objective)
    target = move.add_mutually_exclusive_group(required=True)
    target.add_argument("--parent", metavar="ID", help="objective to move it below")
    target.add_argument(
        "--root", dest="parent", action="store_const", const="", help="to the top level"
    )

    remove = command("remove", _remove, "remove an objective", objective)
    remove.add_argument(
        "--with-children", action="store_true", help="also remove all below it"
    )
    command("complete", _complete, "flag a leaf as completed", objective)
    command("reopen", _reopen, "flag a leaf as not completed", objective)
    spend = command("spend", _spend, "add spent hours to a leaf", objective)
    spend.add_argument("hours", type=float, metavar="HOURS")

    command(
        "validate", _validate, "list errors and warnings in all files", project, as_json
    )
    report = command("report", _make_report, "make a PDF of a project", project)
    report.add_argument(
        "--output",
        default="",
        metavar="FILE",
        help="file to save (default: reports/PROJECT-DATE.pdf in the data folder)",
    )
    report.add_argument(
        "--date",
        type=date.fromisoformat,
        default=date.today(),
        metavar="YYYY-MM-DD",
        help="day from which the hours left are planned (default: today)",
    )
    command("schema", _schema, "print the JSON Schema of objectives.yaml")
    return parser


def _add_field_options(parser: argparse.ArgumentParser) -> None:
    for name in ("specific", "achievable", "relevant", "result"):
        parser.add_argument(f"--{name}", default=argparse.SUPPRESS, metavar="TEXT")
    parser.add_argument(
        "--measurable",
        action="append",
        default=argparse.SUPPRESS,
        metavar="TARGET",
        help="repeat for more targets; replaces the existing ones",
    )
    parser.add_argument(
        "--depends-on",
        action="append",
        default=argparse.SUPPRESS,
        metavar="ID",
        help="objective to complete first; repeat for more, replaces the existing ones",
    )
    parser.add_argument(
        "--side",
        action=argparse.BooleanOptionalAction,
        default=argparse.SUPPRESS,
        help="a side objective: not needed for the main goal, only for a root objective",
    )
    for name in ("estimated", "spent"):
        parser.add_argument(
            f"--{name}", type=float, default=argparse.SUPPRESS, metavar="HOURS"
        )


def _fields(options: argparse.Namespace) -> ObjectiveFields:
    """The fields given on the command line, and only those."""
    given = vars(options)
    names = ObjectiveFields.__annotations__
    return cast(ObjectiveFields, {name: given[name] for name in names if name in given})


def _service(options: argparse.Namespace) -> ObjectiveService:
    return ObjectiveService(DataRepository(find_data_folder(options.data, os.environ)))


# Output


def _report(action: str, change: Change) -> int:
    _report_new_ids(change.file)
    print(f"{action} {change.objective.id} '{change.objective.title}'")
    if change.dropped_estimate:
        print(
            f"Its parent lost its own estimate of {change.dropped_estimate:g} h; "
            "a parent's hours are the sum of its children's"
        )
    return 0


def _report_new_ids(file: ObjectivesFile) -> None:
    """Tell about ids that were missing. Not on stdout, which may hold JSON."""
    if file.assigned_ids:
        print(f"Added missing ids to {file.path}", file=sys.stderr)


def _print_tree(
    objectives: list[Objective], totals: ProjectTotals, indentation: str = ""
) -> None:
    for objective in objectives:
        total = totals.objectives[objective.id]
        mark = "x" if total.completed else " "
        print(
            f"{indentation}[{mark}] {objective.id} {objective.title} "
            f"({'side objective, ' if objective.side else ''}{_summary(total)})"
        )
        _print_tree(objective.children, totals, indentation + "    ")


def _print_details(objective: Objective, overview: Overview) -> None:
    _print_tree([objective], overview.totals)
    for name in ("specific", "measurable", "achievable", "relevant", "result"):
        value = getattr(objective, name)
        if isinstance(value, list):
            value = "\n".join(f"- {target}" for target in value)
        if not value and (name == "result" or not objective.is_leaf):
            continue
        print(f"\n{name.capitalize()}:")
        for line in (value or "(not filled in yet)").split("\n"):
            print(f"  {line}".rstrip())

    objectives = overview.file.document.by_id()
    needed = [objectives[i] for i in objective.depends_on]
    waiting = [o for o in objectives.values() if objective.id in o.depends_on]
    for heading, others in (("Needs", needed), ("Needed by", waiting)):
        if others:
            print(f"\n{heading}:")
            for other in others:
                print(f"  {other.id} {other.title}")


def _summary(totals: Totals) -> str:
    parts = [
        f"{totals.spent:g} of {totals.estimated:g} h spent",
        f"{totals.remaining:g} h left",
    ]
    if totals.leaves != 1:
        parts.append(f"{totals.completed_leaves} of {totals.leaves} completed")
    if totals.unestimated_leaves:
        parts.append(f"{totals.unestimated_leaves} without estimate")
    return ", ".join(parts)


def _project_json(overview: Overview, objectives: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "project": overview.file.project_name,
        **overview.project.model_dump(),
        "totals": _totals_json(overview.totals.project),
        "side_totals": _totals_json(overview.totals.side),
        "objectives": objectives,
    }


def _as_json(objective: Objective, totals: ProjectTotals) -> dict[str, Any]:
    """An objective as in its file, with totals added to it and all below it."""
    view = objective.model_dump(exclude={"children"})
    if not objective.is_leaf:
        del view["hours"], view["completed"]
    view["totals"] = _totals_json(totals.objectives[objective.id])
    view["children"] = [_as_json(child, totals) for child in objective.children]
    return view


def _totals_json(totals: Totals) -> dict[str, Any]:
    return {**asdict(totals), "completed": totals.completed}
