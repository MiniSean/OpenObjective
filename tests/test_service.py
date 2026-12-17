import pytest

from openobjective.editing import EditError
from openobjective.service import ObjectiveService
from openobjective.storage import DataRepository, StorageError
from openobjective.validation import InvalidDataError

START = """\
# Goals of this year

objectives:
  # About one
  - id: one
    title: One
    children:
"""
TWO = """\
      # About two
      - id: two
        title: Two
        relevant: |
          First line

          Second line
        hours: {estimated: 5, spent: 2}   # checked
        completed: false
"""
THREE = """\
      # About three
      - id: three
        title: Three   # short name
        measurable:
          - a target
        hours:
          estimated: 4
        # still to be discussed
"""
FOUR = """\
  # About four
  - id: four
    title: Four
"""
END = "# The end\n"
OBJECTIVES = START + TWO + "\n" + THREE + "\n" + FOUR + END


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setattr("openobjective.service.new_id", lambda: "new")
    (tmp_path / "projects").mkdir()
    service = ObjectiveService(DataRepository(tmp_path))
    service.create_project("example", "Example")
    write(service, OBJECTIVES)
    return service


def path(service):
    return service.repository.folder / "projects" / "example" / "objectives.yaml"


def write(service, text):
    path(service).write_text(text, newline="\n")


def read(service):
    return path(service).read_bytes().decode()


def test_create_project(service):
    service.create_project("other", "Other project", "Why it exists")

    project = service.repository.load_project("other")
    assert (project.name, project.description) == ("Other project", "Why it exists")
    assert service.repository.load_objectives("other").document.objectives == []


@pytest.mark.parametrize("name", ["example", "../outside"])
def test_project_name_must_be_new_and_safe(service, name):
    with pytest.raises(StorageError):
        service.create_project(name, "Title")


def test_add_below_a_parent(service):
    fields = {"title": "New: one", "relevant": "Line\nLine", "estimated": 3.0}
    change = service.add_objective("example", fields, "one")

    new = """
      - id: new
        title: 'New: one'
        relevant: |-
          Line
          Line
        hours:
          estimated: 3
"""
    assert change.objective.id == "new"
    assert read(service) == START + TWO + "\n" + THREE + new + "\n" + FOUR + END


def test_first_child_turns_a_leaf_into_a_parent(service):
    change = service.add_objective("example", {"title": "New"}, "three")

    three = THREE.replace("        hours:\n          estimated: 4\n", "")
    three += "        children:\n          - id: new\n            title: New\n"
    assert change.dropped_estimate == 4
    assert read(service) == START + TWO + "\n" + three + "\n" + FOUR + END


def test_edit_replaces_adds_and_clears_fields(service):
    fields = {"title": "Third", "specific": "It", "measurable": [], "spent": 1.0}
    service.edit_objective("example", "three", fields)

    three = """\
      # About three
      - id: three
        title: Third   # short name
        specific: It
        hours:
          estimated: 4
          spent: 1
        # still to be discussed
"""
    assert read(service) == START + TWO + "\n" + three + "\n" + FOUR + END


def test_move_takes_its_own_comments_along(service):
    service.move_objective("example", "three", "four")

    expected = START + TWO + "\n" + FOUR + "    children:\n" + THREE + END
    assert read(service) == expected


def test_remove_takes_only_its_own_comments(service):
    service.remove_objective("example", "three")

    assert read(service) == START + TWO + "\n" + FOUR + END


def test_complete_and_reopen(service):
    service.set_completed("example", "two", True)
    assert read(service) == OBJECTIVES.replace("completed: false", "completed: true")

    service.set_completed("example", "two", False)
    assert read(service) == OBJECTIVES


def test_spent_hours_are_added_without_rounding_noise(service):
    service.add_spent_hours("example", "two", 0.1)
    service.add_spent_hours("example", "two", 0.2)

    assert "spent: 2.3}" in read(service)


@pytest.mark.parametrize(
    ("operation", "arguments", "error"),
    [
        ("add_objective", ({"title": "New"}, "two"), EditError),  # has spent hours
        ("add_objective", ({},), InvalidDataError),  # has no title
        ("edit_objective", ("one", {"estimated": 3.0}), InvalidDataError),  # a parent
        ("edit_objective", ("two", {"id": "other"}), EditError),
        ("move_objective", ("one", "three"), EditError),  # below itself
        ("remove_objective", ("one",), EditError),  # has children, not confirmed
        ("set_completed", ("one", True), EditError),  # a parent
        ("set_completed", ("unknown", True), EditError),
        ("add_spent_hours", ("one", 1), EditError),  # a parent
        ("add_spent_hours", ("two", -1), EditError),
    ],
)
def test_refused_operation_changes_nothing(service, operation, arguments, error):
    with pytest.raises(error):
        getattr(service, operation)("example", *arguments)
    assert read(service) == OBJECTIVES


def test_other_list_styles_are_supported(service):
    write(service, "objectives:\n- id: a\n  title: A\n- id: b\n  title: B\n")
    service.move_objective("example", "b", "a")
    assert read(service) == (
        "objectives:\n- id: a\n  title: A\n  children:\n  - id: b\n    title: B\n"
    )

    write(service, "objectives: [{id: a, title: A}, {id: b, title: B}]\n")
    service.remove_objective("example", "a")
    assert read(service) == "objectives:\n  - id: b\n    title: B\n"


# Bugs found before


def test_first_objective_gets_normal_indentation(service):
    write(service, "objectives: []\n")
    service.add_objective("example", {"title": "New"})

    assert read(service) == "objectives:\n  - id: new\n    title: New\n"


def test_removing_the_first_objective_leaves_no_blank_line(service):
    service.remove_objective("example", "one", with_children=True)

    assert read(service) == "# Goals of this year\n\nobjectives:\n" + FOUR + END


def test_move_keeps_comments_with_little_indentation(service):
    two = TWO.replace("title: Two\n", "title: Two\n# to the left\n")
    write(service, START + two + END)
    service.move_objective("example", "two")

    assert "# to the left\n" in read(service)


def test_indented_comment_at_the_end_of_the_file_stays(service):
    start = "objectives:\n  - id: a\n    title: A\n    hours:\n      estimated: 1\n"
    end = END + "        # indented by mistake\n"
    write(service, start + end)
    service.add_objective("example", {"title": "New"}, "a")

    assert read(service).endswith("title: New\n" + end)
