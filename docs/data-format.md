# Data format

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

## Rules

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

## Layout

Saving keeps comments, field order, quotes, blank lines and block texts (`>` and
`|`). It does even out the rest of the layout: indentation and spacing become
uniform, and plain text spread over several lines is joined into one. Use `>` or
`|` for longer texts. The rare `%YAML` line, and anything after a `...` line, is
not kept.

A comment belongs to an objective when it stands directly above it, or is indented
deeper than its dash. It moves and disappears together with that objective. An edit
that cannot be made safely because of an unusual layout is refused.

## Totals

For every objective the engine calculates:

- estimated and spent hours: the leaf's own, or the sum of the children;
- remaining hours: for an open leaf, estimated minus spent with a minimum of 0;
  for a completed leaf, 0; for a parent, the sum of the children;
- completion: the number of completed leaves out of all leaves below it.

Leaves without an estimate count as 0 hours and are reported next to the total,
so that an incomplete sum is recognisable. Totals are never written to the file.
