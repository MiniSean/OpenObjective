# Implementation plan

Plan for the first version of the OpenObjective engine, derived from
[requirements.md](requirements.md).

## Decisions

| Topic | Decision |
| --- | --- |
| Storage | One YAML document per project, with the objective tree as nested `children` |
| Measurable | Text targets with a metric and a goal. The user flags completion; the engine never evaluates the metrics |
| Hours | Estimated and spent hours per leaf, both summed up the tree |
| Interface | Python library with a thin command-line interface (CLI) |
| Ids | Short random texts without meaning, made by the engine |
| Missing values | Models avoid `None`: a missing value is empty text, an empty list or 0. `None` is only used when "no value" means something those cannot express |
| Version control | The engine only reads and writes files. Committing is left to the user |

## Data format

The data repository looks like this:

```
config/settings.yaml               Personal settings, such as the default project
projects/<project>/project.yaml    Project configuration
projects/<project>/objectives.yaml Objectives of that project
```

`project.yaml`:

```yaml
name: Example project
description: Shows the format
```

`objectives.yaml`:

```yaml
objectives:
  - id: k7m2qx9d
    title: Publish the first release
    specific: The engine can be installed and used for daily tracking
    relevant: Replaces scattered notes
    children:
      - id: b4tn8wej
        title: Cover the storage layer with tests
        specific: Loading, saving and editing are tested
        measurable:
          - At least 90% line coverage of the storage module
          - All tests pass on Windows and Linux
        achievable: The module is small and has no external services
        relevant: Data loss would make the tool useless
        hours:
          estimated: 6
          spent: 2
        completed: false
```

### Rules

An objective with children is a parent; one without is a leaf. This is never
stored, only read from the structure.

| Field | Leaf | Parent |
| --- | --- | --- |
| `id` | Assigned by the engine | Assigned by the engine |
| `title` | Required | Required |
| `specific` | Expected | Expected |
| `measurable` | Expected, one or more targets | Optional; if absent, the completion of its children |
| `achievable` | Expected | Optional; if absent, follows from its children |
| `relevant` | Expected | Optional; if absent, follows from its children |
| `hours` | `estimated` expected, 0 means not estimated yet; `spent` defaults to 0 | Not allowed, always the sum of its children |
| `completed` | Set by the user, defaults to `false` | Not allowed, true when all children are completed |

What belongs in each SMART field is described once, in
[objective.py](../src/openobjective/models/objective.py). These descriptions are
part of the JSON Schema, so editors and LLMs see the same text.

Problems come in two levels:

- **Errors** mean the document is broken: invalid YAML, unknown fields, values of
  the wrong type, a missing title, malformed or duplicate ids, negative
  hours, or `hours`/`completed` on a parent. The engine refuses to save a
  document with errors.
- **Warnings** mean an objective is unfinished: an *expected* field is missing.
  Saving is allowed, so a tree can be written top-down and filled in later.

An id points at one objective, also after its title or place in the tree changes.
It is needed to say which objective a command is about, and to follow an objective
through the version history. It has no other meaning, so nothing depends on how it
looks.

Ids are short random texts, made by the engine. Anyone who adds an objective by
hand leaves the id out. The first command that loads the document adds one, saves
that and reports it. With billions of possible ids, two objectives never get the same
one in practice, not even across projects and branches or after a removal. Nothing has
to be counted or remembered for that.

### Layout

Saving keeps comments, field order, quotes, blank lines and block texts (`>` and
`|`). It does even out the rest of the layout: indentation and spacing become
uniform, and plain text spread over several lines is joined into one. Use `>` or
`|` for longer texts. The rare `%YAML` line, and anything after a `...` line, is
not kept.

A comment belongs to an objective when it stands directly above it, or is indented
deeper than its dash. It moves and disappears together with that objective. An edit
that cannot be made safely because of an unusual layout is refused.

### Totals

For every objective the engine calculates:

- estimated and spent hours: the leaf's own, or the sum of the children;
- remaining hours: for an open leaf, estimated minus spent with a minimum of 0;
  for a completed leaf, 0; for a parent, the sum of the children;
- completion: the number of completed leaves out of all leaves below it.

Leaves without an estimate count as 0 hours and are reported next to the total,
so that an incomplete sum is recognisable. Totals are never written to the file.

## Architecture

```
interfaces/cli.py   Parses commands, prints results. No logic.
        |
service.py          Operations: add, edit, move, remove, complete, ...
        |
        +-- ids.py          Assigns missing ids
        +-- rollup.py       Totals for the tree
        +-- validation.py   Errors and warnings
        +-- storage.py      Finds, loads and saves the YAML documents
        +-- editing.py      Changes objectives without disturbing the rest
        +-- yaml_text.py    Converts between YAML text and data
        |
models/             Objective, Hours, Project, Settings
```

Every interface goes through `service.py`. A later web API or LLM interface is
then another module in `interfaces/`, next to the CLI.

Dependencies:

- `ruamel.yaml`, because it keeps comments and field order when the engine edits
  a hand-written file;
- `pydantic`, for field validation and for generating a JSON Schema that editors
  and LLMs can use;
- `argparse` from the standard library for the CLI.

The data folder is taken from the `--data` option, then the
`OPENOBJECTIVE_DATA` environment variable, then the current folder.

## Milestones

Each milestone ends with passing tests. Tests use made-up example data only. They
cover core functionality, the edge cases that matter for it, and bugs found
before. They are kept few and are never random.

### 1. Models and validation (done)

- Models for objectives, hours, project configuration and settings.
- Validation with errors and warnings, each naming the objective and field.

*Done when* the example above is accepted and every rule in this plan has a test
for a document that breaks it.

### 2. Storage (done)

- Find the data folder, list projects, load and save documents.
- Save through a temporary file that replaces the original, so an interrupted
  write cannot damage the data.
- Report the line number for invalid YAML.
- Assign missing ids when a document is loaded and save them, with the id as the
  first field.

*Done when* loading and saving an unchanged document keeps its comments, field
order and values, and a failed save leaves the original intact.

### 3. Totals (done)

- Hours and completion for every level of the tree, and for the project as a
  whole.

*Done when* totals are correct for a tree of at least three levels, including
completed leaves, overspent leaves and leaves without an estimate.

### 4. Operations (done)

- Create a project.
- Add, edit, move and remove an objective.
- Complete and reopen a leaf; add spent hours to a leaf.
- Protective rules:
  - removing an objective that has children needs explicit confirmation;
  - an objective cannot move below itself;
  - the first child added below a leaf turns it into a parent. Its estimate is
    dropped and reported. If it has spent hours or is completed, the operation is
    refused, so that this information is not lost silently.
- New and moved objectives come last below their parent.

*Done when* every operation changes only the intended part of the file.

### 5. Command-line interface (done)

| Command | Purpose |
| --- | --- |
| `openobjective project add`, `project list` | Create and list projects |
| `openobjective show [ID]` | Show the tree, or one objective, with totals |
| `openobjective add`, `edit`, `move`, `remove` | Change the tree |
| `openobjective complete ID`, `reopen ID` | Flag completion |
| `openobjective spend ID HOURS` | Add spent hours |
| `openobjective validate` | List errors and warnings |
| `openobjective schema` | Print the JSON Schema of the objectives document |

The first characters of an id are enough when only one objective matches. Titles
are shown next to ids everywhere.

Every command uses the project given with `--project`, else `default_project` in
the settings, else the only project there is. `validate` checks all projects unless
one is given.

`show` and `validate` accept `--json` for use by scripts and LLMs. `validate`
returns a non-zero exit code when there are errors.

*Done when* a project can be created, filled, tracked and completed using only
the CLI.

### 6. Documentation and first real use

- Document the data format and the commands.
- Add templates for a new project and for an `AGENTS.md` that explains the format
  to LLMs working in a data repository.
- Set up the private data repository with a first project.

*Done when* an LLM that has only the data repository can add a valid objective,
checked with `openobjective validate`.

## Not in the first version

- Frontend and web API.
- A dedicated LLM interface. The Model Context Protocol (MCP) is the likely
  candidate; until then LLMs use the YAML files and the CLI.
- Evaluating metrics, deadlines, dated time logs and multiple users.
