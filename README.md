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
enough in a command, as long as no other id starts with them. Use
`openobjective --help` for all commands.

You can also edit `projects/<project>/objectives.yaml` by hand. Leave out the id
of a new objective, and run `openobjective validate` afterwards.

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
src/openobjective/templates/   Templates for objectives and projects
tests/                       Tests
```

## Development

Requires Python 3.11 or newer. In a virtual environment:

```
pip install -e ".[dev]"
pytest
```

## License

[GPL-3.0](LICENSE)
