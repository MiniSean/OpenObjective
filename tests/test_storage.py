import os

import pytest

from openobjective.storage import DataRepository, StorageError, find_data_folder
from openobjective.validation import InvalidDataError

# Written the way a person might: comments, quotes, blank lines and block texts.
OBJECTIVES = """\
# Goals for the first release

objectives:
  # The main goal
  - id: parent
    title: "Release: the first one"   # quoted because of the colon
    relevant: |
      Replaces scattered notes.

      Useful for every project.
    children:

      # Start here
      - id: leaf
        title: 'Café ≥ 90%'
        hours: {estimated: 6.50, spent: 2}   # short form
# The end
"""


@pytest.fixture
def repository(tmp_path):
    project = tmp_path / "projects" / "example"
    project.mkdir(parents=True)
    (project / "project.yaml").write_text("name: Example\n")
    (project / "objectives.yaml").write_text(OBJECTIVES, encoding="utf-8", newline="\n")
    return DataRepository(tmp_path)


@pytest.fixture
def path(repository):
    return repository.folder / "projects" / "example" / "objectives.yaml"


def read(path):
    return path.read_bytes().decode("utf-8")


def lines_with_problems(repository):
    with pytest.raises(InvalidDataError) as error:
        repository.load_objectives("example")
    return [problem.line for problem in error.value.problems]


def test_data_folder_is_chosen_in_order(tmp_path, monkeypatch):
    for name in ("option", "variable", "current"):
        (tmp_path / name / "projects").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "current")
    variable = {"OPENOBJECTIVE_DATA": str(tmp_path / "variable")}

    assert find_data_folder(str(tmp_path / "option"), variable).name == "option"
    assert find_data_folder("", variable).name == "variable"
    assert find_data_folder("", {}).name == "current"
    with pytest.raises(StorageError, match="no 'projects' folder"):
        find_data_folder(str(tmp_path), {})


def test_settings_are_optional(repository):
    assert repository.load_settings().default_project is None

    (repository.folder / "config").mkdir()
    settings = repository.folder / "config" / "settings.yaml"
    settings.write_text("default_project: example\n")
    assert repository.load_settings().default_project == "example"


def test_unknown_project_is_refused(repository):
    with pytest.raises(StorageError, match="Projects: example"):
        repository.load_objectives("other")


def test_saving_an_unchanged_document_keeps_it_identical(repository, path):
    repository.save_objectives(repository.load_objectives("example"))

    assert read(path) == OBJECTIVES


def test_missing_ids_are_added_and_kept(repository, path, monkeypatch):
    ids = iter(["first", "second"])
    monkeypatch.setattr("openobjective.ids.new_id", lambda: next(ids))
    path.write_text("objectives:\n  - title: One\n  - title: Two\n", newline="\n")

    assert repository.load_objectives("example").assigned_ids == ("first", "second")
    assert read(path) == (
        "objectives:\n  - id: first\n    title: One\n  - id: second\n    title: Two\n"
    )
    assert repository.load_objectives("example").assigned_ids == ()


def test_document_with_errors_is_left_alone(repository, path):
    text = "objectives:\n  - title: No id yet\n    completed: 1\n    titel: Typo\n"
    path.write_text(text, newline="\n")

    assert lines_with_problems(repository) == [3, 4]
    assert read(path) == text


def test_invalid_yaml_is_reported_with_its_line(repository, path):
    path.write_text("objectives:\n  - title: One: two\n")

    assert lines_with_problems(repository) == [2]


def test_document_with_errors_is_not_saved(repository, path):
    file = repository.load_objectives("example")
    file.data["objectives"][0]["completed"] = True

    with pytest.raises(InvalidDataError):
        repository.save_objectives(file)
    assert read(path) == OBJECTIVES


def test_interrupted_save_leaves_the_original(repository, path, monkeypatch):
    file = repository.load_objectives("example")
    file.data["objectives"][0]["title"] = "Changed"

    def fail(*arguments):
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(OSError, match="disk full"):
        repository.save_objectives(file)

    assert read(path) == OBJECTIVES
    assert len(list(path.parent.iterdir())) == 2  # No temporary file left.


# Bugs found before


def test_comments_above_a_document_start_are_kept(repository, path):
    text = "# About this file\n---\nobjectives:\n  - id: one\n    title: One\n"
    path.write_text(text, newline="\n")
    repository.save_objectives(repository.load_objectives("example"))

    assert read(path) == text


def test_save_waits_for_a_file_in_use(repository, path, monkeypatch):
    file = repository.load_objectives("example")
    file.data["objectives"][0]["title"] = "Changed"
    replace = os.replace
    denials = [PermissionError("in use"), PermissionError("in use")]

    def denied_twice(*arguments):
        if denials:
            raise denials.pop()
        replace(*arguments)

    monkeypatch.setattr(os, "replace", denied_twice)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    repository.save_objectives(file)

    assert "Changed" in read(path)
