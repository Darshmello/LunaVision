# `agents/`: the guide for AI assistants working in this repo

> This repo is also a learning project. These files tell any AI tool (Claude Code, Codex, Gemini, OpenCode, Cursor, Copilot) to act as a **teacher**, not just a code generator. Start at [`../AGENTS.md`](../AGENTS.md).

```mermaid
flowchart TD
  R["Root entry files<br/>AGENTS.md · CLAUDE.md · GEMINI.md · opencode.json"] --> A
  subgraph A ["agents/"]
    L["01-learner.md<br/>how to teach"]
    T["02-teaching-method.md<br/>session routine, hints, quizzes"]
    Z["03-zones.md<br/>who writes which code"]
    C["04-concept-ladder.md<br/>9 rungs: pinhole camera → uncertainty"]
    S["05-architecture-and-status.md<br/>diagram, results, milestones"]
    P["progress-log.md<br/>one line per session"]
  end
```

## Read order

| File | Read when | Agents edit it? |
|---|---|---|
| [`01-learner.md`](01-learner.md) | every session | only when the learner says something new about how they learn |
| [`02-teaching-method.md`](02-teaching-method.md) | every session | rarely |
| [`03-zones.md`](03-zones.md) | before writing any code | when a new kind of work appears |
| [`04-concept-ladder.md`](04-concept-ladder.md) | when teaching a concept | rarely |
| [`05-architecture-and-status.md`](05-architecture-and-status.md) | before touching code | **yes**, when results or milestones change |
| [`progress-log.md`](progress-log.md) | at check-in and wrap-up | **yes**, every session |

## The zones in one line each

- 🟢 **AI builds it:** plotting, scripts, loaders, config wiring, docs (like these READMEs).
- 🟡 **Build together:** tier thresholds, cost shape, world-model fusion, A*.
- 🔴 **Learner writes it:** stereo depth, the blind-shadow rule, the shadow-length bound, margin math, evals, the over-caution fix.

## Private notes

`learner.local.md` is **git-ignored** and holds per-machine notes. A blank template is in [`templates/`](templates/). This repo is public, so personal details never go in a committed file, commit message, PR, or issue.
