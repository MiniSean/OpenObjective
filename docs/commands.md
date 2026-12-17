# Commands

Run `openobjective COMMAND --help` for all options of a command.

| Command | Purpose |
| --- | --- |
| `project add NAME TITLE` | Create a project. `NAME` becomes its folder name |
| `project list` | List the projects |
| `show [ID]` | Show all objectives with totals, or one objective in full |
| `add TITLE` | Add an objective, below another one with `--parent ID` |
| `edit ID` | Change fields, such as `--title` or `--estimated`. `""` clears a text |
| `move ID` | Move an objective and all below it, to `--parent ID` or `--root` |
| `remove ID` | Remove an objective. Needs `--with-children` if it has any |
| `complete ID`, `reopen ID` | Flag a leaf as completed, or not |
| `spend ID HOURS` | Add spent hours to a leaf |
| `validate` | List the errors and warnings of all projects |
| `schema` | Print the JSON Schema of `objectives.yaml`, with all field descriptions |

## Which objective

The first characters of an id are enough, as long as no other id in the project
starts with them.

`--measurable` holds one target. Repeat it for more targets; together they replace the
existing ones.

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
