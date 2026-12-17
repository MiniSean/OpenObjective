# Implementation plan: report

Plan for `openobjective report`, which turns the objectives of a project into one
compact document to read, print or share. The report is an output only: it is never
read back, and changing it does not change the objectives.

## Decisions

| Topic | Decision |
| --- | --- |
| Format | PDF. See [Choice of format](#choice-of-format) |
| Dates | Calculated from hours and a separate `schedule.yaml`. An objective never has a date |
| Dependencies | New optional field `depends_on` on an objective |
| Side objectives | New optional flag `side` on a root objective: part of the project, but not its focus |
| Numbers | Made for each report from the place in the tree, such as 2.1.3. Never stored, and never accepted by a command |
| Parents | Shown in the overview and the planning. Only leaves get a full description, because the description of a parent mostly repeats those of its children |
| Graph | One: the branches next to the overview. A separate map of the dependencies was tried and dropped, because the overview already tells the story |
| Sizes | Fixed. Text, rows and columns never shrink to fit; what does not fit continues on the next page |

## What the report contains

| Part | Page | Answers |
| --- | --- | --- |
| 1. Overview | Portrait | What are the objectives, how do they branch, how far are they? |
| 2. Planning | Landscape | When is each objective worked on, and when does the project end? |
| 3. Objectives | Portrait | What does each leaf objective say exactly? |

The same number, colour and symbol mean the same objective in every part.

### Visual language

| Element | Meaning |
| --- | --- |
| Colour | One per main root objective, used for everything below it |
| Grey, dashed line | A side objective |
| Filled station | Completed |
| Open station | Not started |
| Partly filled station | A parent with some leaves completed, or a leaf with spent hours |

Colour is never the only signal: numbers, line style and filling say the same, so the
report also works in black and white. The symbols of the planning are explained in its
own legend.

### Sizes

The sizes are the same in every report, whether it has 5 objectives or 100. They are
defined in one place. The font is a wide one, so these sizes read like 16, 10, 8.5 and 7
points in most others.

| Text | Size | Used for |
| --- | --- | --- |
| Title | 15 pt | Title of the report and of each part |
| Heading | 9 pt | Root objectives in the overview, titles of the descriptions |
| Text | 7.8 pt | Other objectives in the overview, descriptions, the summary |
| Small | 6.4 pt | Planning, field names, hours, column headings, ids, page footer |

| Layout | Size |
| --- | --- |
| Page | A4, portrait or landscape |
| Row in the overview | 5.5 mm for one line of text; a longer title takes more lines |
| Row in the planning | 4.2 mm, always one line; a longer title ends in "…" |
| Objective columns in the planning | 92 mm together |
| Week in the planning | 8.8 mm |

What that gives per page:

| Part | Per page |
| --- | --- |
| Overview | About 40 lines |
| Planning | 35 objectives and 20 weeks |

### 1. Overview

The title, the date, and one sentence with the totals: leaves completed, hours spent,
hours left (side objectives counted separately) and the expected end date.

Below it is one line per objective, with the graph on the left:

```
                                                      Needs   Spent / est.
 +-(o)  1      Build the prototype                              14 / 20 h    6 h left
 |   *  1.1    Choose the battery                                6 / 6 h     done
 |   *  1.2    Assemble the first unit                  1.1      8 / 8 h     done
 |   o  1.3    Write the assembly guide                 1.2      0 / 6 h     6 h left
 |
 +-( )  2      Determine the battery life                        0 / 12 h   12 h left
     o  2.1    Build the test setup                              0 / 4 h     4 h left
     o  2.2    Measure the battery life            1.2, 2.1      0 / 8 h     8 h left
```

- A root objective branches off the trunk. A parent below it branches off again, so
  the depth of the tree is visible without indenting the titles.
- Side objectives are listed last and are not connected to the trunk.
- The number links to the full description. A parent links to its first leaf.
- A longer overview continues on the next page, with the column headings repeated and the
  open branches drawn on. A root objective is never the last line of a page.

### 2. Planning

A table with one row per objective: number, title, hours, end date and a bar on a
calendar. "Hours" is spent plus left, so it is what the objective is expected to take.

A legend stands above the table on every page:

| Symbol | Meaning |
| --- | --- |
| Solid block | Completed |
| Faded block with dashed outline | In progress: hours spent, but not completed. The part for the spent hours is solid |
| Faded block | To do |
| Thin line with a diamond | A whole branch: from the start of its first objective to the end of its last one |
| Shaded weeks | No hours planned, such as a holiday |
| Red line | Date of the report |
| Dotted line | Target end date |

Below the legend, one line explains the part before the report date: "Order and hours of
completed work are real. The days are not recorded, so objectives are drawn back to
back."

**Calendar.** Every column is a week with five working days; weekends take no space. A
normal week of work therefore fills a column, and the length of a bar shows the hours,
unless it crosses a holiday or a week with other hours. At 20 hours a week, an objective of 4 hours is 1.8 mm wide. Bars have a minimum
width, so that the shortest ones stay visible.

**Several pages.** The sizes are fixed, so a large project is divided like a map over
several sheets:

```
                 weeks 1 - 20      weeks 21 - 40
rows  1 - 35     page 2            page 3
rows 36 - 70     page 4            page 5
```

- Every page is complete by itself: the title with the part it shows ("Planning, 28
  September to 14 February"), the legend, the calendar heading, and the number, title,
  hours and end date of each row.
- A page always has 20 weeks, also when the project is shorter, so a centimetre means the
  same on every page and in every report.
- A bar that continues on another page is open at that side.
- The rows are the same on every page with the same objectives, also when some have no bar
  in those weeks. Pages can then be laid next to each other.
- Pages without any bar are left out. The target end date is always in the summary of the
  overview, also when its page is left out.
- A root objective is never the last row of a page.

A project of 9 months takes 2 pages for every 35 rows, one of 3 years 8 pages.

### 3. Objectives

Three lists of leaves:

1. **Completed**, in the order of the overview.
2. **Open**, in the order of the planning, so the first one is the next one to do.
3. **Side objectives**, completed ones first.

Each leaf has:

```
 (o) 2 Determine the battery life ---- o 2.2                 <- way to its root
 2.2  Measure the battery life                     8 h left of 8 h
                                                   planned 26 to 31 March 2026
 Result       (only if there is one, first and highlighted)
 Specific     ...
 Measurable   - ...
 Achievable   ...
 Relevant     ...
 Needs        1.2 Assemble the first unit; 2.1 Build the test setup
 c4tn8wej     <- its id in small print, to find it in the file
```

A leaf is kept together on one page when it fits on one. Fields that are not filled in
are listed as such, so that a report of an unfinished project is still possible.

## Dates without deadlines

Time-bound means actionable hours in this project, not deadlines. That stays: hours say
how much work an objective is, and that does not change when a holiday is planned or
the project starts later. Dates depend on when someone works, so they belong to the
project and not to an objective.

```
objectives.yaml    What is needed, how many hours, what it depends on
        +
schedule.yaml      When the project runs, how many hours a week
        =
planning           Start and end date of every objective, calculated, never stored
```

### schedule.yaml

Optional, next to `project.yaml`. Without it the report has no planning and shows no
dates; everything else stays the same.

```yaml
start: 2026-03-02          # Required
hours_per_week: 10         # Required: focused hours, as in the estimates
target_end: 2026-04-30     # Optional: the date you would like to finish
periods:                   # Optional: holidays, breaks and weeks with other hours
  - first_day: 2026-03-18
    last_day: 2026-03-20
    hours_per_week: 0      # The default. Another number is a busy or quiet period
    title: Conference
```

One concept, `periods`, covers holidays, part-time weeks and a change of pace.

`hours_per_week` is the part of the working week that goes to this project. Someone with a
week of 40 hours who spends half of it here fills in 20. Projects that run in parallel each
have their own schedule with their own part of the week; the engine does not add them up.
Within a project, one objective is worked on at a time.

### Calculation

1. **Order.** Open leaves are placed back to back, in the order of the file. A leaf waits
   until everything it depends on is planned. A branch that has been started is continued
   before another one is, as far as its dependencies allow. Side objectives come after
   all others. To change the order, move objectives in the file; there is no second order
   to maintain.
2. **After the report date.** The hours left are placed on Monday to Friday, with a fifth
   of `hours_per_week` on each day.
3. **Before the report date.** The spent hours are spread evenly over the working days
   from `start` to the report date, without the periods of 0 hours. Completed leaves come
   first, back to back in the order of the file and their dependencies, then the spent
   part of the leaves in progress. After the report date, leaves in progress go first.
4. **Parents** run from the start of their first leaf to the end of their last leaf.

Example: the overview and the file above, with a report on Monday 16 March. 18 hours are
left, at 2 hours a day. 1.3 takes 16, 17 and, after the conference, 23 March. 2.1 takes
24 and 25 March, and 2.2 takes 26, 27, 30 and 31 March. The end is 31 March.

With a `target_end`, the report also says how many hours a week are needed to reach it.
Hours are never changed to make the plan fit.

| Situation | What the report does |
| --- | --- |
| Open leaf without an estimate | No bar. The summary says how many are not included |
| Open leaf with no hours left | Only the bar of the spent hours, and "used up" instead of an end date |
| Completed leaf without spent hours | A marker instead of a bar |
| Report date before `start` | Planning starts at `start` |
| Nothing open | The last spent hours end on the report date; no end date is predicted |

## Changes to the objectives format

Both fields describe the objective itself, so they belong in `objectives.yaml`. Files
without them stay valid.

### depends_on

```yaml
- id: c4tn8wej
  title: Measure the battery life
  depends_on: [k7m2qx9d, b3hp5rva]
```

- A list of ids in the same project, of leaves or parents. Depending on a parent means
  depending on all leaves below it. A dependency of a parent holds for all its leaves.
- It is the exact form of what `achievable` now says in words ("depends on the test
  setup"). The text can keep the explanation.
- **Errors:** an unknown id, the objective itself, one above or below it, and a circle
  of dependencies. The message names the objectives in the circle.
- Removing an objective that others depend on is refused, and names those others.
- Moving an objective, or adding a child, can also create a circle. Saving already
  validates the document, so this is refused too.

### side

```yaml
- id: p6wz3kfd
  title: Compare other battery suppliers
  side: true
```

- Only on a root objective: all children are needed to complete a parent, so an
  optional child is not possible. Anywhere else it is an error.
- The totals of `show` stay as they are, with the hours of side objectives mentioned
  separately.

## Choice of format

| | PDF | Word | Excel |
| --- | --- | --- | --- |
| Looks the same everywhere | Yes | No | No |
| Graphs | Drawn exactly | Only as pictures | Only with coloured cells |
| Read only | By nature | Has to be locked | Has to be locked |
| Links from overview to description | Yes | Yes | Limited |
| Long texts | Good | Good | Poor |
| Planning | Good | Poor | Good |

The branches next to the overview have to line up with the text, also when a title takes
two lines. That rules out Word and Excel for the main report. Excel suits the planning
and could be added later as a second output; the calculation does not depend on PDF.

For making the PDF:

| | ReportLab | Typst | HTML and a browser |
| --- | --- | --- | --- |
| Installed size | About 24 MB with Pillow | About 60 MB | None, but needs a browser |
| Layout | In Python | In a language of its own | CSS, page breaks are hard to control |
| Text height known while drawing | Yes | With effort | No |
| Licence | BSD | Apache 2.0 | - |

ReportLab is used. A mock-up with a real project of 27 leaves confirmed that all parts
can be made with it. It has no type information, so `mypy` needs an exception for it.

It becomes an optional dependency, `pip install openobjective[report]`, so that the
engine itself stays small. Without it, the command explains how to install it.

**Font.** The standard PDF fonts and the fonts that come with ReportLab miss characters
such as σ and →. The package therefore includes DejaVu Sans (regular and bold), which may
be distributed freely, with its licence text. It has nearly all characters that occur in
scientific text. Characters that this font misses are
reported, not silently printed as boxes.

## Architecture

```
interfaces/cli.py      openobjective report
        |
service.py             Loads project, objectives and schedule
        |
        +-- dependencies.py      Who needs whom, circles, order of the leaves
        +-- planning.py          Hours to dates
        +-- report/content.py    Numbers, colours, lists, sentences
        +-- report/layout.py     Sizes, branches, and what goes on which page
        +-- report/pdf/          Draws it. The only part that knows ReportLab
        |
models/schedule.py     Schedule, Period
```

- Everything up to `layout.py` works with plain data and is tested without a PDF.
- `pdf` takes no decisions about content. A later Excel output or frontend uses the
  same content.
- The report date is an argument everywhere and never read from the clock below the
  command line, so the same input always gives the same report.

### Command

```
openobjective report [--project NAME] [--output FILE] [--date YYYY-MM-DD]
```

- `--output`: by default `reports/<project>-<date>.pdf` in the data folder. An existing
  report with that name is replaced. If it is open in a viewer that blocks this, the
  message says so.
- `--date`: by default today.
- A document with errors gives no report. In an unfinished one, the report shows which
  fields are not filled in yet.

Reports contain the private objectives in full. The documentation advises to keep
`reports/` out of version control, since they can always be made again.

## Milestones

Each milestone ends with passing tests and updated documentation. Tests use made-up
examples, are few, and never depend on today's date.

### 1. Dependencies and side objectives

- `depends_on` and `side` in the model, the validation and the JSON Schema.
- `dependencies.py`: dependencies between leaves, circles, and the order of the leaves.
- `--depends-on ID` (repeatable) and `--side` / `--no-side` for `add` and `edit`; first
  characters of an id are enough. `show ID` lists what it needs and what needs it.
- `show` mentions the hours of side objectives.
- `AGENTS.md`: when to fill in `depends_on`, and to use `side` for side questions.

*Done when* every rule under "Changes to the objectives format" has a test for a document
that breaks it, including a circle that runs through a parent.

### 2. Schedule

- `schedule.yaml` with its model and validation: an end before its start and overlapping
  periods are errors.
- The calculation of start and end for every objective.
- `validate` also checks this file.

*Done when* the example above gives 31 March, and each situation in the table has a
test.

### 3. Content and layout

- Numbers, colours, the three lists, the summary sentence.
- The sizes, and the branches next to the overview.
- The division of the planning over pages, in rows and in weeks.

*Done when* for one example project the numbers, the order of the lists and the branches
of every line are as expected, without making a PDF. The division over pages is tested
with a project of 9 months: it takes 2 pages, every row is on both, and a bar that
crosses the page edge is open on both sides of it.

### 4. First PDF: overview and objectives

- The command, the font, page headers and footers, links.
- The overview with its branches, continuing over pages, and the three lists.

*Done when* a project without a schedule gives a complete report. One test makes a PDF
and checks the number of pages, the titles and that every link has a target. The layout is
judged by looking at it.

### 5. Planning

- The table, calendar, bars, lines and legend, on as many pages as needed.

*Done when* the planning is readable for three made-up projects: one of 3 weeks, one of 9
months, and one with more than 35 rows. Objective columns, calendar heading and legend are
on every page, at the same size.

### 6. First real use

- Document the command and `schedule.yaml`.
- Fill in `depends_on`, `side` and `schedule.yaml` for the first real project, together
  with the user, and adjust the layout to what that shows.

*Done when* the user can explain the project to someone else with only the report.

## Risks

| Risk | Answer |
| --- | --- |
| Calculated dates are read as promises | They are called "planned", the sentence on the first page names the assumed hours per week, and nothing is stored |
| A long project with many objectives gives many planning pages | Pages without bars are left out, and every page can be read by itself |
| Numbers change between reports when an objective is added or moved | Every report has a date, and every description shows the id that does not change |
| `depends_on` and the text in `achievable` contradict each other | The guide for LLMs says to change them together |

## Not in this version

- Word and Excel.
- Real dates of completed work. This needs dated time logs, which the engine does not
  have.
- Several people with their own hours, or objectives of one project that run at the same
  time.
- Fixed dates from outside, such as reviews and deliverables.
- Optimizing the order of the objectives.
- Own colours, fonts or templates.
