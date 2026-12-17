import json

import pytest
from pypdf import PdfReader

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


def test_result_is_shown_once_there_is_one(run):
    run("project", "add", "thesis", "My thesis")
    run("add", "Determine whether the coating reduces wear", "--estimated", "8")
    assert "Result:" not in run("show", "aaa")
    assert ", result:" not in run("validate")

    run("edit", "aaa", "--result", "No: wear is equal within the error")
    run("complete", "aaa")
    assert run("show", "aaa").endswith(
        "\nResult:\n  No: wear is equal within the error\n"
    )


def test_dependencies_and_side_objectives(run):
    run("project", "add", "thesis", "My thesis")
    run("add", "Draft methods", "--estimated", "8")
    run("add", "Make figures", "--depends-on", "aa", "--estimated", "4")
    run("add", "Compare fonts", "--side", "--estimated", "2")

    assert "\nNeeds:\n  aaa Draft methods\n" in run("show", "abb")
    assert "\nNeeded by:\n  abb Make figures\n" in run("show", "aaa")
    assert run("show").startswith(
        "My thesis (0 of 14 h spent, 14 h left, 0 of 3 completed; "
        "2 h left on side objectives)\n"
    )
    assert "needed by abb 'Make figures'" in run("remove", "aaa", status=1)

    run("edit", "abb", "--depends-on", "")
    run("edit", "bbb", "--no-side")
    run("remove", "aaa")
    assert "side" not in run("show")


def test_report(run, tmp_path):
    run("project", "add", "thesis", "My thesis")
    run("add", "Draft methods", "--estimated", "8", "--measurable", "σ → 0")
    run("add", "Make figures", "--estimated", "2")
    run("complete", "abb")

    def pages():
        assert run("report", "--date", "2026-03-02").startswith("Saved ")
        reader = PdfReader(tmp_path / "reports" / "thesis-2026-03-02.pdf")
        return [page.extract_text() for page in reader.pages]

    overview, descriptions = pages()
    assert "1 of 2 objectives completed." in overview
    assert "Completed objectives" in descriptions
    assert "σ → 0" in descriptions

    schedule = tmp_path / "projects" / "thesis" / "schedule.yaml"
    schedule.write_text("start: 2026-03-02\nhours_per_week: 10\n", encoding="utf-8")
    overview, planning, descriptions = pages()
    assert "planned to end on 5 March 2026" in overview
    assert "Planning, 2 March 2026 to 17 July 2026" in planning
    assert "planned 2 March to 5 March 2026" in descriptions

    schedule.write_text("start: 2026-03-02\n", encoding="utf-8")
    assert "hours_per_week" in run("validate", status=1)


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
