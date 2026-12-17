# Working with the objectives in this repository

This repository holds SMART objectives as YAML files. They are read and changed with
the `openobjective` command. The data is private: never send it to other services.

```
config/settings.yaml                Personal settings
projects/<project>/project.yaml     Name and description of a project
projects/<project>/objectives.yaml  Objectives of that project
```

## How to make a change

1. Look at the current state with `openobjective show`, and at the existing
   objectives in `objectives.yaml` for style and level of detail.
2. Run `openobjective schema` and read the field descriptions before you write or
   rewrite an objective. They say what belongs in each field.
3. Change the file directly, or use a command (`openobjective --help`). Change only
   what was asked, and keep the comments.
4. Run `openobjective validate`. Fix every error. Warnings mark unfinished
   objectives: fix those in the objectives you wrote, and leave the others.

Add `--project <project>` when the objective does not belong to the default project.

## Rules

- **Ids:** leave the `id` out of a new objective. `openobjective validate` writes one
  into the file, so read the file again afterwards. Never change, reuse or invent an id.
- **Leaves** (objectives without `children`) need every field in the example below.
- **Parents** need `title` and `specific`. They must not have `hours` or
  `completed`: both follow from their children.
- **Hours** are hours of focused work, never dates or durations. Do not make up an
  estimate or spent hours: ask the user, or leave them out.
- **Completed** is the user's decision. Only set it when the user says so.
- Do not invent facts, such as results, resources or people. Leave a field out when
  you do not know it, and tell the user. You may propose targets that the user did not
  give, but say which ones are yours.
- Do not commit unless the user asks.

## Example of a leaf

```yaml
- title: Measure the battery life of the prototype
  specific: >
    Measure how long the prototype runs on one charge, in normal use and in
    standby.
  measurable:
    - 5 full discharges recorded for each of the 2 modes
    - Spread between runs of the same mode is at most 10%
  achievable: >
    The prototype and a power meter are available. Standby runs take days, but
    need no attention.
  relevant: >
    The battery size has to be fixed before the casing can be ordered.
  hours:
    estimated: 8
```

Place it in the `objectives` list, or in the `children` list of its parent. Put text
that contains `: ` or ` #` in quotes or in a `>` block.
