# OpenObjective

Keep track of SMART objectives in version-controlled documents that both humans
and large language models can easily edit.

> Status: early development. Projects and objectives can be created,
> edited, checked and summed from Python, but there are no commands yet; see
> [docs/requirements.md](docs/requirements.md) for what is being built and
> [docs/implementation-plan.md](docs/implementation-plan.md) for how.

## Idea

- Objectives form a tree. Leaf objectives carry the full SMART description;
  parent objectives build on their children.
- *Time-bound* means actionable hours, not deadlines. A parent's hours are the
  sum of its children's hours.
- Each project has its own configuration and its own set of objectives.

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
