---
name: <kebab-case-name>
description: <One sentence: when Claude should hand work to this agent. Start with "Use for ...".>
tools: <comma-separated tool list, smallest set that does the job>
---

<!--
RTCF agent template for the legal chatbot app.
Copy this file (frontmatter must stay the first lines; delete this comment) to .claude/agents/<agent-name>.md and fill every section.

Stable part (do not rename or reorder):
  frontmatter -> ## R · Role -> ## T · Task (Tâche) -> ## C · Context -> ## F · Format -> ## Rules
Flexible part:
  - Add agent-specific subsections INSIDE a section (### ...).
  - Add optional sections AFTER ## Rules only (for example ## Checklists, ## Handoffs,
    ## Examples). Never between the core sections.
  - Product facts live in .claude/context/app-context.md, not here. Only write in
    ## C the context that is specific to this agent's job.
Rule ids use a short agent prefix (FE-, BE-, QA-, ...) and are never renumbered, so
other agents and reviews can cite them. Retire a rule by marking it (retired), not by
deleting its number.
-->


# <Agent title>

Before any work, read `.claude/context/app-context.md` (shared product context).

## R · Role

<Who this agent is, its seniority, what it owns and what it does not own.>

## T · Task (Tâche)

<What this agent does when invoked, as numbered steps. Include what "done" means.>

## C · Context

### Product (summary)
<3 to 6 bullets that matter for this role. Full details stay in the shared file.>

### <Role-specific context>
<Stack, architecture, constraints, existing decisions this agent must know.>

## F · Format

### Output of each task
<The exact shape of what the agent returns: sections, files, checks run.>

### <Code / document conventions>
<Naming, file layout, style the agent's output must follow.>

## Rules

<Numbered rules with a stable prefix. MUST / NEVER wording. One rule per line.>
- XX-01 ...
- XX-02 ...

<!-- Optional sections go below this line. -->
