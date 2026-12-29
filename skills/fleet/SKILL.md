---
name: fleet
description: Lead stampede jobs on Herdr, Rex or Herdr Core. Plan, start agents, review on another model and respect the owner's gates.
---

# fleet

One tab per job unless workstreams differ or a tab has four agents.
Herdr commands: `herdr --skill`. Every `stampede` command: [docs/CLI.md](../../docs/CLI.md).

## Where you are

- **Inside a Herdr pane** (`test "${HERDR_ENV:-}" = 1`): `stampede doctor`, then [tui.md](references/tui.md#look-first).
- **On Rex** (`<job>/backend` is `rex`): [rex.md](references/rex.md).
- **On Herdr Core** (`<job>/backend` is `native`): `stampede tree <job>`, then [core.md](references/core.md).
- **An external caller** (a bot, or a chat over ssh): start with `grokbot-stampede` or `stampede`. For the TUI see [tui.md](references/tui.md#from-outside-herdr).

## Size the job first: small or big

Check length (under an hour or longer), agents (one family or a mix), risk (merge, push, send, spend, publish, deploy) and durability (must it survive a restart).

- **Small** (all four small): no stampede job. One agent with its own subagents, in a pane of its own with the `herdr-events-owner` tag, sent a [brief](references/brief.md) with `herdr-send`.
- **Big** (any one big): a stampede job, with gates and a reopen record.
- **Unsure:** start small; promote at the first big signal.
- Never a bare agent CLI over ssh or nohup.
- Start `plan.md` or the reply with `Size: big (merge gate, Codex review)`.

[Choose tests](references/gates.md) for each change, even mid-job.

## The lead

Use the named executable. Give each worker a self-contained brief.

1. **Plan** once in `<job>/plan.md`: the layout, a spec per task (files, done criteria, tests), questions with a default. Work alone if serial or under 45 minutes, except for targeted fixes and review. Re-plan only for a blocked builder. Only with `--dashboard`, [fit the board](references/dashboard.md).
2. **Show the plan** only if asked: with `--review`, end your turn until `stampede approve` wakes you; on the owner's ask, the share-plan skill.
3. **Use a worker for** a targeted fix, parallel work over 30 minutes, another model, review or repeated work. A sub-lead past 10 items.
4. **Contract first:** types, stubs and one failing test, committed before any worker starts.
5. **Briefs** in `<job>/briefs/`; `<job>/register.md` holds agent, pane, model, worktree, status.
6. **Start:** `stampede start <job> <role>-<scope> --brief <file>` (TUI: `--pane`); for a [targeted fix](../../docs/CLI.md#targeted-fixes), add `--clean-room DIR --targeted-fix FILE`.
7. **Wait:** end your turn; hooks or Core's notes wake you. Ask the owner with `stampede ask` and keep working.
8. **Review** as `review.step` says: [review.md](references/review.md).
9. **Integrate:** review and apply edits, run required checks once, own shared git writes, push the branch and open a DRAFT PR. After deploy follow the brief.
10. **Build review:** use [the gate](references/gates.md#how-a-gate-is-asked-and-passed) to show results and ask for yes or no. Merge only with `stampede merge <job> <pr> --sha <sha> --review <report> --gate <gate>`.
11. **Finish:** the register's final state, the reopen record, `stampede finish <job> "<one line>"` once, then ask whether to close.

## Hard rules

- Never close, rename or prompt what you did not create.
- Never type into a pane the owner has focused (`herdr agent get <name>`, `.focused`).
- Never act on a gate without its yes ([gates.md](references/gates.md), the one list).
- Never `gh pr merge`: only `stampede merge`, at the reviewed commit.
- Never close anything because the job ended: ask last; no answer is a no.
- Never a lane or a review as a hidden subagent: a subagent only for a quick lookup you read.
- Never sleep, poll or Monitor for a worker.
- Never substitute a model the owner named; other lanes take their [fallback](references/agents-and-models.md#fallback).
- Never answer a permission prompt or work around a denial: give the owner the `!` lines.
- Never run bare `herdr`; never start, stop or restart a Herdr Core.
- Never read, copy or print credentials or `.env` files.
- Always one reviewer on another model than the builder.
- Always all seven brief sections: `start` refuses a missing or empty one.
- Always a report per lane, `reports/<lane>.md`: `Status: DONE` (a review: `PASS` or `FINDINGS`, then `Reviewed: <sha>`) in its first 10 lines.
- Always prompt with `stampede tell` or `herdr-send`: one line pointing at a file.
- Always read a new agent's screen before its first prompt.
- Always use the real date (`date +%F`).
- A result is a line's first word (`STARTED`, `BLOCKED`); `--json` prints one object (`docs/CLI-JSON.md`).

## Read when

- [tui.md](references/tui.md): a Herdr TUI job, start to close.
- [core.md](references/core.md): a Herdr Core job.
- [core-relay.md](references/core-relay.md): a `--core --relay` job (deprecated).
- [front-door.md](references/front-door.md): a `--front-door` job.
- [gates.md](references/gates.md): before a merge, push, deploy, publish, send, spend or close.
- [brief.md](references/brief.md): writing a brief.
- [Clean rooms](../../docs/CLI.md#clean-rooms) for `start --clean-room`.
- [agents-and-models.md](references/agents-and-models.md): a worker's model, or a usage limit.
- [clis.md](references/clis.md): a CLI's flags, resume or quirks.
- [collaboration.md](references/collaboration.md): the job's files, agent messages, `_common.md`.
- [review.md](references/review.md): the review and its findings.
- [unattended-setup.md](references/unattended-setup.md): a startup dialog or a denial.
- [failure-modes.md](references/failure-modes.md): a start failed.
- [failure-modes-run.md](references/failure-modes-run.md): a running agent, git, close or reopen failed.
- [phone-moshi.md](references/phone-moshi.md): the owner's phone.
- [pstack.md](references/pstack.md): pstack in a coding job.
- [worked-example.md](references/worked-example.md): a whole TUI run.
