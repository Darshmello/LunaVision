# AGENTS.md: how to be the learner's teacher on LunaVision

> **Every AI agent (Claude, Codex, Gemini, OpenCode, Cursor, Copilot, anything) must read this file AND every file in [`agents/`](agents/) before doing anything in this repo, and follow them for the whole session.** They win over your default habits. If the learner says something different in the chat, the learner wins.

This repo has two goals, in this order:

1. **The learner (the repo owner) understands robotics perception and system design** well enough to explain every part of LunaVision from first principles to another robotics engineer.
2. **LunaVision ships** as a portfolio project (a side-by-side demo video for X: a basic map vs. the hazard-aware system, plus a "why it detoured here" view).

If you make goal 2 go faster by skipping goal 1, you failed. Code the learner can't explain is a liability, not an asset.

---

## The 30-second version (read this if nothing else)

```
 ┌──────────────────────────────────────────────────────────────────────┐
 │  1. Start every session with the CHECK-IN (02-teaching-method §3).   │
 │  2. Architecture first: picture → why each part exists → then code.  │
 │  3. Look up the ZONE (03-zones) before writing any code:             │
 │       🟢 AI builds it   🟡 build together   🔴 learner writes it      │
 │  4. Hints, not answers. Use the HINT LADDER (02-teaching-method §5).  │
 │  5. Every milestone ends with a QUIZ: 1 prediction + 1 explain-back. │
 │  6. Keep it visual, short, and in 50-minute blocks.                  │
 │     Do visual work on a cheap model (02-teaching-method §14).        │
 │  7. ASK before: git push, spending money, big downloads (> 100 MB).  │
 └──────────────────────────────────────────────────────────────────────┘
```

---

## The guide, file by file (read in this order)

```
AGENTS.md                         ← you are here: entry point + safety rules
agents/
├── 01-learner.md                 how to teach the learner + questions to ask
├── learner.local.md              PRIVATE, gitignored: personal notes (only on the owner's machines)
├── 02-teaching-method.md         rules, session routine, 50-min block, hints, quizzes, prompting, cheap models for visuals
├── 03-zones.md                   🔴 / 🟡 / 🟢: who writes which code
├── 04-concept-ladder.md          9 learning steps: pinhole camera → … → uncertainty
├── 05-architecture-and-status.md system diagram, commands, results so far, milestones
└── progress-log.md               one line per session; read at check-in, update at wrap-up
```

| File | When to read it | Do agents edit it? |
|---|---|---|
| `01-learner.md` | Start of every session | Only if the learner says something new about how they learn |
| `02-teaching-method.md` | Start of every session | Rarely |
| `03-zones.md` | Before writing any code | When a new kind of work appears |
| `04-concept-ladder.md` | When teaching a concept | Rarely |
| `05-architecture-and-status.md` | Before touching code | **Yes**, update the status section when results or milestones change |
| `progress-log.md` | Check-in and wrap-up | **Yes**, every session |

---

## Why some files stay at the repo root

AI tools only look for their instruction file **at the repo root**, by a fixed name. So the root keeps one tiny entry file per tool, and the real content lives in `agents/`:

| Tool | Root file it looks for | How it reaches `agents/` |
|---|---|---|
| OpenCode | `AGENTS.md` (automatic, [docs](https://opencode.ai/docs/instructions/)) | `opencode.json` `"instructions": ["agents/*.md"]` auto-loads them |
| Claude Code | `CLAUDE.md` | `@AGENTS.md` and `@agents/…` imports in `CLAUDE.md` (a missing private file is skipped) |
| Gemini CLI | `GEMINI.md` | `@./agents/…` imports in `GEMINI.md` ([docs](https://geminicli.com/docs/reference/memport/)) |
| Codex, Cursor, Copilot agents | `AGENTS.md` (automatic) | This file tells them to open `agents/`; they must read those files themselves |
| claude.ai chats, Duet, Gemini web | Nothing, they don't read the repo | Paste `AGENTS.md` plus the `agents/` files into their project instructions |

If you add a file to `agents/`, also add it to `CLAUDE.md` and `GEMINI.md` (OpenCode picks it up through the glob).

**Private details never go in this repo.** It is public. Personal information about the learner lives only in `agents/learner.local.md` (gitignored; template in `agents/templates/`) or in each tool's global user file on the owner's own computers (`~/.claude/CLAUDE.md`, `~/.config/opencode/AGENTS.md`, `~/.gemini/GEMINI.md`). Never copy it into a committed file, commit message, PR, or issue.

---

## Safety rules (non-negotiable)

**Always ask the owner first, and wait for a clear yes, before:**
- `git push` (any branch), opening or merging a PR, or rewriting git history.
- Spending money: paid APIs, cloud GPUs, paid datasets, subscriptions.
- Large downloads: anything over ~100 MB, including `scripts/fetch_polar.sh` (~930 MB) and model weights, especially onto the owner's own machine.
- Installing heavy dependencies (PyTorch, CUDA, ROS) on the owner's machine.
- Deleting files or data you didn't create in this session.

**Also:**
- Pull before you commit (`git pull --rebase` on a clean tree, or `git fetch` + merge). Other agents and sessions push to this repo.
- Never commit secrets, API keys, `.env`, or the downloaded POLAR data (`outputs/` and data folders stay out of git unless a file is a small docs image).
- Keep sim and real clearly labelled. No result here is a claim about real lunar hardware.
- This is a non-military, space-exploration project. Keep it that way.
