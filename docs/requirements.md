# Requirements

High-level requirements. The implementation plan is derived from these.

## Current scope

1. **Track SMART objectives.** Objectives can be added, edited, stored, tracked
   and updated. SMART stands for specific, measurable, achievable, relevant and
   time-bound, where time-bound means actionable hours rather than hardcoded
   deadlines.
2. **Hierarchy.** An objective can be the sum of its sub-objectives.

   | Component | Leaf objective | Parent objective (up to the root) |
   | --- | --- | --- |
   | Specific | Own description | Own description |
   | Measurable | Own description | Most likely based on its children |
   | Achievable | Own description | Most likely based on its children |
   | Relevant | Own description | Own description, or derived from its children |
   | Time-bound | Own actionable hours | Direct sum of its children's hours |

   Measurable refers to targets that can be quantified with metrics. A leaf
   objective has a clear, absolute target, so that it can be identified as
   complete or not. The user flags completion; the program does not check the
   metrics.

3. **Projects.** Each project has its own configuration and its own set of
   objectives.
4. **Editable documents.** Objectives live in a version-controlled document that
   is easy to edit for both humans and large language models.
5. **Backend only.** The program contains only the logic backend.
6. **Separation of code and data.** This public repository holds the engine. A
   private repository uses it and holds only objectives data and personal
   configuration, without application code.

## Future scope

- A frontend application for easy interaction with the backend, similar to
  OpenProject or ClickUp.
- Interaction through an established LLM interaction point.
