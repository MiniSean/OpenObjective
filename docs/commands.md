# Commands

Run `openobjective COMMAND --help` for all options of a command.

| Command | Purpose |
| --- | --- |
| `project add NAME TITLE` | Create a project. `NAME` becomes its folder name |
| `project list` | List the projects |
| `show [ID]` | Show all objectives with totals, or one objective in full |
| `add TITLE` | Add an objective, below another one with `--parent ID` |
| `edit ID` | Change fields, such as `--title`, `--estimated` or `--result`. `""` clears a text |
| `move ID` | Move an objective and all below it, to `--parent ID` or `--root` |
| `remove ID` | Remove an objective. Needs `--with-children` if it has any |
| `complete ID`, `reopen ID` | Flag a leaf as completed, or not |
| `spend ID HOURS` | Add spent hours to a leaf |
| `report` | Make a PDF to read or share. See [below](#report) |
| `validate` | List the errors and warnings of all projects |
| `schema` | Print the JSON Schema of `objectives.yaml`, with all field descriptions |

## Which objective

The first characters of an id are enough, as long as no other id in the project
starts with them.

`--measurable` holds one target. Repeat it for more targets; together they replace the
existing ones. `--depends-on` works the same way, with the id of one objective.

`--side` and `--no-side` say whether a root objective is a side objective.

## Report

`openobjective report` makes a PDF of one project with three parts: an overview, a
planning, and a description of every leaf. It needs an extra package:

```
pip install "openobjective[report]"
```

| Option | Default |
| --- | --- |
| `--output FILE` | `reports/PROJECT-DATE.pdf` in the data folder |
| `--date YYYY-MM-DD` | Today. The hours left are planned from this day |

An existing report with the same name is replaced. The planning is only there when the
project has a [schedule](data-format.md#schedule). Numbers such as 2.1.3 are made for each
report and change when objectives are moved. To find an objective again, use the id below
its description.

A report contains the objectives in full. It can always be made again, so add
`reports/` to `.gitignore` in the data repository.

## Which data

The data folder is the one given with `--data`, else the one in the environment
variable `OPENOBJECTIVE_DATA`, else the current folder. It must contain a `projects`
folder.

The project is the one given with `--project`, else `default_project` in
`config/settings.yaml`, else the only project there is. `validate` checks all projects
unless one is given.

## Use in scripts

`show` and `validate` print JSON with `--json`. Commands return 0 on success, 1 on
failure and 2 for wrong usage. `validate` fails on errors, not on warnings. Error
messages go to standard error.
