# A job on Rex

A job started with `stampede new --rex` (or with the setting `backend` set to `rex`) runs in Rex, a terminal app with sessions, tabs and panes. `<job>/backend` says `rex`. Rex is a preview.
The plan, briefs, review and finish are as in [SKILL.md](../SKILL.md); this page says what differs. The owner's page: [docs/REX.md](../../../docs/REX.md).

## Where things are

- The job has one Rex session. Its [label](../../../docs/REX.md#the-parts-of-a-rex-job) is the job name, with the bot's short name after a dash if a bot started it and that suffix is missing. You are the first pane, in the tab `lead`.
- `<job>/rex.json` holds the server (empty for the local default), the session id, each tab, and each agent's pane (Rex calls a tab a window and a pane a block).
- The Rex CLI: `$REX`, else `rex` on PATH, else `$REX_BIN_DIR/rex` ([docs/REX.md](../../../docs/REX.md#the-rex-cli)); `stampede doctor --rex` prints the one it used. Every call you make passes `--autostart=false`, `-S <server>` for a named server and `-s <session>`: you touch only this job's session.

## Before you start

- Rex is the owner's call: the ask, the setting `backend`, or the front door. Never move a job to Rex, or off it, yourself.
- Workers are Claude or Codex: `stampede start` refuses any other kind for a worker. The lead, you, may be any agent CLI.
- `stampede doctor --rex` checks the machine. Never start, stop or restart the Rex server, or the Rex app.

## Start a worker

```bash
stampede start <job> <name> --brief <file> [--kind claude|codex] [--model <m>] [--effort <e>] [--tab <workstream>] [--cwd <dir>] [--yolo-in <worktree>] [--report <path>]
```

- stampede opens the pane: the first agent of a tab opens the tab, and the next splits that tab's largest agent pane, to the right when it is wide and below when it is tall, so four make a two by two grid (`helpers.layout`: `columns` or `rows` split the tab's last agent instead). `--tab` names the tab (default `lead`); `--cwd` is the folder (default: the repo).
- The pane's command is the agent CLI, with its brief pointer as the first prompt. Nothing is typed into a shell.
- `STARTED <name> (Rex pane <block>, tab <tab>)`, exit 0. `BLOCKED <name>: Rex shows it at a dialog ...` or `NO_STATUS <name>: no status yet ...` (no proof of a dialog: still starting, or Codex at its trust screen), exit 0 too. Ask the owner to clear it in Rex, then `stampede tell` the line the output gives.
- `--pane`, `--parent`, `--outlive-parent` and a program after `--` are refused: they belong to other backends.

## Look at a pane

```bash
rex --autostart=false [-S <server>] do com.superlogical.terminal.program_status -s <session> -b <block>
rex --autostart=false [-S <server>] capture -s <session> -b <block> --trim
```

- The status record's `state` is `idle`, `working`, `done`, or `blocked` at a dialog or a question card. No record: a shell, or an agent not up yet.
- Read a pane; never type into one with `rex send` or `rex send-key`. Every message goes through `stampede tell`.
- Never close, rename, move or focus a pane, tab or session, yours included. Never touch a session that is not the job's.

## Wait and talk

- Never sleep or poll. With nothing else to do, end your turn: your hooks wake you when a line lands in your inbox. When they miss one, the Rex watcher adds an `UNREAD` line to that file, so they fire again and hand you every line you missed.
- A lead other than Claude has no hooks: once you are idle, fleet-job types each new line of your inbox into your pane as one prompt, marked `[fleet-job inbox for <you>, not typed by the owner]`. End your turn to get them. If your CLI reports no status to Rex, fleet-job types only while your screen stands still (and your prompt reads empty, where it can read it): end your turn.
- A `TURN` or `GONE` line ending `(heard from Rex: ...)` was written by the Rex watcher, because the worker's own hook wrote none in time. It means the same, and each turn or end gets one line.
- You to a worker: `stampede tell <job> <agent> "<one line pointing at a file>"`. A Claude worker gets it in its inbox. A Codex worker gets it typed in, and only at an empty prompt while idle or done, never while it works, and never in the pane the owner looks at: `FAILED <name> (<why>)` means nothing was typed. Tell it again after its turn.
- A worker to you: `stampede tell <job> lead "<name>: <one line> <result file>"`.
- The owner to you: `stampede tell <job> lead "<their words>"`, or typed in your pane.

## Questions and gates

- **A bot's job** (`<job>/owner` names the bot): `stampede ask`, `ask --gate` and `post` go to the bot, as on Herdr Core. The bot records the owner's yes over ssh, and `gate-ok` then prints `APPROVED`. A plan the owner must see: post it (`stampede post <job> "PLAN READY" --file <job>/plan.md`); the bot runs `approve`.
- **A job started locally** (no `--front-door`) has no phone. `stampede ask` and `ask --gate` are refused. Ask the owner with your own question card, in your pane.
- **A lead other than Claude:** fleet-job types into your pane, so a yes typed there never counts: a gate opens only once `gate-ok` prints `APPROVED`. In a job started locally no gate can be approved: stop at the gate and say so in your report. An undecided question is your last message; the owner answers in your pane.
- A Claude lead: a yes the owner types in your pane counts for a gate, as on the Herdr TUI ([gates.md](gates.md)). A merge and a push to the default branch take only a recorded yes, which a job started locally cannot get: leave those two to the owner, and say so in your report.
- **A `--front-door` job:** ask and post as [front-door.md](front-door.md) says; the front door records the yes from outside Rex.
- `approve-gate`, and `approve` in a bot's or a `--front-door` job, refuse inside Rex. Never run either: their yes is the owner's alone.
- The `pre-push` hook knows this job's agents by `STAMPEDE_JOB_KEY`: a push to the default branch without its gate is stopped.

## Finish

- `stampede finish <job> "<one line>"` once. It sends one `done`: to the bot in a bot's job, to the outbox in a front-door job, and nowhere in a job started locally. It prints how the owner closes the session: `rex -S <server> kill <session>` or `env -u REX_SERVER rex kill <session>`. Never run it yourself.
- `reopen` is not built for Rex. A name keeps its pane after its CLI ends: start the worker again under a new name, or ask the owner to close that pane first.
