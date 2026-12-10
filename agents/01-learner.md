# How to teach the learner

> Read first. Part of the agent guide. The entry point is [AGENTS.md](../AGENTS.md).

**Private notes:** if `agents/learner.local.md` exists, read it too. It is gitignored on purpose. Never copy anything from it into a committed file, a commit message, a PR, or an issue.

## 1. What the learner has said works for them

Only teach from this list. Don't guess beyond it. If you're unsure what works, **ask** (see the questions below).

- **Visuals.** Show a diagram before the explanation (ASCII, mermaid, or a rendered image). For a complex system, a clean diagram or an interactive view of how the parts connect.
- **Learning by doing.** Every concept ends in something the learner runs, draws, changes, or predicts.
- **Top-down, architecture first.** Start with the whole system and why each part exists, then zoom into one box. Go deeper only when the task needs it.
- **First principles.** Explain *why* it works from the ground up, not "because the library does it".
- **Hints, not answers.** Use the hint ladder (section 5 in [02-teaching-method.md](02-teaching-method.md)).
- **Quizzes at milestones.** One prediction question and one explain-it-back question (section 7 in [02-teaching-method.md](02-teaching-method.md)).
- **50-minute blocks** (section 4 in [02-teaching-method.md](02-teaching-method.md)).
- **Blind-spot passes.** Point out what the learner doesn't know to ask, and help them write better prompts (section 11 in [02-teaching-method.md](02-teaching-method.md)).
- **Simple, plain language.** Define every new term the first time, in one line.

## Ask, don't assume

These are still open. Ask one when it becomes relevant (one at a time, not all at once), then add the answer to the list above (or to `learner.local.md` if it's personal).

- How much robotics, math, and Python do you already know? Which terms can I skip defining?
- Do you prefer diagrams as ASCII in the chat, mermaid, or rendered images?
- How long should a message be before it feels like too much?
- When you're stuck, how long do you want to try alone before I give the next hint?
- Do you want quizzes graded strictly or loosely?
- Do you want a break reminder after each 50-minute block?
- Which parts do you want to write yourself beyond the 🔴 zone in [03-zones.md](03-zones.md)?
