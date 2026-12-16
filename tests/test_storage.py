import os

import pytest

from openobjective.storage import DataRepository, StorageError, find_data_folder
from openobjective.validation import InvalidDataError

PROJECT = "name: Example project\nid_prefix: EX\n"

# Written the way a person might: comments, quotes, blank lines and block texts.
OBJECTIVES = """\
# Goals for the first release
# Reviewed every month

objectives:
  # The main goal
  - id: EX-1
    title: "Release: the first one"   # quoted because of the colon
    specific: >
      The engine can be installed
      and used for daily tracking.

    relevant: |
      Replaces scattered notes.

      Useful for every project.
    children:

      # Start here
      - id: EX-2
        title: 'Cover storage with tests'
        specific: Café ≥ 90% \U0001f600
        measurable:
          - At least 90% line coverage of the storage module
        achievable: The module is small
        relevant: Data loss would make the tool useless
        hours: {estimated: 6.50, spent: 2}   # short form
        completed: false
# The end
"""


@pytest.fixture
def repository(tmp_path):
    (tmp_path / "projects" / "example").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "projects" / "example" / "project.yaml").write_text(PROJECT)
    return DataRepository(tmp_path)


@pytest.fixture
def path(repository):
    return repository.folder / "projects" / "example" / "objectives.yaml"


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def read(path):
    return path.read_bytes().decode("utf-8")


def error_from(load, *arguments):
    with pytest.raises(InvalidDataError) as error:
        load(*arguments)
    return error.value


# Finding the data folder


def test_data_folder_is_chosen_in_order(tmp_path, monkeypatch):
    for name in ("option", "variable", "current"):
        (tmp_path / name / "projects").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "current")
    variable = {"OPENOBJECTIVE_DATA": str(tmp_path / "variable")}

    assert find_data_folder(str(tmp_path / "option"), variable).name == "option"
    assert find_data_folder("", variable).name == "variable"
    assert find_data_folder("", {}).name == "current"


def test_folder_without_projects_is_refused(tmp_path):
    with pytest.raises(StorageError, match="no 'projects' folder"):
        find_data_folder(str(tmp_path), {})


# Projects and settings


def test_projects_are_folders_with_a_project_file(repository):
    (repository.folder / "projects" / "no-project-file").mkdir()
    (repository.folder / "projects" / ".gitkeep").touch()

    assert repository.project_names() == ["example"]
    assert repository.load_project("example").name == "Example project"


@pytest.mark.parametrize("name", ["missing", "", ".", "../projects/example"])
def test_unknown_project_is_refused(repository, name):
    with pytest.raises(StorageError, match="Projects: example"):
        repository.load_objectives(name)


def test_invalid_project_names_file_and_line(repository):
    path = repository.folder / "projects" / "example" / "project.yaml"
    write(path, "name: Example\nid_prefix: lower\n")
    error = error_from(repository.load_project, "example")

    assert error.source == str(path)
    assert [(p.line, p.field) for p in error.problems] == [(2, "id_prefix")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [("default_project: example\n", "example"), ("# nothing yet\n", None), ("", None)],
)
def test_settings(repository, text, expected):
    write(repository.folder / "config" / "settings.yaml", text)

    assert repository.load_settings().default_project == expected


def test_settings_file_is_not_required(repository):
    assert repository.load_settings().default_project is None


# Loading and saving


@pytest.mark.parametrize(
    "text",
    [
        OBJECTIVES,
        OBJECTIVES.replace("# Reviewed every month\n", "---  # start\n"),
        "---\nobjectives:\n  - id: EX-1\n    title: a\n",
        "objectives:\n- id: EX-1\n  title: a\n  children:\n  - id: EX-2\n    title: b\n",
        "objectives: []\n",
        "objectives:\n",
        "objectives:\n  - id: EX-1\n    title: " + "long " * 100 + "end\n",
    ],
    ids=["rich", "start", "only-start", "unindented", "empty", "blank", "long"],
)
def test_saving_an_unchanged_document_keeps_it_identical(repository, path, text):
    write(path, text)
    repository.save_objectives(repository.load_objectives("example"))

    assert read(path) == text


def test_an_edit_changes_only_its_own_line(repository, path):
    write(path, OBJECTIVES)
    file = repository.load_objectives("example")
    file.data["objectives"][0]["children"][0]["completed"] = True
    repository.save_objectives(file)

    assert read(path) == OBJECTIVES.replace("completed: false", "completed: true")
    document = repository.load_objectives("example").document
    assert document.objectives[0].children[0].completed


def test_windows_line_endings_and_byte_order_mark_are_accepted(repository, path):
    path.write_bytes(b"\xef\xbb\xbf" + OBJECTIVES.replace("\n", "\r\n").encode())

    assert repository.load_objectives("example").document.objectives[0].id == "EX-1"


# Assigning ids


def test_missing_ids_are_saved_as_first_field(repository, path):
    write(path, OBJECTIVES.replace("- id: EX-2\n        title", "- title"))
    file = repository.load_objectives("example")

    assert file.assigned_ids == ("EX-2",)
    assert file.document.objectives[0].children[0].id == "EX-2"
    assert read(path) == OBJECTIVES
    assert repository.load_objectives("example").assigned_ids == ()


def test_warning_lines_match_the_file_after_ids_are_added(repository, path):
    write(path, "objectives:\n  - title: a\n    specific: x\n    achievable:\n")
    warnings = repository.load_objectives("example").warnings

    lines = {p.field: p.line for p in warnings}
    assert read(path).splitlines()[lines["achievable"] - 1] == "    achievable:"


def test_file_with_errors_gets_no_ids(repository, path):
    text = "objectives:\n  - title: a\n    titel: b\n"
    write(path, text)
    error_from(repository.load_objectives, "example")

    assert read(path) == text


# Reporting lines


@pytest.mark.parametrize(
    ("old", "new", "line_with", "field"),
    [
        ("spent: 2", "spent: -2", "spent: -2", "hours.spent"),
        ("achievable:", "achievible:", "achievible:", "achievible"),
        ("id: EX-2", "id: EX-1", "      - id: EX-1", "id"),
        ("id: EX-2", "id: AB-2", "id: AB-2", "id"),
        ("- At least 90% line coverage of the storage module", '- ""', '- ""', "measurable.1"),
        ("        title: 'Cover storage with tests'\n", "", "id: EX-2", "title"),
    ],
)
def test_errors_name_the_line(repository, path, old, new, line_with, field):
    text = OBJECTIVES.replace(old, new)
    write(path, text)
    error = error_from(repository.load_objectives, "example")

    [line] = [n for n, line in enumerate(text.split("\n"), 1) if line_with in line]
    assert [(p.line, p.field) for p in error.problems] == [(line, field)]


def test_problems_are_listed_in_file_order(repository, path):
    write(path, "objectives:\n  - id: EX-1\n    completed: 1\n    title: 2\n")
    error = error_from(repository.load_objectives, "example")

    assert [p.line for p in error.problems] == [3, 4]


@pytest.mark.parametrize(
    ("content", "line"),
    [
        (b"objectives:\n  - title: a: b\n", 2),
        (b"---\nobjectives:\n  - title: [a\n", 4),
        (b"objectives:\n  - title: a\n    title: b\n", 3),
        (b"objectives:\n  - title: caf\xe9\n", 0),
        (b"objectives:\n  - title: a\x00b\n", 0),
    ],
    ids=["colon", "unclosed", "duplicate-key", "not-utf8", "control-character"],
)
def test_invalid_yaml_is_explained(repository, path, content, line):
    path.write_bytes(content)
    error = error_from(repository.load_objectives, "example")

    assert error.source == str(path)
    assert [p.line for p in error.problems] == [line]
    assert "Invalid YAML" in str(error)


def test_missing_objectives_file_is_explained(repository):
    with pytest.raises(StorageError, match="objectives.yaml does not exist"):
        repository.load_objectives("example")


# Failed saves


@pytest.mark.parametrize("failures", [2, 99])
def test_save_waits_for_a_file_in_use(repository, path, monkeypatch, failures):
    write(path, OBJECTIVES)
    file = repository.load_objectives("example")
    file.data["objectives"][0]["title"] = "Changed"
    replace, attempts = os.replace, []

    def sometimes_denied(*arguments):
        attempts.append(arguments)
        if len(attempts) <= failures:
            raise PermissionError("in use")
        replace(*arguments)

    monkeypatch.setattr(os, "replace", sometimes_denied)
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    if failures == 2:
        repository.save_objectives(file)
        assert 'title: "Changed"' in read(path)
    else:
        with pytest.raises(StorageError, match="in use"):
            repository.save_objectives(file)
        assert read(path) == OBJECTIVES
    assert len(list(path.parent.iterdir())) == 2


def test_document_with_errors_is_not_saved(repository, path):
    write(path, OBJECTIVES)
    file = repository.load_objectives("example")
    file.data["objectives"][0]["completed"] = True

    error_from(repository.save_objectives, file)
    assert read(path) == OBJECTIVES


@pytest.mark.parametrize("step", ["fsync", "replace"])
def test_interrupted_save_leaves_the_original(repository, path, monkeypatch, step):
    write(path, OBJECTIVES)
    file = repository.load_objectives("example")
    file.data["objectives"][0]["title"] = "Changed"

    def fail(*arguments):
        raise OSError("disk full")

    monkeypatch.setattr(os, step, fail)
    with pytest.raises(OSError, match="disk full"):
        repository.save_objectives(file)

    assert read(path) == OBJECTIVES
    assert sorted(p.name for p in path.parent.iterdir()) == [
        "objectives.yaml",
        "project.yaml",
    ]
