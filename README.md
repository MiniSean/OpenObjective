# OpenObjective

Keep track of SMART objectives in version-controlled documents that both humans
and large language models can easily edit.

> Status: early development, but usable. See
> [docs/requirements.md](docs/requirements.md) for what is being built and
> [docs/implementation-plan.md](docs/implementation-plan.md) for how.

## Idea

- Objectives form a tree. Leaf objectives carry the full SMART description;
  parent objectives build on their children.
- *Time-bound* means actionable hours, not deadlines. A parent's hours are the
  sum of its children's hours.
- Each project has its own configuration and its own set of objectives.

## Usage

Run the commands in a data folder: a folder with a `projects` folder in it.

```
openobjective project add thesis "My thesis"
openobjective add "Finish chapter 3"
openobjective add "Draft the methods" --parent k7m --estimated 8
openobjective spend b4t 2.5
openobjective complete b4t
openobjective show
```

Every objective gets a random id, such as `k7m2qx9d`. Its first characters are
enough in a command, as long as no other id starts with them. All commands are
described in [docs/commands.md](docs/commands.md).

`openobjective report` makes a PDF with an overview, a planning and all descriptions.
It needs `pip install "openobjective[report]"`.

You can also edit `projects/<project>/objectives.yaml` by hand. Leave out the id
of a new objective, and run `openobjective validate` afterwards. The format is
described in [docs/data-format.md](docs/data-format.md).

## Setting up a data repository

Keep your objectives in a private repository of their own:

1. Create the folders `config` and `projects`.
2. Copy [AGENTS.md](src/openobjective/templates/AGENTS.md) into it. It tells LLMs how
   to work with the objectives. For Claude Code, add a `CLAUDE.md` with the line
   `@AGENTS.md`.
3. Copy the folder [skills/objective-interview](src/openobjective/templates/skills/objective-interview)
   to `.claude/skills/objective-interview` in it. This skill tells an LLM how to
   interview you when you plan or restructure a project: which questions to ask, in
   which order, and how to write and check the result.
4. Create a project with `openobjective project add`.
5. Optionally choose a default project in `config/settings.yaml`:
   `default_project: thesis`.
6. Add `reports/` to `.gitignore`. Reports can always be made again.

## Two repositories

| Repository | Visibility | Contains |
| --- | --- | --- |
| `OpenObjective` (this one) | public | Application code, templates, interfaces, data structures, documentation, tests |
| `OpenObjective-Data` | private | Objectives data and personal configuration, no application code |

Never commit personal objectives or configuration to this repository.

## Layout

```
docs/                        Documentation
src/openobjective/models/      Data structures
src/openobjective/interfaces/  Ways to interact with the engine
src/openobjective/report/      Contents and layout of the PDF report
src/openobjective/templates/   Templates for data repositories
tests/                       Tests
```

## Development

Requires Python 3.11 or newer. In a virtual environment:

```
pip install -e ".[dev]"
pytest
```

## License

[GPL-3.0](LICENSE). The report uses the DejaVu fonts, which have
[their own free licence](src/openobjective/report/pdf/fonts/LICENSE_DEJAVU).
