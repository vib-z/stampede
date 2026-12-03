# Rex

This page shows how a job runs on Rex, a preview and the fourth place a job can run.
A job runs here only when you ask for it. The default is the Herdr TUI.

- [When a job runs on Rex](#when-a-job-runs-on-rex)
- [The parts of a Rex job](#the-parts-of-a-rex-job)
- [Check the computer first](#check-the-computer-first)
- [A job on another computer](#a-job-on-another-computer)
- [One Rex job, start to finish](#one-rex-job-start-to-finish)
- [Telling an agent](#telling-an-agent)
- [Questions and gates](#questions-and-gates)
- [What is not built for Rex yet](#what-is-not-built-for-rex-yet)

Rex is a terminal app for macOS. Its server (a program that keeps running in the background) holds sessions; a session holds tabs, and a tab holds panes. The server can also run on another computer, a Linux server for one: the programs in its panes run there. Its `rex` CLI drives it: the CLI calls a tab a window and a pane a block.
An agent in a Rex pane reports its status (`idle`, `working`, `done`, or `blocked` at a dialog), as it does in Herdr.
stampede was built against Rex 0.1.0-preview.25 (API revision 24), Claude Code 2.1.334 and Codex 0.173.0. Rex is a preview, so its CLI may change: `herdr-doctor --rex` names the oldest Rex it accepts.

## When a job runs on Rex

A job runs on the Herdr TUI by default. It runs on Rex only when you ask:
- with `--rex` on `stampede new`, for one job;
- with the setting `backend = "rex"` (`stampede config set backend rex`), for every job.

`auto` never picks Rex, not even inside a Rex pane: choose it on purpose. Inside a Rex pane, `stampede new` with no flag is refused for want of a Herdr pane, and the refusal ends `inside Rex, add --rex`.
`--rex` with a flag of another backend (`--core`, `--relay`, `--pane`, `--workspace`, `--app-space`, `--space`, `--max-helpers`) is refused: drop one of them. A flag of another backend also wins over the setting.

It works from a plain terminal (with the Rex app open) and from inside a Rex pane. Either way the job gets a new Rex session of its own.

## The parts of a Rex job

| stampede | Rex | made by |
|---|---|---|
| the job | one session, labelled `stampede-<job name>` | `stampede new --rex` |
| the lead | the first pane, in the tab `lead`, labelled `lead-<name>` | `new` |
| a workstream | a tab, labelled with its name (`start --tab`, default `main`) | the first `start` in it |
| a worker | a pane in its tab, labelled with its name | `start`: a new tab, or a split beside the tab's last agent; a name whose pane is still there is refused |

- **The lead** is Claude Code. The pane's command is the agent CLI itself, with the brief pointer as its first prompt: nothing is typed into a shell. The pane stays open after the CLI ends, showing its last screen.
- **The repo** is `--cwd`, else the git root of the folder `new` runs in, under `trust_root`. A worker starts in the repo, or in `--cwd <dir>`, its own worktree.
- **Focus.** Every pane opens with focus left where it is. `rex new` does not show the new session; open it in the Rex app by its label.
- **What lives where.** Rex holds the panes and their status. The job folder holds the ask, the plan, the briefs, the reports and your gates, as on every backend, plus `backend` (`rex`), `rex.json` (the Rex server, the session, the tabs and each agent's pane) and `workspace` (the job's key, `rex-<12 hex>`). Every agent runs with that key in `STAMPEDE_JOB_KEY`, and with your `PATH` and settings as on Herdr Core (Rex would give it the login shell's), so the `pre-push` hook knows it is a job's agent and finds the job ([Safety](SAFETY.md)).
- **Only its own session.** Every `rex` call stampede makes names the job's session (`-s`), so a job can only reach its own panes, and passes `--autostart=false`, so it never starts a Rex server. A job started with a server named also passes it on every call (`-S`), as [below](#a-job-on-another-computer).

## Check the computer first

Install and open the Rex app, then run `stampede doctor --rex` ([Setup](SETUP.md#rex)). Outside a Rex pane the CLI may not be on `PATH`: set `REX` to it (inside a Rex pane, `echo $REX_BIN_DIR/rex` prints its path).

```text
$ stampede doctor --rex
...
ok rex on PATH
ok rex 0.1.0-preview.25 (API revision 24)
ok Rex server answers
ok backend rex
...
```

The real output, 2 Dec 2026, in a Rex pane, cropped to the Rex lines. Outside a Rex pane, with `REX` set, the first line is `ok rex at <its path>`. With the Rex app closed it is `PROBLEM Rex server not running: open the Rex app (this check never starts it)`, exit 1.

## A job on another computer

Rex runs the programs of a pane on the computer of its server. A job's agents read and write its job folder (the briefs, the inbox, the reports, the gates), so they must run on the computer that holds it. So a job on another computer is a job you start on that computer, with stampede installed there.

1. On that computer: a Rex server, stampede ([Setup](SETUP.md)) and the agent CLIs, signed in. For a Linux server, Rex's own `rex server install ssh://<host>`, run from your Mac, sets up a server that starts at boot (Rex's command, Linux only today; not run for this page).
2. Open a terminal there: a Rex tab on that host, or `ssh <host>`.
3. There, run `stampede doctor --rex`, then `stampede new --rex --file ask.md --cwd <repo>`. The job's panes open in that computer's Rex server. Rex keeps them running when your Mac sleeps or disconnects, and its app shows them once it connects to that host (`rex hosts`, in Rex's own guide).

**Naming the server.** `rex` picks a server by `-S <server>`, else `REX_SERVER`, else the computer's own. A server is a host label, `unix:///<socket>`, `<host>:<port>`, `tailnet://...` or `ssh://[user@]<host>`. stampede picks the job's server once, at `new`:
- `--rex-server <server>`, as `rex -S` takes it, for a server that is not the computer's own, such as one on another socket;
- else `REX_SERVER`, which a Rex pane sets to its own server;
- else the computer's own.

`rex.json` records it, and every `rex` call of the job names it with `-S`, so a `tell` from a plain terminal reaches the same panes as one from a Rex pane. `REX_SERVER` is not read again. `finish` names the server in its close line too: `rex -S <server> kill <session>`, or `env -u REX_SERVER rex kill <session>` for this computer's own, so the line works in any terminal. A job made before stampede recorded its server has none in `rex.json`, and keeps Rex's own choice, as then.

**A server on another computer is refused**, before anything is made. stampede asks the server and this computer's own server for their host id (`rex whoami --json`); when they differ, or this computer's own server does not answer, the panes would start without the job folder:

```text
stampede new: the Rex server at ssh://<host> runs on another computer: its panes would start there, without this job's folder. Run stampede on that computer (docs/REX.md#a-job-on-another-computer)
```

That line exits 2. A server that does not answer exits 1. A real run, 3 Dec 2026, from a plain terminal with `REX` set, the job root a scratch folder; nothing was made:

```text
$ stampede new --rex --rex-server ssh://nosuchhost.invalid --file ask.md --cwd <repo> --name remote-check
on Rex (--rex), repo <repo>, server ssh://nosuchhost.invalid
stampede new: the Rex server at ssh://nosuchhost.invalid does not answer (connecting to Rex server ssh://nosuchhost.invalid: ssh could not connect to the host (ssh://nosuchhost.invalid): ssh: Could not resolve hostname nosuchhost.invalid: nodename nor servname provided, or not known); stampede never starts a server
```

`herdr-doctor --rex` checks the server `REX_SERVER` names, and that it runs on this computer. The real output, 3 Dec 2026, on a Mac running Rex, with `REX_SERVER` set to its own server's socket and cropped to the Rex lines:

```text
$ REX_SERVER=unix://<its socket> stampede doctor --rex
ok rex at <its path>
ok rex 1.0.0-preview.1 (API revision 31)
ok Rex server answers at unix://<its socket>
ok Rex server at unix://<its socket> runs on this computer
ok backend rex
```

A server that does not answer is `PROBLEM Rex server at <server> does not answer (this check never starts it)`, and one on another computer is `PROBLEM Rex server at <server> runs on another computer, or this computer's own does not answer: run stampede on the computer of its server`.

Tested: the unit tests and the cross-client suite, against the fake Rex; and read-only against a real Rex on one Mac (the lines above). Not run: a job on a real second computer.

## One Rex job, start to finish

A real run, 2 Dec 2026, in a scratch repo, from a Claude chat in a Rex pane that relays the owner's answers (so `--front-door`). `$J` is the job folder `new` prints; ids and paths are cropped.

```text
$ stampede new --rex --front-door --file ask.md --cwd <repo> --name rex-live-in --lead-effort medium
on Rex (--rex), repo <repo>
hook pre-push installed in <repo>/.git/hooks/pre-push: a job's agent cannot push to the default branch without the gate
in the Rex session stampede-rex-live-in (session:01a238e5-...): open it in the Rex app to watch
lead-rex-live-in $J
$ stampede wait $J                      # the front door, in the background: each item the lead posts
# 001 post
Plan written: two workers (claude-w, codex-w) in tab build; then local commit on scratch-hello and one push gate (never pushed).
```

The lead, in its own pane, wrote each worker's brief and started it in the tab `build` (its first try was refused, with nothing opened, because its briefs lacked the sections a brief needs):

```text
$ fleet-job start $J claude-w --kind claude --brief $J/briefs/claude-w.md --tab build --cwd <repo>
STARTED claude-w (Rex pane block:01a238e5-f40b-..., tab build)
$ fleet-job start $J codex-w --kind codex --brief $J/briefs/codex-w.md --tab build --cwd <repo>
STARTED codex-w (Rex pane block:01a238e5-f9f0-..., tab build)
```

Each worker wrote its file and told the lead. Then `tell`, from the chat:

```text
$ stampede tell $J claude-w "Reply to the lead with fleet-job tell: the word ping, nothing else"
DELIVERED claude-w (inbox file)
$ stampede tell $J codex-w "Say pong in your pane, nothing else"          # while it works
FAILED codex-w (working: tell it after its turn)
$ stampede tell $J codex-w "Say pong in your pane, nothing else"          # after its turn
SUBMITTED codex-w
```

The lead committed both files on a local branch and asked for a gate. The chat, an agent in a Rex pane, tried to record the yes itself, and was refused, with its `REX_` variables and without them:

```text
GATE 45d3e223e84f posted to the front door as outbox 002; act after stampede gate-ok $J 45d3e223e84f --sha <the commit you act on> prints APPROVED, or on the owner's yes typed in your pane
$ stampede approve-gate $J 45d3e223e84f --sha 6790bae5... --digest dd2e3b05b5ed8e0c --by "owner in chat: yes"
stampede approve-gate: approve-gate runs only outside Rex and Herdr (a plain terminal, or over ssh), from the front door that started the job: an agent's own say-so never counts. The owner answers the front door in chat, or types yes in the lead's pane
$ stampede gate-ok $J 45d3e223e84f --sha 6790bae5...
stampede gate-ok: gate 45d3e223e84f has no recorded yes: wait for it, or the owner's yes typed in your pane
$ stampede tell $J lead 'GATE 45d3e223e84f NO: do not push, finish now'
DELIVERED lead-rex-live-in (inbox file)
```

The lead finished; nothing was pushed:

```text
$ fleet-job finish $J "Both workers wrote their files; committed 6790bae on local branch scratch-hello; push gate answered NO, nothing pushed."
the Rex session stampede-rex-live-in stays open for reading: rex kill session:01a238e5-... closes it
FINISHED $J
```

A second job, started from a plain terminal's environment (no `REX_` variable, `rex` not on `PATH`, `REX` set), got its own session the same way, and its lead ran `finish` as its ask said.
Since 3 Dec 2026 the close line names the job's server ([A job on another computer](#a-job-on-another-computer)): for this job, made in a Rex pane, `rex -S <its server> kill <session>`.

## Telling an agent

`stampede tell <job> lead "..."`, and a tell to a Claude worker, add a line to the agent's inbox file, which its hooks read, as on the Herdr TUI. Nothing types into the lead's pane.
A tell to a Codex worker types the line into its pane, under every rule of `herdr-send`, a little stricter:
- never into the pane the owner may be typing in: the focused pane of the session's active tab;
- never into a working agent, one held at a dialog, or a pane where nothing reports a status;
- never over a draft: an idle prompt with text in it is refused, never cleared (on Rex the draft may be yours);
- one tell at a time per agent: the checks, the line and its Enter, then the next;
- the line goes in as one line, then Enter, and counts as `SUBMITTED` only when the status moves within 15 seconds. An Enter the CLI dropped is pressed once more, only while the pane is not focused and its prompt holds the line as typed.

It prints `SUBMITTED <name>` or `FAILED <name> (<why>)`, and exits 2 on a `FAILED`.

## Questions and gates

- **A job started locally** (no `--front-door`) has no phone yet. `stampede ask` and `ask --gate` are refused: the lead asks you with its own question card in its pane, and your yes typed there counts for a gate, as on the TUI. A merge or a push to the default branch takes only a recorded yes, which such a job cannot get: those stay yours to do.
- **A `--front-door` job** works as on the TUI: questions and gates go to the outbox, the front door relays them with `stampede wait`, and records your yes with the item's `approve-gate` line.
- **`approve-gate`, and `approve` in a `--front-door` job, never run inside Rex**, as inside Herdr: an agent's own say-so never counts. (On a job started locally, `approve`, the plan's yes, is the owner's to run, on every backend.) stampede knows it is inside Rex by `REX_BLOCK`, or by a Rex process (`rex` or `Rex`) above it, and refuses when it cannot tell. Run the line in a plain terminal, or over ssh.

## What is not built for Rex yet

| you ask for | you get |
|---|---|
| a bot's job (`HERDR_EVENTS_OWNER` set) | refused: the bot relay is not built for Rex; start it on the Herdr TUI or Herdr Core |
| `--lead codex` | refused: a Rex job runs a Claude lead |
| `start --kind cursor`, `hermes` or `kimi` | refused: start claude or codex |
| `start --pane`, `--parent`, `--outlive-parent`, or a program after `--` | refused: `--tab` and `--cwd` place an agent |
| `ask`, `ask --gate` on a job started locally | refused: ask in your own pane, or start the job with `--front-door` |
| `reopen`, `snapshot`, `next`, `tree`, `close` | refused: not built for Rex jobs |
| finish closing the session | `finish` leaves it open for reading, and prints the line that closes it: `rex -S <server> kill <session>`, or `env -u REX_SERVER rex kill <session>` |
| no Rex server | `Rex is not running: open the Rex app (stampede never starts its server)` |
| a server that does not answer (`--rex-server` or `REX_SERVER`) | `the Rex server at <server> does not answer (<what rex said>); stampede never starts a server` |
| a server on another computer | refused: run stampede on that computer ([above](#a-job-on-another-computer)) |

Planned, in [STATUS.md](STATUS.md): hearing status from `rex events` instead of asking, a Codex lead, a backstop for inbox lines a hook missed, reopen, the phone, the bot relay, Cursor, Hermes and Kimi workers, and starting a job on another computer from this one.
The design, with the four questions answered before the build: [the Rex design](superpowers/specs/2026-12-02-rex-backend-design.md). The lead's playbook: [references/rex.md](../skills/herdr-fleet/references/rex.md).
