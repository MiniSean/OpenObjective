import json

import pytest

from openobjective.interfaces.cli import main


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    """Run a command in an empty data folder and return what it prints."""
    ids = iter(["aaa", "abb", "bbb"])
    monkeypatch.setattr("openobjective.service.new_id", lambda: next(ids))
    monkeypatch.delenv("OPENOBJECTIVE_DATA", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "projects").mkdir()

    def run(*arguments, status=0):
        assert main(arguments) == status
        output = capsys.readouterr()
        return output.out + output.err

    return run


def test_project_from_start_to_finish(run):
    run("project", "add", "thesis", "My thesis")
    run("add", "Finish chapter 3", "--specific", "Ready for review")
    run("add", "Draft methods", "--parent", "aaa", "--estimated", "8")
    run("add", "Make figures", "--parent", "aaa", "--measurable", "3 figures")
    run("edit", "bbb", "--estimated", "4")
    run("spend", "abb", "2.5")
    run("complete", "bbb")

    assert run("project", "list") == "thesis 'My thesis'\n"
    assert run("show") == (
        "My thesis (2.5 of 12 h spent, 5.5 h left, 1 of 2 completed)\n"
        "[ ] aaa Finish chapter 3 (2.5 of 12 h spent, 5.5 h left, 1 of 2 completed)\n"
        "    [ ] abb Draft methods (2.5 of 8 h spent, 5.5 h left)\n"
        "    [x] bbb Make figures (0 of 4 h spent, 0 h left)\n"
    )

    run("reopen", "bbb")
    run("move", "bbb", "--root")
    run("remove", "aaa", "--with-children")
    assert run("show") == (
        "My thesis (0 of 4 h spent, 4 h left)\n"
        "[ ] bbb Make figures (0 of 4 h spent, 4 h left)\n"
    )


def test_show_as_json(run):
    run("project", "add", "thesis", "My thesis")
    run("add", "Finish chapter 3")
    run("add", "Draft methods", "--parent", "aaa", "--estimated", "8")

    project = json.loads(run("show", "--json"))
    parent = json.loads(run("show", "aaa", "--json"))
    assert project["totals"]["estimated"] == 8
    assert project["objectives"] == [parent]
    assert "hours" not in parent  # A parent only has totals.
    assert parent["children"][0]["hours"] == {"estimated": 8, "spent": 0}


def test_first_characters_of_an_id_are_enough_if_unique(run):
    run("project", "add", "thesis", "My thesis")
    run("add", "One")
    run("add", "Two")

    assert run("complete", "ab") == "Completed abb 'Two'\n"
    message = run("complete", "a", status=1)
    assert "aaa 'One', abb 'Two'" in message


def test_project_is_chosen_by_option_or_settings(run, tmp_path):
    run("project", "add", "one", "First")
    run("project", "add", "two", "Second")
    assert "Choose a project" in run("show", status=1)

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.yaml").write_text("default_project: two\n")
    assert run("show").startswith("Second")
    assert run("show", "--project", "one").startswith("First")


def test_validate_fails_only_on_errors(run, tmp_path):
    run("project", "add", "thesis", "My thesis")
    run("add", "Unfinished")
    assert "warning: line 2, aaa 'Unfinished', specific" in run("validate")

    path = tmp_path / "projects" / "thesis" / "objectives.yaml"
    path.write_text("objectives:\n  - id: aaa\n    titel: Typo\n")
    assert "error: line 3, aaa, titel: Unknown field" in run("validate", status=1)
