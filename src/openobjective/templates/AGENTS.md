# Working with the objectives in this repository

This repository holds SMART objectives as YAML files. They are read and changed with
the `openobjective` command. The data is private: never send it to other services.

```
config/settings.yaml                Personal settings
projects/<project>/project.yaml     Name and description of a project
projects/<project>/objectives.yaml  Objectives of that project
projects/<project>/schedule.yaml    Optional: start, hours per week and holidays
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

To plan several objectives with the user, such as a new project, the next phase or a new
structure, follow `.claude/skills/objective-interview/SKILL.md`: it says which questions to
ask, in which order, and how to write and check the result.

## Rules

- **Ids:** leave the `id` out of a new objective. `openobjective validate` writes one
  into the file, so read the file again afterwards. Never change, reuse or invent an id.
- **Leaves** (objectives without `children`) need every field in the example below.
- **Parents** need `title` and `specific`. They must not have `hours` or
  `completed`: both follow from their children.
- **Hours** are hours of focused work, never dates or durations. Do not make up an
  estimate or spent hours: ask the user, or leave them out.
- **Dependencies:** when an objective can only start after another one, list that one's id
  in `depends_on`. Keep it in agreement with what `achievable` says. Do not guess: ask
  when the order is not clear.
- **Side objectives:** give a root objective `side: true` when the project can reach its
  main goal without it.
- **Dates** never belong in an objective. `openobjective report` calculates them from
  the hours and `schedule.yaml`, in the order of the file. Its numbers, such as 2.1.3,
  change between reports: ask for the title or id when a number is not clear.
- **Completed** is the user's decision. Only set it when the user says so.
- Do not invent facts, such as results, resources or people. Leave a field out when
  you do not know it, and tell the user. You may propose targets that the user did not
  give, but say which ones are yours.
- Do not commit unless the user asks.

## Help the user with weak objectives

Compare what the user asks for with the field descriptions. If the objective is weak,
say briefly what is wrong and propose a better version. Ask before you change the
meaning of what the user wants. Look out for these signs:

| Sign | Better |
| --- | --- |
| The target is an effect that may not occur, such as "improve X with Y" | "Determine whether Y improves X", with targets for the evidence |
| Building something and testing its effect are one objective | Two objectives |
| A test does not say what happens after each answer | Ask: "What will you do differently after a yes or a no?" |
| Every answer leads to the same next step | Leave it out, or put it under a root objective with `side: true` |
| The objective is only needed after a certain result | Add it once that result is known |
| A target cannot be clearly met or not met | One metric with an absolute threshold |

When the user reports an outcome, offer to record it in `result`, also when it is
negative. Then check whether it changes which of the open objectives are still needed.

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
