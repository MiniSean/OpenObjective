---
name: objective-interview
description: >
  Interview the user to build, extend or restructure a tree of SMART objectives in an
  OpenObjective data repository (projects/<project>/objectives.yaml): read what exists,
  propose a structure, ask questions in rounds until structure, dependencies, tests,
  targets and hours are clear, then write, validate and review the file. Use this
  whenever the user wants to plan or replan a project with OpenObjective, shares a plan,
  a status update or a list of goals to turn into objectives, wants objectives grouped
  under long-term goals, or asks to be asked questions about their objectives, even if
  they do not name this skill. For one small change (a field, completing a leaf, adding
  spent hours) use the openobjective command directly instead.
---

# Interviewing a user for objectives

Users describe a project as a story: what they did, what they want, what depends on
what. A strong objective tree needs facts that only they have, such as which result
changes which decision, which resources exist, how many hours something takes. This skill
is the procedure for getting those facts with few, well-aimed questions, and for turning
them into a valid, consistent `objectives.yaml`.

Everything in `AGENTS.md` still holds: the field descriptions from `openobjective schema`,
the rules on ids, hours, dependencies, completed and invented facts, and the table of
weak objectives. This skill adds the order of work and the questions to ask.

The work takes several turns. Expect three question rounds: structure, details, hours.
Do not write the file before the structure is agreed. Rewriting a tree costs more than
one more question.

## 1. Prepare before asking

Gather what you can find yourself, so that every question is one the files cannot answer.

- Run `openobjective show`, read `objectives.yaml`, `schedule.yaml` and `project.yaml`,
  and run `openobjective schema`.
- If the project has its own code or documents nearby, and the user's story refers to
  them, read the parts that matter: what is implemented, which technique a piece of work
  uses, what is still missing. Searching a few names is usually enough. A question like
  "none of the existing algorithms is Bayesian; the closest is X, so should this be a new
  objective?" helps the user much more than "is there a Bayesian algorithm?".
- The data is private. Read it locally; never send it to another service.

## 2. Map the story and propose a skeleton

Put every item of the story either on an existing objective or on a new one, then show
the result as a compact tree before asking anything. A picture makes gaps and wrong
placements visible, and the user can answer against it.

```
0  Shared foundation                         (abc12345, re-scoped)
   ├ ✓ Build the library · Rename it
   └ Design the interface · Build it          ← moved here: both A and B use it
A  First long-term goal                       (new root)
   ├ ✓ Earlier prototype                      ← moved from 0
   ├ NEW Test whether the prototype ...
   └ NEW Determine whether ... (depends on the test above)
B  Second long-term goal                      (new root)
side: ...
```

Structural choices to make and then put to the user:

- **Long-term goals become root parents.** Work that several goals use, such as a
  shared language, tool or library, becomes its own root that the others depend on,
  not a parent of the goals.
- **An objective has one parent.** When work contributes to several goals, choose one
  home and connect the others with `depends_on` or a sentence in `relevant`. Say which
  home you chose and ask whether it is right.
- **A completed leaf that covers several results** may have to be split, for example
  when the user wants each technique as its own objective. Splitting needs the spent
  hours of each part. Keep the id on the part that other objectives depend on.
- **Implementation choices are not objectives.** Two variants of one method usually
  belong in one objective; ask if unsure.

## 3. Ask in rounds

Number the questions and group them by topic, so the user can answer "3. yes" and leave
some open. Each question must stand on its own: say briefly what you found that raised
it. Ask only what changes what you write.

Questions that are often needed:

| Topic | Ask |
| --- | --- |
| Placement | Where does X belong? Is Y an objective of its own, or a detail of Z? |
| Priority | Which goal comes first? (See the note on order below.) |
| Dependencies | Does B need the result of A, or only its code? Is A needed before B can start? |
| Conditional work | If test X answers no, do you still do Y? |
| Tests | What is compared, with which controls? What will you do after a yes, and after a no? |
| Targets and units | Per unit or in total? Generated or used? Bytes or bits? What threshold counts as met? |
| Resources | Is the equipment, data, access or person available? Is something waiting for a delivery? |
| External requirements | Does a target come from a grant or contract? Is there exact wording to match? |
| Status | Is this finished? Tested where: on paper, in simulation, in practice? |

Things to explain when they come up:

- **Order.** `openobjective report` plans the open leaves one after the other: first
  what dependencies require, then the order of the file. It works through one subtree
  before the next, so it cannot show goals worked on at the same time. The order of the
  roots in the file is therefore the priority. Ask for that order, and tell the user what
  the report will show.
- **Objectives that are only needed after a certain result.** `AGENTS.md` says to add
  them once the result is known. If the user wants them in the file now, let them depend
  on the test that decides, and say in `relevant` that they are dropped after the other
  answer.
- **Your own proposals.** You may propose targets, thresholds and durations, but label
  each one as yours, both in the question and in the final summary.

After each round, say in a few lines how you applied the answers. Then ask follow-ups only
for what is still unclear, or for inconsistencies the answers created.

Ask for **hours last**, once the leaves are stable, as one table:

| # | Parent | Leaf | Depends on | Hours |
| --- | --- | --- | --- | --- |
| 1 | A | Install ... | delivery of ... | |

Include the spent hours of each part of a split completed leaf, and list the existing open
leaves with their current estimates, so that the user can revise them. Never fill in an
hour yourself. Leave a leaf without hours and say so.

## 4. Write the file

New objectives have no id until `openobjective validate` gives them one, and
`depends_on` and `move` need ids. So write in passes:

1. **Text.** Change existing objectives in place, and add new ones as text, without
   ids. When a new parent should hold existing objectives, add the parent as a root for
   now. New leaves can go straight into a new parent.
2. **Ids.** Run `openobjective validate` and read the new ids from `openobjective show`.
3. **Structure.** `openobjective move ID --parent PARENT` moves an objective with
   everything below it, and appends it as the last child, so move them in the order they
   should appear. `--root` moves to the top level. This is much safer than re-indenting
   subtrees by hand.
4. **Dependencies.** `openobjective edit ID --depends-on A --depends-on B` sets the
   whole list; it replaces the existing one.
5. **Validate** again. Fix every error. The only warnings left should be hours or fields
   the user did not give.

Side effects to know:

- `move` removes the blank lines between moved objectives, and `edit` writes changed text
  as one long line instead of a `>` block. If the file used blank lines, restore them;
  mention the formatting change to the user.
- If a hook or policy refuses a write because of text that already exists in the file,
  do not rewrite the whole file. Change it with targeted edits and commands that leave
  that text untouched, and tell the user which text it was.
- For the parts of a split completed leaf, use the spent hours as the estimate unless the
  user says otherwise, and mention that any overrun of the original estimate is lost.
- Keep comments and ids, set `completed` only when the user says so, and do not commit
  unless asked.

## 5. Review the whole tree

Go through the structure more than once; every change can make another text wrong.

- `openobjective show`: do the totals per root look plausible?
- Print the planned order of the open leaves, and check it against the priorities the
  user gave:

  ```
  python scripts/work_order.py projects/<project>/objectives.yaml
  ```

  Run it with the Python in which `openobjective` is installed; the path is relative to
  this skill's folder.
- Check consistency:
  - `depends_on` agrees with what `achievable` says;
  - a parent's `specific` and `measurable` cover all its children, also after you added
    a child (for example "both questions" when there are now three);
  - text that names another objective, a device or an earlier result matches what the
    user said, for example not "already runs on hardware" when it has only been
    designed;
  - tests are phrased as "Determine whether", with building and testing as separate
    objectives;
  - no dates appear anywhere.

Finish with a short summary:

- a table of the roots with the hours left;
- what you assumed or proposed, so the user can confirm it;
- the questions that are still open;
- limits of the tool that matter for this plan, such as the sequential order.
