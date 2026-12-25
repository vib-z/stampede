# Stampede on Rex: a fourth backend

Date: 2 Dec 2026. Status: built on branch `feat/rex-backend`; the owner decides the merge.

Built against Rex `0.1.0-preview.25` (API revision 24), Claude Code 2.1.334 and Codex CLI 0.173.0. Rex is a preview: the health check names the oldest Rex it accepts, this one.

## Goal

`stampede` runs a job on Rex, a terminal multiplexer driven by the `rex` CLI, as a fourth backend named `rex` beside `tui`, `core` and `native`. A job is a Rex session, a workstream is a tab (Rex calls it a window) and an agent is a pane (Rex calls it a block). The first version is local only: `new`, `start`, `tell`, gates, `finish` and `--front-door`, with a Claude lead and Claude and Codex workers.

Decided before this design and not reopened here: a fourth backend, not a fake `herdr` binary (an agent could approve its own gates through it) and not a backend interface (no refactor of `tui`, `core` or `native`). The backend is named in `<job>/backend`, and the code branches where backends differ, as it does today.

## The spike: four answers

Each answer was read on the real Rex, in a scratch session made for the spike and killed after it.

**1. What Claude reports in a Rex pane.** The same four words as Herdr: `idle`, `working`, `done`, and `blocked` at any dialog. A shell with no agent has no record.

```
rex do com.superlogical.terminal.program_status -s <session> -b <block>
{"records":[{"state":"done","app":"claude-code","effective_app":"claude-code","msg":"replied with the single word hi",
  "updated_at":"2026-12-02T21:54:05.15481Z","owner":{"pid":57445,"name":"2.1.334"}}]}
{"records":[]}                                   # a shell, or a program that reports nothing
```

At the folder-trust dialog the record is `blocked` with kind `permission`; at an AskUserQuestion card it is `blocked` with kind `question`.

**2. What Codex reports.** Codex 0.173 reports `idle`, `working` and `done` once it is up. At its own trust dialog it reports nothing (`{"records":[]}`), so stampede reads "no record yet" as "not ready" and says BLOCKED after the start timeout.

**3. Whether status changes arrive as events.** They do: `rex events -s <session> --json` streams `session_event` items whose `block_event` is `program_status_changed` or `program_status_removed`, among much client noise (every CLI call connects and disconnects). Version 1 polls the status command instead, as the Herdr path polls `herdr agent get`; the stream is left for later.

**4. How an agent knows it is inside Rex.** Every process in a Rex pane gets `REX_BLOCK` (its block id), `REX_SERVER`, `REX_BIN_DIR` and `TERM_PROGRAM=rex`. With the environment scrubbed (`env -i`), the process's ancestors still end at the Rex server, whose process is named `rex` (`.../Rex Server.app/Contents/MacOS/rex`; the app itself is `Rex`). `REX_SERVER` is also read by the CLI to pick a server, so it can be set outside Rex and does not count. `REX_BLOCK` and an ancestor named `rex` or `Rex` do.

```
env | grep '^REX_'                       # REX_BLOCK=block:..., REX_SERVER=unix://..., REX_BIN_DIR=...
env -i /bin/sh -c 'ps -o ppid=,comm= -p $$'   # walk up: zsh, ..., rex
```

Other facts the build rests on:
- `-s <session>` scopes every block lookup to that session: a block elsewhere is "not found", exit 3. Every call stampede makes passes it, so a job can only ever touch its own session.
- `--autostart=false` never starts a server: with none running, exit 4 ("no Rex server is running"). Every call stampede makes passes it.
- `rex new <label> -c <dir> --window <tab> --keep-open --json -- <command>` makes a session whose first block runs the command; `rex run -s <session> --label <name> -c <dir> --focus=false --keep-open --json -- <command>` opens a new tab; `rex split -s <session> -b <block> --split right ...` adds a pane beside a block. All three answer with the new `block_ids`, and the command runs with `REX_BLOCK` set and the login shell's `PATH`. With `--keep-open` the pane stays after the command ends, showing its last screen.
- `rex capture -s <session> -b <block> --format=vt --trim` gives the screen with its styling. It writes runs of spaces as `ESC[<n>C`; turned back into spaces, the existing empty-prompt checks (`tui.composer_empty`, `tui.claude_prompt_empty`) read Claude's and Codex's prompts right, empty or with a draft.
- `rex session inspect <session> --json` gives `active_window_id`, and per window its `focused_block_id`. The Rex app attaches to every session, so the server cannot say which session the owner is looking at: stampede counts a block as the owner's focus when it is the focused block of its session's active window. A job's lead is always that block, so nothing ever types into it.
- `rex do com.superlogical.terminal.process -s <session> -b <block>` gives the foreground process and its live folder (`foreground.cwd`).
- A CLI started with its first prompt on the command line runs it: `claude ... '<prompt>'`, `codex ... '<prompt>'`, and `claude --resume <id> --fork-session ... '<prompt>'`, which keeps the forked chat.

## How a job maps to Rex

| stampede | Rex | made by |
|---|---|---|
| job | one session (see the [current label](../../REX.md#the-parts-of-a-rex-job)) | `new`: `rex new` |
| the lead | the first block, in the tab `lead`, labelled `lead-<name>` | `new` |
| a workstream | a tab, labelled with its name (`start --tab`, default `main`) | the first `start` in it: `rex run` |
| a worker | a block in its tab, labelled with its name | `start`: `rex run`, or `rex split` beside the tab's last agent |

- **Records.** `<job>/backend` says `rex`. `<job>/rex.json` holds the session id and each agent's block and tab, written under a lock as `core.json` is. `agents.tsv` records each start as on every backend.
- **The agent is the block's command.** stampede never types a command line into a shell: it makes the block with the agent CLI as its command (an absolute path, as on Core), with the brief pointer as the CLI's first prompt. With `--keep-open` the pane keeps the agent's last screen after it ends.
- **The repo** is `--cwd`, else the git root of the folder `new` runs in, under `trust_root`, as on Core. A worker starts in the repo, or in `--cwd <dir>` (its worktree).
- **Focus.** Every block is made with `--focus=false`: a job never moves the owner's focus. `rex new` does not show the new session in the app; the owner opens it there by its label.

## How `new` and `start` choose Rex

- `stampede new --rex`, or the setting `backend = "rex"` (`stampede config set backend rex`). Nothing else picks Rex: the Herdr TUI stays the default, and `auto` keeps its meaning (the Herdr TUI inside a Herdr pane, Herdr Core elsewhere). Inside a Rex pane `auto` does not pick Rex in version 1, because Rex is a preview and the owner should choose it on purpose; `new` refused there for want of a Herdr pane adds "inside Rex, add --rex".
- `--rex` with `--core`, `--relay`, `--pane`, `--workspace`, `--app-space`, `--space` or `--max-helpers` is refused: each belongs to another backend. A flag for another backend also wins over the setting, so `--core` with `backend = "rex"` runs on Core.
- `start` reads `<job>/backend`; on a Rex job it takes `--tab` and `--cwd`, and refuses `--pane`, `--parent`, `--outlive-parent` and a program after `--`.
- Works from outside Rex (a plain terminal, with the Rex app running) and from inside a Rex pane: either way the job gets a new session of its own.

## Status mapping

| `program_status` | stampede reads it as |
|---|---|
| `idle`, `done` | ready: may be told, once its prompt holds no draft |
| `working` | working: tell it after its turn |
| `blocked` (any kind) | held at a dialog or card: BLOCKED, never typed into |
| no record | not a live agent: a shell, an agent still starting, or Codex at its trust dialog |
| block not found (exit 3) | gone |

`start` and `new` wait up to 60 seconds for the first record: `idle`, `done` or `working` is STARTED; `blocked`, or no record by then, is BLOCKED with "clear the startup dialog in Rex, then stampede tell ...". `wait` names a lead that is gone (no block, or a block whose program ended) as LEAD_GONE, and one at a question card as BLOCKED_ON_CARD, read from its screen as on the TUI.

## Telling an agent: the rules of `herdr-send`, on Rex

`tell` to the lead or a Claude worker appends to its inbox file, where its hooks read it, as on the TUI; nothing types into it, and a Rex job runs no deliverer. `tell` to a Codex worker types the line in, and keeps every rule of `herdr-send`, a little stricter:
- never into the block the owner is focused on (the focused block of the session's active window);
- never into a working agent, one held at a dialog, or a block with no agent;
- never over a draft: an idle prompt with text in it is refused, never cleared (`herdr-send` clears it with ctrl+c; on Rex the draft may be the owner's);
- the line goes in as one line (`rex send`, then the Enter key), and it counts as SUBMITTED only when the status moves (to `working` or `blocked`, or a new `done`) within 15 seconds; an Enter the CLI dropped is sent once more when the line still shows in the prompt;
- `/exit` or `/quit` counts as SUBMITTED once the agent's record is gone.

It prints `SUBMITTED <name>` or `FAILED <name> (...)`, and `tell` exits 2 on a FAILED, as with `herdr-send`.

## Safety

- **Never approve your own gate.** `herdrapi.inside_herdr` is also true with `REX_BLOCK` set, and for any process with an ancestor named `rex` or `Rex`; it still answers true when it cannot tell (no `ps`, a missing parent, a loop). So `approve-gate` and the front door's `approve` refuse in a Rex pane, as in Herdr, with a line that names Rex.
- **Gates on a Rex job.** A local job (no front door) has no phone in version 1, so `ask` and `ask --gate` refuse with a line that says to ask in the lead's own pane or start the job with `--front-door`. The lead is a Claude lead whose pane only the owner types into (stampede never types into the focused block, and the lead's inbox is a file), so a yes typed in its pane counts as on the TUI (`pane_yes`), except for a merge or a push to the default branch, which take only the recorded yes. A `--front-door` job sends gates to the outbox, and `approve-gate` records the yes when run outside Rex and Herdr (a plain terminal, or over ssh).
- **Yolo** stays for a worker in its own linked worktree only: `--yolo-in <worktree>` starts the block in that folder, and the existing checks on the worktree apply. Never the lead.
- **Only its own session.** Every call names the job's session (`-s`), and a block id from a brief is looked up only there.

## What refuses on a Rex job, and the line it gives

| asked for | answer |
|---|---|
| a bot's job (`HERDR_EVENTS_OWNER` set) | the bot relay is not built for Rex: start it on the Herdr TUI or Core |
| `--lead codex` | a Rex job runs a Claude lead |
| `start --kind cursor`, `hermes` or `kimi` | not built for Rex jobs: start claude or codex |
| `ask`, `ask --gate` on a local job | no phone on a Rex job: ask in your own pane, or start the job with `--front-door` |
| `reopen`, `_reopen`, `snapshot`, `next`, `tree`, `close` | reopen and the native commands are not built for Rex jobs |
| `start --pane`, `--parent`, `--outlive-parent`, a program | `--tab` and `--cwd` place an agent on a Rex job |
| no Rex server running | Rex is not running: open the Rex app (stampede never starts its server) |

## Health

`herdr-doctor --rex` (and `stampede doctor --rex`) checks that the Rex CLI is there (`REX`, default `rex` on `PATH`), that its version is at least `0.1.0-preview.25` with API revision 24 or later, and that its server answers (`rex --autostart=false ls`). It prints `ok backend ...,rex` when it is usable, and a `PROBLEM` line with the fix when not. Without `--rex` the doctor checks Rex only when its CLI is there, as it does Herdr and Core: then a Rex gap is a warn while another backend is usable, and `rex` joins the `ok backend` line when it is usable.

Outside a Rex pane the CLI may not be on `PATH` (a Rex pane adds `$REX_BIN_DIR`). The environment variable `REX` names it, as `HC` names Herdr Core's.

## Left for later

- Hearing status from `rex events` instead of polling.
- A Codex lead (its inbox would be typed into the focused block), and a deliverer for missed hook wakes.
- `reopen`, the phone, the bot relay over SSH, and Cursor, Hermes and Kimi workers.
- Jobs on another machine's Rex (`rex -S <host>`).
- `auto` picking Rex inside a Rex pane.
- Queueing a line for a working Codex worker, as Herdr's prompt does.
- Closing the session on finish (`finish.auto_close`); today finish says how: `rex kill <session>`.
