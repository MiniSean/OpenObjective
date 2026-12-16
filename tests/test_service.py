import random
import re

import pytest

from openobjective.editing import EditError
from openobjective.service import ObjectiveService
from openobjective.storage import DataRepository, StorageError
from openobjective.validation import InvalidDataError

# Comments in every place a person might put them.
OBJECTIVES = """\
# Goals of this year

objectives:
  # About one
  - id: EX-1
    title: One   # short name
    specific: Something
    children:

      # About two
      - id: EX-2
        title: Two
        relevant: |
          First line

          Second line
        hours: {estimated: 5, spent: 2}   # checked
        completed: false

      # About three
      # in two lines
      - id: EX-3
        title: Three
        measurable:
          - a target   # first
        hours:
          estimated: 4   # a guess
        # still to be discussed

  # About four
  - id: EX-4
    title: Four
# The end
"""


@pytest.fixture
def service(tmp_path):
    (tmp_path / "projects").mkdir()
    service = ObjectiveService(DataRepository(tmp_path))
    service.create_project("example", "Example", "EX")
    write(service, OBJECTIVES)
    return service


def path(service):
    return service.repository.folder / "projects" / "example" / "objectives.yaml"


def write(service, text):
    path(service).write_text(text, encoding="utf-8", newline="\n")


def read(service):
    return path(service).read_bytes().decode("utf-8")


def refuses(service, error, operation, *arguments, **options):
    """Run an operation that must fail and leave the file alone."""
    before = read(service)
    with pytest.raises(error) as raised:
        operation("example", *arguments, **options)
    assert read(service) == before
    return str(raised.value)


# Creating a project


def test_created_project_can_be_filled(service):
    service.create_project("new", "New project", "NEW", "Why it exists")
    change = service.add_objective("new", {"title": "First"})

    folder = service.repository.folder / "projects" / "new"
    assert (folder / "project.yaml").read_text() == (
        "name: New project\ndescription: Why it exists\nid_prefix: NEW\n"
    )
    assert (folder / "objectives.yaml").read_text() == (
        "objectives:\n  - id: NEW-1\n    title: First\n"
    )
    assert change.objective_id == "NEW-1"


@pytest.mark.parametrize("name", ["", "../up", "a b", "-x", "example"])
def test_project_name_must_be_new_and_safe(service, name):
    with pytest.raises(StorageError):
        service.create_project(name, "Title", "AB")


def test_invalid_project_creates_nothing(service):
    with pytest.raises(InvalidDataError, match="id_prefix"):
        service.create_project("new", "Title", "lower")
    assert service.repository.project_names() == ["example"]


# Adding


def test_add_below_a_parent(service):
    change = service.add_objective(
        "example",
        {
            "spent": 0.0,
            "estimated": 3.0,
            "relevant": "Line one\nLine two",
            "measurable": ["At least 90%: done", "Two"],
            "title": "New: one",
        },
        "EX-1",
    )

    assert change.objective_id == "EX-5"
    assert change.file.document.by_id()["EX-5"].hours.estimated == 3
    new = """\
        # still to be discussed

      - id: EX-5
        title: 'New: one'
        measurable:
          - 'At least 90%: done'
          - Two
        relevant: |-
          Line one
          Line two
        hours:
          spent: 0
          estimated: 3
"""
    assert read(service) == OBJECTIVES.replace(
        "        # still to be discussed\n", new.replace(
            "          spent: 0\n          estimated: 3\n",
            "          estimated: 3\n          spent: 0\n",
        )
    )


def test_add_root(service):
    service.add_objective("example", {"title": "New"})

    new = "    title: Four\n\n  - id: EX-5\n    title: New\n"
    assert read(service) == OBJECTIVES.replace("    title: Four\n", new)


def test_first_child_turns_a_leaf_into_a_parent(service):
    change = service.add_objective("example", {"title": "New"}, "EX-3")

    assert change.dropped_estimate == 4
    old = "        hours:\n          estimated: 4   # a guess\n"
    new = "        children:\n          - id: EX-5\n            title: New\n"
    comment = "        # still to be discussed\n"
    assert read(service) == OBJECTIVES.replace(old, "").replace(comment, comment + new)


def test_comments_at_the_end_of_the_file_stay(service):
    end = "# The end\n        # indented by mistake\n"
    write(service, "objectives:\n  - id: EX-1\n    title: A\n    hours:\n      estimated: 1\n" + end)
    service.add_objective("example", {"title": "B"}, "EX-1")

    assert read(service).endswith("        title: B\n" + end)


def test_no_child_below_a_leaf_with_spent_hours_or_completed(service):
    assert "spent" in refuses(
        service, EditError, service.add_objective, {"title": "New"}, "EX-2"
    )
    service.complete("example", "EX-4")
    refuses(service, EditError, service.add_objective, {"title": "New"}, "EX-4")
    refuses(service, EditError, service.move_objective, "EX-3", "EX-4")


@pytest.mark.parametrize("text", ["objectives: []\n", "objectives:\n", "{}\n"])
def test_add_to_an_empty_document(service, text):
    write(service, text)
    service.add_objective("example", {"title": "New"})

    assert read(service) == "objectives:\n  - id: EX-1\n    title: New\n"


def test_add_without_title_is_refused(service):
    message = refuses(service, InvalidDataError, service.add_objective, {})
    assert "title" in message


# Editing


def test_edit_changes_only_the_given_fields(service):
    service.edit_objective(
        "example", "EX-2", {"title": "Second", "relevant": "Short", "estimated": 8.0}
    )

    expected = OBJECTIVES.replace("title: Two", "title: Second")
    expected = expected.replace(
        "relevant: |\n          First line\n\n          Second line", "relevant: Short"
    )
    assert read(service) == expected.replace("estimated: 5", "estimated: 8")


def test_edit_adds_fields_in_their_usual_place(service):
    service.edit_objective(
        "example", "EX-3", {"achievable": "Yes", "specific": "It", "spent": 1.5}
    )

    expected = OBJECTIVES.replace(
        "title: Three\n", "title: Three\n        specific: It\n"
    )
    expected = expected.replace(
        "# first\n", "# first\n        achievable: Yes\n"
    )
    guess = "estimated: 4   # a guess\n"
    assert read(service) == expected.replace(guess, guess + "          spent: 1.5\n")


def test_edit_replaces_a_list(service):
    service.edit_objective("example", "EX-3", {"measurable": ["x", "y"]})

    assert read(service) == OBJECTIVES.replace(
        "          - a target   # first\n", "          - x\n          - y\n"
    )


def test_empty_value_clears_a_field(service):
    service.edit_objective("example", "EX-1", {"specific": " "})
    service.edit_objective("example", "EX-3", {"measurable": []})

    expected = OBJECTIVES.replace("    specific: Something\n", "")
    assert read(service) == expected.replace(
        "        measurable:\n          - a target   # first\n", ""
    )


@pytest.mark.parametrize(
    ("objective_id", "fields", "error"),
    [
        ("EX-1", {"estimated": 3.0}, InvalidDataError),
        ("EX-2", {"estimated": -1.0}, InvalidDataError),
        ("EX-2", {"spent": float("inf")}, InvalidDataError),
        ("EX-2", {"title": ""}, InvalidDataError),
        ("EX-2", {"id": "EX-9"}, EditError),
        ("EX-2", {"completed": True}, EditError),
        ("EX-9", {"title": "x"}, EditError),
    ],
)
def test_invalid_edit_is_refused(service, objective_id, fields, error):
    refuses(service, error, service.edit_objective, objective_id, fields)


# Moving


def test_move_takes_its_own_comments_along(service):
    service.move_objective("example", "EX-3", "EX-4")

    start = OBJECTIVES.index("      # About three\n")
    end = OBJECTIVES.index("\n  # About four\n")
    moved = OBJECTIVES[start:end]
    expected = OBJECTIVES.replace("\n" + moved, "").replace(
        "    title: Four\n", "    title: Four\n    children:\n" + moved
    )
    assert read(service) == expected


def test_move_to_root_keeps_block_text(service):
    change = service.move_objective("example", "EX-2")

    document = change.file.document
    assert [objective.id for objective in document.objectives] == ["EX-1", "EX-4", "EX-2"]
    assert document.objectives[2].relevant == "First line\n\nSecond line"
    assert "\n  # About two\n  - id: EX-2\n    title: Two\n" in read(service)


def test_move_keeps_comments_with_little_indentation(service):
    inside = "        title: Two\n"
    write(service, OBJECTIVES.replace(inside, inside + "# to the left\n"))
    service.move_objective("example", "EX-2", "EX-4")

    assert read(service).count("# to the left\n") == 1


def test_moving_the_last_child_away_leaves_a_leaf(service):
    service.move_objective("example", "EX-2", "EX-4")
    change = service.move_objective("example", "EX-3", "EX-4")

    assert change.file.document.by_id()["EX-1"].is_leaf
    assert read(service).count("children:") == 1


@pytest.mark.parametrize("parent_id", ["EX-1", "EX-3"])
def test_cannot_move_below_itself(service, parent_id):
    message = refuses(service, EditError, service.move_objective, "EX-1", parent_id)
    assert "below itself" in message


def test_move_to_unknown_parent_is_refused(service):
    refuses(service, EditError, service.move_objective, "EX-2", "EX-9")


# Removing


def test_remove_takes_only_its_own_comments(service):
    service.remove_objective("example", "EX-2")

    start = OBJECTIVES.index("      # About two\n")
    end = OBJECTIVES.index("      # About three\n")
    assert read(service) == OBJECTIVES[:start] + OBJECTIVES[end:]


def test_remove_with_children_needs_confirmation(service):
    message = refuses(service, EditError, service.remove_objective, "EX-1")
    assert "2 objective(s)" in message

    service.remove_objective("example", "EX-1", with_children=True)
    start, end = OBJECTIVES.index("  # About one"), OBJECTIVES.index("  # About four")
    assert read(service) == OBJECTIVES[:start] + OBJECTIVES[end:]


def test_remove_last_objective(service):
    write(service, "objectives:\n  - id: EX-1\n    title: One\n")
    change = service.remove_objective("example", "EX-1")

    assert change.file.document.objectives == []
    assert read(service) == "objectives:\n"


# Completion and hours


def test_complete_and_reopen(service):
    service.complete("example", "EX-2")
    completed = OBJECTIVES.replace("completed: false", "completed: true")
    assert read(service) == completed

    service.complete("example", "EX-2")
    assert read(service) == completed

    service.reopen("example", "EX-2")
    assert read(service) == OBJECTIVES


def test_complete_without_completed_field(service):
    service.complete("example", "EX-4")

    title = "    title: Four\n"
    assert read(service) == OBJECTIVES.replace(title, title + "    completed: true\n")


def test_spent_hours_are_added(service):
    service.add_spent_hours("example", "EX-2", 0.1)
    change = service.add_spent_hours("example", "EX-2", 0.2)
    assert change.file.document.by_id()["EX-2"].hours.spent == 2.3

    service.add_spent_hours("example", "EX-2", 0.7)
    assert read(service) == OBJECTIVES.replace("spent: 2}", "spent: 3}")


def test_first_spent_hours_on_a_leaf_without_hours(service):
    service.add_spent_hours("example", "EX-4", 1)

    title = "    title: Four\n"
    hours = "    hours:\n      spent: 1\n"
    assert read(service) == OBJECTIVES.replace(title, title + hours)


@pytest.mark.parametrize("hours", [0, -1, float("nan")])
def test_spent_hours_must_be_positive(service, hours):
    refuses(service, EditError, service.add_spent_hours, "EX-2", hours)


def test_parents_have_no_own_completion_or_hours(service):
    refuses(service, EditError, service.complete, "EX-1")
    refuses(service, EditError, service.reopen, "EX-1")
    refuses(service, EditError, service.add_spent_hours, "EX-1", 1)


# Other layouts


def test_lists_without_indentation_keep_their_style(service):
    write(
        service,
        "objectives:\n- id: EX-1\n  title: One\n  measurable:\n  - a\n  children:\n"
        "  - id: EX-2\n    title: Two\n    measurable:\n    - b\n- id: EX-3\n  title: X\n",
    )
    service.edit_objective("example", "EX-2", {"measurable": ["c", "d"]})
    service.move_objective("example", "EX-3", "EX-2")
    service.add_objective("example", {"title": "New"})

    assert read(service) == (
        "objectives:\n- id: EX-1\n  title: One\n  measurable:\n  - a\n  children:\n"
        "  - id: EX-2\n    title: Two\n    measurable:\n    - c\n    - d\n    children:\n"
        "    - id: EX-3\n      title: X\n- id: EX-4\n  title: New\n"
    )


def test_objectives_in_short_form_get_lines_of_their_own(service):
    write(
        service,
        "objectives: [{id: EX-1, title: One, children: [{id: EX-2, title: Two}]}]\n",
    )
    service.move_objective("example", "EX-2")

    assert read(service) == (
        "objectives:\n  - id: EX-1\n    title: One\n  - id: EX-2\n    title: Two\n"
    )


def test_field_next_to_the_dash_can_be_removed(service):
    write(service, "objectives:\n  - hours:\n      estimated: 1\n    id: EX-1\n    title: A\n")
    service.add_objective("example", {"title": "B"}, "EX-1")

    assert read(service) == (
        "objectives:\n  - id: EX-1\n    title: A\n    children:\n"
        "      - id: EX-2\n        title: B\n"
    )


# Many edits in a row


@pytest.mark.parametrize("seed", range(5))
def test_comments_stay_with_their_objective(service, seed):
    """Random edits: every comment stays right above the objective it is about."""
    write(service, "# Top\nobjectives: []\n# Bottom\n")
    choose = random.Random(seed)
    titles = {}

    for step in range(40):
        ids = list(titles)
        parent_id = choose.choice([*ids, ""])
        operation = choose.choice(["add", "add", "move", "remove", "edit", "spend"])
        try:
            if operation == "add" or not ids:
                new = service.add_objective("example", {"title": f"T{step}"}, parent_id)
                titles[new.objective_id] = f"T{step}"
                line = re.compile(rf"^( *)- id: {new.objective_id}$", re.MULTILINE)
                comment = rf"\n\1# About T{step}\n\g<0>"
                write(service, line.sub(comment, read(service)))
            elif operation == "move":
                service.move_objective("example", choose.choice(ids), parent_id)
            elif operation == "remove":
                service.remove_objective("example", choose.choice(ids))
            elif operation == "edit":
                fields = {"specific": choose.choice(["a", "a\nb", ""]), "estimated": 2.0}
                service.edit_objective("example", choose.choice(ids), fields)
            else:
                service.add_spent_hours("example", choose.choice(ids), 1)
        except (EditError, InvalidDataError) as error:
            assert "layout" not in str(error)

        text = read(service)
        left = service.repository.load_objectives("example").document.by_id()
        titles = {key: title for key, title in titles.items() if key in left}
        assert text.startswith("# Top\nobjectives:") and text.endswith("# Bottom\n")
        assert text.count("# About") == len(titles)
        for key, title in titles.items():
            assert re.search(rf"^( *)# About {title}\n\1- id: {key}$", text, re.MULTILINE)
