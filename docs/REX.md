# Rex

This page shows how a job runs on Rex, a preview and the fourth place a job can run.
A job runs here only when you ask for it. The default is the Herdr TUI.

- [When a job runs on Rex](#when-a-job-runs-on-rex)
- [The parts of a Rex job](#the-parts-of-a-rex-job)
- [Check the computer first](#check-the-computer-first)
- [The Rex CLI](#the-rex-cli)
- [A job on another computer](#a-job-on-another-computer)
- [One Rex job, start to finish](#one-rex-job-start-to-finish)
- [Telling an agent](#telling-an-agent)
- [Questions and gates](#questions-and-gates)
- [A lead other than Claude](#a-lead-other-than-claude)
- [Status heard from Rex](#status-heard-from-rex)
- [A bot's job on Rex](#a-bots-job-on-rex)
- [What Rex trusts](#what-rex-trusts)
- [What is not built for Rex yet](#what-is-not-built-for-rex-yet)

Rex is a terminal app for macOS; its server and `rex` CLI also run on Linux. Its server (a program that keeps running in the background) holds sessions; a session holds tabs, and a tab holds panes. Its `rex` CLI drives it: the CLI calls a tab a window and a pane a block.
An agent in a Rex pane reports its status (`idle`, `working`, `done`, or `blocked` at a dialog), as it does in Herdr.
stampede was built against Rex 0.1.0-preview.25 (API revision 24), Claude Code 2.1.334 and Codex 0.173.0; the status watcher was run on Rex 1.0.2 (API revision 37) on 5 and 6 Dec 2026, and a bot's job on 5 Dec. Rex is a preview, so its CLI may change: `herdr-doctor --rex` names the oldest Rex it accepts.

## When a job runs on Rex

A job runs on the Herdr TUI by default. It runs on Rex only when you ask:
- with `--rex` on `stampede new`, for one job;
- with the setting `backend = "rex"` (`stampede config set backend rex`), for every job.

`auto` never picks Rex, not even inside a Rex pane: choose it on purpose. Inside a Rex pane, `stampede new` with no flag is refused for want of a Herdr pane, and the refusal ends `inside Rex, add --rex`.
`--rex` with a flag of another backend (`--core`, `--relay`, `--pane`, `--workspace`, `--app-space`, `--space`, `--max-helpers`) is refused: drop one of them. A flag of another backend also wins over the setting.

It works from a plain terminal (with the Rex app open) and from inside a Rex pane. Either way the job gets a new Rex session of its own.

## The parts of a Rex job

The session takes the job name. If a bot starts the job, stampede adds a dash and the bot's short name from `HERDR_EVENTS_OWNER` unless the name already ends with that suffix.
For example, the bot `alpha` starts a session named `build-alpha` for either `build` or `build-alpha`. A local job named `build` stays `build`.

| stampede | Rex | made by |
|---|---|---|
| the job | one session named `<job name>` locally or `<job name>-<bot>` for a bot | `stampede new --rex` |
| the lead | the first pane, in the tab `lead`, labelled `lead-<name>` | `new` |
| a workstream | a tab, labelled with its name (`start --tab` for a separate workstream or after four agents) | the first `start` in it |
| a worker | a pane in the lead tab by default, labelled with the worker's name | `start`: a new tab, or a split of the tab's largest agent pane, to its right when it is wide, else below it, so four make a two by two grid ([`helpers.layout`](CONFIGURE.md): `columns` or `rows` split the tab's last agent; when Rex does not show the layout, right of the tab's newest agent); a name whose pane is still there is refused |

- **The lead** is Claude Code, or any agent CLI on your `PATH` with `--lead <kind>` ([A lead other than Claude](#a-lead-other-than-claude)). The pane's command is the agent CLI itself, with the brief pointer as its first prompt where that CLI takes one; for a CLI that takes none, stampede types the pointer in once it may, by the rules for that lead. Nothing is typed into a shell. The pane stays open after the CLI ends, showing its last screen.
- **Accounts.** Set `CODEX_HOME` or `CLAUDE_CONFIG_DIR` when you run `new`, or use [account folders](CONFIGURE.md#account-folders). Every Rex pane gets the saved choices, even when a helper starts from a different login shell. A later `start` uses the same choices. Rex has no `reopen` command.
- **The repo** is `--cwd`, else the git root of the folder `new` runs in, under `trust_root`. A worker starts in the repo or in `--cwd <dir>`, for example its own worktree. With [`--clean-room <dir>`](CLI.md#clean-rooms), Rex opens the pane in the room. The worker gets a copy of the brief without `--add-dir <job>`. Its environment still includes `STAMPEDE_JOB_DIR`. A [targeted fix](CLI.md#targeted-fixes) also gets copies of the named files in a fresh room.
- **Focus.** Every pane opens with focus left where it is. `rex new` does not show the new session; open it in the Rex app by its label.
- **What lives where.** Rex holds the panes and their status. The job folder holds the ask, the plan, the briefs, the reports and your gates, as on every backend, plus `backend` (`rex`), `rex.json` (the server, the session, the tabs and each agent's pane) and `workspace` (the job's key, `rex-<12 hex>`). Every agent runs with that key in `STAMPEDE_JOB_KEY`, the job folder in `STAMPEDE_JOB_DIR`, and your `PATH` and settings as on Herdr Core (Rex would give it the login shell's), so the `pre-push` hook knows it is a job's agent and finds the job ([Safety](SAFETY.md)).
- **Only its own session.** Every `rex` call stampede makes names the job's session (`-s`), so a job can only reach its own panes, and passes `--autostart=false`, so it never starts a Rex server.

## Check the computer first

Install and open the Rex app (on Linux, start its server), then run `stampede doctor --rex` ([Setup](SETUP.md#rex)). It finds the `rex` CLI even where it is not on `PATH` ([The Rex CLI](#the-rex-cli)).

```text
$ stampede doctor --rex
...
ok rex at ~/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex (from the Rex app's place on macOS)
ok rex 1.0.2-snapshot.3291 (API revision 47)
ok Rex server answers
ok backend rex
...
```

The real output, 17 Dec 2026, on macOS, from a shell with only `/usr/bin:/bin` on `PATH`, no `REX` and no settings file, cropped to the Rex lines. With the Rex app closed the third line is `PROBLEM Rex server not running: open the Rex app (this check never starts it)`, exit 1.

## The Rex CLI

stampede finds the `rex` CLI one way everywhere: `stampede new --rex`, the Rex watcher, `stampede doctor --rex` and `install.sh` share one lookup (`herdr_rex_cli` in `herdr-platform`). It takes the first of these:

1. `REX`, from the environment, else from your settings file (`~/.config/stampede/config`). When `REX` holds a value it is the only place looked, so a `REX` that names no program is an error and a wrong setting shows. An empty `REX` in the environment counts as unset, and hides the settings file's.
2. `rex` on `PATH`.
3. `$REX_BIN_DIR/rex`. Rex sets `REX_BIN_DIR` in each of its panes.
4. Where the Rex app keeps it on macOS: `~/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex`.
5. Where Rex installs it on Linux ([Rex's install page](https://www.superlogical.com/rex/docs/linux/installation)): `~/.local/bin/rex` (`--user`), then `/usr/local/bin/rex` (`--tarball`), then `/usr/bin/rex` (a package).

It only looks. It never runs the CLI, so it never starts the Rex server or app. A shell that does not read your profile, such as a command over `ssh` or a service, still finds one. With `REX` saved (below), every caller finds that same one unless its environment sets `REX`. Without it the Rex watcher, which puts `~/.local/bin`, `/opt/homebrew/bin` and `/usr/local/bin` first on its `PATH`, may pick another copy than your shell does.

`install.sh` saves the CLI it finds as `REX` in the settings file, as one line: `REX='<path>'  # the Rex CLI, saved by install.sh`. So every later shell finds that one first, unless its environment sets `REX`. It prints one line about it, in this order. `skip saving REX: <why>` when the lookup finds no CLI, for example because `REX` names no program. Else `ok REX: <file> sets it already; left as is` when the file has a `REX` line, whatever it holds. Else `saved REX=<path> in <file> (from <where>)`, or `skip saving REX: <why>` when it cannot, for example when it cannot write the file or the line would take it past what the scripts read (4 KB or 100 lines). With `--dry-run`, `would save REX=<path> in <file> (from <where>)` takes the place of `saved`, and it writes nothing. A skip or `ok` leaves the file as it is. To undo it, delete the line.

`stampede doctor --rex` says which CLI it used and where from: `ok rex at <path> (from <where>)`. It looks with your own `PATH`, as `stampede new --rex` does. With none found it prints `PROBLEM no Rex CLI found: not on PATH, nor at <each place it looked>; install Rex, or set REX in <your settings file> to its full path; Rex 0.1.0-preview.25 or later`. When `REX` names no program it prints `PROBLEM <REX> not found: REX in <where> names no program; ...`.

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

A real run, 2 Dec 2026, in a scratch repo, from a Claude chat in a Rex pane that relays the owner's answers (so `--front-door`). `$J` is the job folder `new` prints. IDs and paths are cropped. The example uses the current session name and close command.

```text
$ stampede new --rex --front-door --file ask.md --cwd <repo> --name rex-live-in --lead-effort medium
on Rex (--rex), repo <repo>
hook pre-push installed in <repo>/.git/hooks/pre-push: a job's agent cannot push to the default branch without the gate
in the Rex session rex-live-in (session:01a238e5-...): open it in the Rex app to watch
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
the Rex session rex-live-in stays open for reading: rex -S <server> kill session:01a238e5-... closes it
FINISHED $J
```

A second job, started from a plain terminal's environment (no `REX_` variable, `rex` not on `PATH`, `REX` set), got its own session the same way, and its lead ran `finish` as its ask said.
Since 3 Dec 2026 the close line names the job's server ([A job on another computer](#a-job-on-another-computer)): for this job, made in a Rex pane, `rex -S <its server> kill <session>`.

## Telling an agent

`stampede tell <job> lead "..."`, and a tell to a Claude worker, add a line to the agent's inbox file. A Claude agent's hooks read it, as on the Herdr TUI, and nothing types into a Claude lead's pane; any other lead gets the line typed in ([A lead other than Claude](#a-lead-other-than-claude)).
A tell to a Codex worker types the line into its pane, under every rule of `herdr-send`, a little stricter:
- never into the pane the owner may be typing in: the focused pane of the session's active tab;
- never into a working agent, one held at a dialog, or a pane where nothing reports a status;
- never over a draft: an idle prompt with text in it is refused, never cleared (on Rex the draft may be yours);
- one tell at a time per agent: the checks, the line and its Enter, then the next;
- the line goes in as one line, then Enter, and counts as `SUBMITTED` only when the status moves within 15 seconds. An Enter the CLI dropped is pressed once more, only while the pane is not focused and its prompt holds the line as typed.

It prints `SUBMITTED <name>` or `FAILED <name> (<why>)`, and exits 2 on a `FAILED`.

## Questions and gates

- **A bot's job** works as on Herdr Core: its questions, gates and posts are events on the bot's route, and the bot records your yes over ssh ([A bot's job on Rex](#a-bots-job-on-rex)).
- **A job started locally** (no `--front-door`) has no phone yet. `stampede ask` and `ask --gate` are refused: a Claude lead asks you with its own question card in its pane, and your yes typed there counts for a gate, as on the TUI. A Codex lead can get no gate approved ([A Codex lead](#a-codex-lead)). A merge or a push to the default branch takes only a recorded yes, which such a job cannot get: those stay yours to do.
- For a build, use the [results and yes or no question](SAFETY.md#review-a-build) on the same card or chat gate. Local Rex still has no phone.
- **A `--front-door` job** works as on the TUI: questions and gates go to the outbox, the front door relays them with `stampede wait`, and records your yes with the item's `approve-gate` line.
- **`approve-gate`, and `approve` in a bot's job or a `--front-door` job, never run inside Rex**, as inside Herdr: an agent's own say-so never counts. Such an `approve` also takes only a plan exactly as the lead posted it: it refuses a plan changed since the post, or a post's copy that differs from it now. The post's copies in `outbox/<n>/` are read-only (an older stampede's stay writable), so an edit in place fails. `approve` cannot see what the bot or the front door read: a copy replaced after the post and put back before the yes goes unseen, as [What Rex trusts](#what-rex-trusts) says. (On a job started locally, `approve`, the plan's yes, is the owner's to run, on every backend.) stampede knows it is inside Rex by `REX_BLOCK`, or by a Rex process (`rex` or `Rex`) above it, and refuses when it cannot tell. Run the line in a plain terminal, or over ssh.

## Status heard from Rex

`herdr-event-rex` listens to Rex instead of asking it. launchd keeps it running on macOS ([watchdogs](../remote/watchdogs.md#the-rex-watcher)), and a systemd user service on Linux ([LINUX.md](LINUX.md#the-rex-watcher)), and it keeps one `rex do -s <session> rex-watch.lua` for each open Rex job: it hears only that job's session, and stops once the job is finished. A watch that ends starts again 30 seconds after it ended; one that will not stop is killed after 5 seconds. Its Lua comes from [rex-grokbot-bridge](https://github.com/smarzban/rex-grokbot-bridge) (MIT, by Saeed Marzban).
It hands each event to `fleet-job _rex-event`, which finds the agent by its pane in `rex.json`:

- **Each status change, at once**, and a **notice** when a `done`, `blocked` or `idle` held for 3 seconds, so a flicker reaches a bot once. A fast `working` then `idle` is still a turn end. A program can report more than one status record, such as a permission dialog's own: each change names its record, the records one removal drops are one change, and the pane's state is made from all its live records, `blocked` first, then `working`, then the one that changed last. Rex removes a program's records before it reports its exit, so with no record left the last state stands: a pane blocked when its records went and its CLI failed is `dead`, not a turn end.
- **A program exiting**, and **a pane closing**.
- **Attach**: each time a watch starts, it reads every status record of every pane once (a pane whose program ended counts as read), so a lead already waiting at a dialog, or a pane closed while nothing watched, is heard. A state already on record is no news.

With them it does three things:

- **One line for each turn and each end.** A worker's turn end and a pane that is gone are lines in the lead's `inbox.log`, written by the agent's own hook. The hook and the watcher share one record per pane, `<job>/rex-events.json`: whoever comes first writes the line, and the other writes none. When no hook wrote it within 10 seconds, the watcher writes `TURN <agent> (heard from Rex: done)` or `GONE <agent> (heard from Rex: pane closed)`. A hook that comes later writes no second line, though a report it names is still announced. A changed report's `REPORT` line stands for the turn that wrote it; a later turn whose report is unchanged gets `TURN <agent> (its report is unchanged)`. A turn is the pane's turn as Rex numbers it: each `working` or `blocked` after a turn end begins one, so a dialog then `idle` is a turn, and a turn end with no start before it is a turn of its own. While the job is watched (`doctor --rex` says so), a second claim of the same turn, by a hook or the watcher, writes nothing, so a hook that fires twice for one turn writes one line. While it is not, nothing numbers its turns, so each turn end a hook reports is a line, and a hook that fires twice writes two. A hook claims for the pane it runs in (`REX_BLOCK`), and an old pane of a reused name tells nothing. The record of a line is kept only once the line is in `inbox.log`, so a failed write stops no later one. A line the watcher could not write (`NOT WRITTEN ...` in its log) stays due, with its pane's later lines behind it, and is written at the job's next Rex event or attach.
- **A line the lead's hook missed.** When the lead's turn ends with lines its file hook did not take, a bot's reply in `inbox/<lead>.md` included, each such file gets one line, `UNREAD <lead>: your file hook did not take the <n> line(s) before this one in <file>; they come with it`. That makes its hook fire again, and it takes every line since its last read, once. Nothing is typed into its pane. A Codex lead has no file hook: its turn end starts the deliverer, which types the lines ([A Codex lead](#a-codex-lead)).
- **A bot's alert**, in a bot's job only. A notice of `done`, `blocked` or `idle` right after a turn, and `dead` (a pane that ended while working or blocked, unless its CLI exited 0) go to `herdr-event-post` as source `rex`, with the agent, its tab, `previous_state` and the pane's last 40 lines (`output_tail`; a closed pane has none). Each names its episode (`event_id`), so a second dialog in the same pane is a new event and a repeat is not. Each alert stays in the pane's record in `<job>/rex-events.json` until `herdr-event-post` takes it: one it failed to queue is logged as failed and sent at the job's next Rex event, or the next time the watch starts, even once its pane is gone. It is queued marked `owned`, so if its route loses its URL before it is sent, `herdr-event-flush` holds it in `dead/` and logs it. While the job is open, `done` and `idle` stay on the machine.

A job started locally or with `--front-door` sends none of these, and nothing else of its Rex panes either: `herdr-event-post` keeps every event of a Rex job whose folder names no bot on this computer, from the watcher, `finish` or the owner's Claude and Codex hooks in its panes (`StopFailure` and permission prompts included), while it is open and after `finish`.

The one-time checks stay: `new` and `start` read a new pane's status until it is ready, for up to 60 seconds, and `tell` reads it before it types. Until a new Claude pane works, `new` and `start` read its screen too, and no other kind's: on Claude's prompt about one new project MCP server, with "Continue without using this MCP server" selected, they press Esc once, which leaves the server off, and print a line that says so; after that key, `BLOCKED` comes only at the 60 seconds, since a `blocked` record may still be the prompt's own. `BLOCKED <agent>: Rex shows it at a dialog` means a record says `blocked`. `NO_STATUS <agent>: no status yet after 60s, which is no proof of a dialog` means nothing reported a ready status: the CLI may still be starting, or wait at a startup dialog that reports none, as Codex does at its trust screen. A lead that reports no status does not wait the 60 seconds: once its program runs, its screen stood still for 5 seconds and, where stampede has a reader for its prompt, that prompt reads empty, it counts as started; a reader that reads a dialog or a draft keeps the wait ([A lead other than Claude](#a-lead-other-than-claude)). Both exit 0: look at the pane, clear a dialog if one shows, then run the printed `tell` line if it sits idle. Once a new pane is on record in `rex.json`, `new` and `start` also hear its records once, as an attach does, and again after the start, up to three times a second apart, when Rex did not answer that read, so what it reported before the watcher knew its pane, such as a dialog for a bot, is heard. When Rex answers none of those reads, it is not: the start's own line, such as `BLOCKED`, still shows it to the lead. That read waits for a `finish` in progress, as the watcher's events do, and reads nothing once the job is finished. That read, and an attach's, never overwrites a newer event of the pane the watcher heard meanwhile: it is read again, up to three times. A pane with no record is never taken for a dialog, nor for gone: the front door's `wait` says `LEAD_GONE` only when the lead's pane is gone or the watcher heard its CLI exit, and otherwise looks for its card, or keeps waiting.
`stampede doctor --rex` checks the watcher: `ok Rex watcher local.herdr-event-rex running (heartbeat 5s old)` (on Linux `ok Rex watcher herdr-event-rex running ...`, its systemd user service) and a line per open job: `ok Rex job rex-<12 hex> watched` once its watch has read every pane of the job, a pane whose program ended counting as read though Rex keeps it open (the watch's own attach acknowledged it, with the token the watcher expects of it, so an older watch never undoes it), `ok Rex job rex-<12 hex>: its watch is attaching` before that (a watch whose attach did not end in `ok`, or `stale` for an older watch, because it could not read a pane or its handler gave no answer in time, attaches again after 5, 10, 20 and 40 seconds, then every minute), or the fix on one line. While a job is watched, Rex numbers its panes' turns, so a hook's second claim of a turn writes nothing. Without the watcher, a job still runs: a bot hears only what its agents' own hooks post (a permission prompt, a `StopFailure`), nothing Rex reports (`blocked`, `dead`), and a line a hook missed waits for the next one.

Two real runs on Rex 1.0.2. On 6 Dec 2026 a scratch pane reported `working`, a `done` that lasted one second, then `blocked` for five seconds, and exited 1. The watch handed on these events: the short `done` as a status but no notice, and the `blocked` as both.

```text
{'event': 'attach'}
{'event': 'status', 'state': 'working', 'record': ''}
{'event': 'status', 'state': 'done', 'record': ''}
{'event': 'status', 'state': 'blocked', 'record': ''}
{'event': 'notice', 'state': 'blocked', 'record': ''}
{'event': 'exited', 'exit_code': 1}
{'event': 'closed'}
```

On 5 Dec 2026, a bot's job ([below](#a-bots-job-on-rex), with a local stand-in for the bot's webhook): its one worker ran a ten-minute command, and its pane was closed while it worked. The worker's own hook wrote `GONE slow-w other` to the lead's inbox, so the watcher wrote no line of its own; the lead posted and finished. The relay's log, `~/Library/Logs/herdr-events.log`, times and ids cropped:

```text
23:24:57 job-skip (turn end while a job is open): claude pane=block:01a24886-1aab-... state=Stop workspace=rex-bfa103f8f132
23:25:00 job-skip (turn end while a job is open): rex pane=block:01a24886-1aab-... state=done workspace=rex-bfa103f8f132
23:25:17 queued ...: rex pane=block:01a24886-4e86-... state=dead owner=standin route=standin
23:25:21 queued ...: stampede pane=- state=post owner=standin route=standin
23:25:22 queued ...: stampede pane=- state=done owner=standin route=standin
```

The watcher's own log, `~/Library/Logs/herdr-event-rex.log`, has a line per watch started and stopped, and one per thing it did, such as `RELAY dead slow-w: queued ...` with what `herdr-event-post` did. After `stopped watching`, it has the `Error: interrupted` of the `rex do` it stopped. Once `finish` clears the job, the lead's last turn end is an ordinary one and reaches the bot, as on Herdr Core.

## A lead other than Claude

`stampede new --rex --lead <kind>` starts any agent CLI on your `PATH` as the lead, in the tab `lead`; a CLI that is not on `PATH` is refused before anything is made. Its program, flags, first prompt and prompt reader come from one table, `leads.py` ([CONTRIBUTING.md](../CONTRIBUTING.md)); a name with no row there runs as its own program with no flag of stampede's, takes no first prompt and has no reader. `--fork` takes a Claude lead only, and workers stay Claude or Codex.

Such a lead has no file hook, so its inbox is typed into its pane: each line for it (your `tell`, a worker's report, a `TURN` or `GONE` line) goes to its inbox, and the deliverer types the unread lines into its pane as one prompt, marked `[fleet-job inbox for <lead>, not typed by the owner]`. It runs after each line, and when the lead's turn ends. The brief pointer of a CLI that takes no first prompt goes in the same way, at the start. Which rule types it depends on what the lead's pane shows at that moment, read live, never on a list:

| the lead gives | stampede types when | the line counts as read when |
|---|---|---|
| a status and a prompt reader (Claude, Codex, Hermes, Grok, Kimi; Gemini with its status extension) | it is idle or done and its prompt reads empty; then the line, then Enter | its status moves |
| a status, no reader | it is idle or done; the line is pasted with no Enter, and Enter follows only once the paste shows on its screen | its status moves |
| no status | its program runs, its screen stood still for 1.5 seconds and, where it has a reader, its prompt reads empty; then the same paste, and Enter only once it shows | where it has a reader, its prompt reads empty again after the Enter, or 15 seconds on its screen shows no prompt at all (a dialog the line opened); with no reader, its screen moves after the Enter |

What stampede cannot see for each, and what it does instead:

| the lead gives | stampede cannot see | so it |
|---|---|---|
| a status and a reader | nothing it needs | types as above; a draft holds the line back, and is never cleared |
| a status, no reader | a draft you left in its prompt | sends your draft with the line |
| no status, a reader (Gemini without its [status extension](GUIDE.md#use-one-job-start-to-finish)) | whether it works or waits at a dialog; and whether a line was sent, when a dialog covers its prompt right after the Enter (it counts as sent, so it is never typed twice) | types only into a still screen whose prompt reads empty, and presses no Enter until the paste shows; a draft holds the line back, and is never cleared |
| no status, no reader | whether it works, waits at a dialog, or holds a draft; and whether a line was sent, when something else on its screen moved after the Enter | types only into a still screen, presses no Enter until the paste shows (so a dialog that shows no typed text gets no Enter), and sends a draft with the line |

For every lead but the first kind, `new` and `start` print one line that says what stampede cannot see, for example `lead-x reports no status to Rex, so stampede cannot see whether it works, waits at a dialog or holds a draft: ...`, before the started line, and `--json` carries it in the field `unseen`.

- **It fails closed.** When a check cannot tell, nothing is typed, the lines stay unread and the deliverer's log has `FAILED <lead> (<why>)`. A paste goes only into a program that has turned on bracketed paste (Rex's `modes`), so it arrives as one paste and never as keys a CLI could take for its own shortcuts. A paste that did not show gets no Enter, and a line that did not count may sit in its prompt: from the moment a paste is sent until its line counts, every way it can fail, Rex not answering included, holds the pane, and nothing more is typed there until its screen changes.
- **A lead with neither a status nor a reader** counts a line as sent once its screen moves after the Enter. stampede cannot tell that from a line still sitting in its prompt while something else on the screen moved, such as a clock, or a plain program that keeps the typed line in place. If such a lead does not react to a line, look at its pane: send or clear what sits in its prompt, then `tell` it again.
- **One exception to the focus rule: the job's own lead.** The lead is the focused pane of its session, the pane you look at. The deliverer types there all the same, as on the Herdr TUI; workers keep the rule. While it works, waits at a dialog, holds a draft it can read or shows a moving screen, the deliverer looks again every 5 seconds; after 4 hours it gives up and tells whoever started the job. So finish what you type in the lead's pane: a draft there holds its inbox back where stampede can read it, and goes out with the next line where it cannot.
- **Only the recorded yes counts.** stampede types into its pane, so a yes typed there never opens a gate. In a bot's job or a `--front-door` job, a gate goes through `ask --gate` and opens only once `gate-ok` prints `APPROVED`.
- **A job started locally has no phone**, so `ask` is refused and no gate can be approved: the lead stops at a gate and says so in its report. An undecided question is its last message, and you answer it in its pane.
- **A status other than idle or done holds the line too.** Kimi keeps the status `error` after a failed turn, even at its empty prompt, so it gets nothing typed (`FAILED <lead> (status error)` in the deliverer's log) until its status changes: type in its pane, or fix what failed.
- **`wait` and the watcher** do not take a lead with no status for gone or blocked: `LEAD_GONE` comes only once its pane is gone or Rex heard its program exit.
- **A restarted lead.** Once its old pane is closed, `stampede start <job> <lead> --kind <kind> --brief <job>/briefs/<lead>.md` starts it on any CLI, and rewrites its brief for that CLI.

A live run on 18 Dec 2026 (Rex 1.0.2, Hermes 1.0.6, a Claude Code 2.1.352 worker), with `--front-door`. This example shortens paths and uses the current session name. Hermes reports its status and has a prompt reader, so it is typed by the first rule and `new` prints no line on what it cannot see:

```text
$ stampede new --rex --lead hermes --front-door --name merged-hermes --file ask.md --cwd repo3
in the Rex session merged-hermes (session:...): open it in the Rex app to watch
lead-merged-hermes $J
$ stampede tell $J lead "build-rex, idle tell: reply only with the word one."     # then two more: with a draft in its prompt, and while it works
DELIVERED lead-merged-hermes (inbox file; typed into its pane once it is idle)
$ tail $J/hooks/deliver.log
2026-12-18 09:52 SUBMITTED lead-merged-hermes      # idle, its prompt empty
2026-12-18 09:53 FAILED lead-merged-hermes (a draft is in its prompt, or a prompt stampede does not know: stampede never clears one)
2026-12-18 09:54 SUBMITTED lead-merged-hermes      # once the draft was cleared by hand
2026-12-18 09:55 FAILED lead-merged-hermes (working: tell it after its turn)
2026-12-18 09:55 SUBMITTED lead-merged-hermes
$ stampede gate-ok $J b1d44ec5de0d --sha 108f50cb...
stampede gate-ok: gate b1d44ec5de0d has no recorded yes: wait for it
```

Hermes took its brief pointer in its command (`hermes chat -q "<pointer>"`), so nothing was typed at start. It started one Claude worker, got its report line typed in, and asked a merge gate. A line sent while a half-typed draft sat in its prompt was held, the draft untouched, and went in once the draft was cleared. A yes typed into its pane opened nothing (`gate-ok` as above, and Hermes said so); the `tell ... 'GATE b1d44ec5de0d NO: ...'` line from the gate's outbox item declined it, and the lead finished. A stand-in CLI that reports no status started with its line, took a `tell` once its screen stood still, and held one sent while its screen moved (`FAILED ... (it reports no status and its screen is moving: tell it once it stands still)`, three times, then `SUBMITTED`). `cat`, which never turns on bracketed paste, got nothing typed: `BLOCKED lead-x: its brief pointer did not go in (... its program has not turned on bracketed paste, so a paste would arrive as keys: stampede types nothing)`. Signed out, Grok and Kimi stopped at their first screen and `new` printed `BLOCKED`; Gemini stopped at its folder-trust dialog, which reports no status, and `new` printed `NO_STATUS`. A paste that does not show, and a draft that goes out with the line where stampede has no reader, were tested against the fake Rex only.

### A Codex lead

`stampede new --rex --lead codex` starts Codex with its notify hook, the network on, and its brief pointer as its first prompt. Its model and effort are the settings `lead.codex.model` and `lead.codex.effort`. It reports its status and stampede reads its prompt, so it is typed into by the first rule above.

```text
$ stampede tell $J lead "Take the second option"
DELIVERED lead-demo (inbox file; typed into its pane once it is idle)
```

That line is from a live run on 17 Dec 2026 (Rex 1.0.2, Codex 0.177.3): the lead got its lines typed while idle, and a line that came while it worked was typed after its turn. A draft in its prompt, a bot's job and a gate were tested against the fake Rex only.

## A bot's job on Rex

A bot over ssh starts a Rex job as it starts a Core one, with its slug in `HERDR_EVENTS_OWNER`:

```bash
stampede doctor --rex                    # with the Rex watcher; stop on a PROBLEM
HERDR_EVENTS_OWNER=<bot> stampede new --rex --file <ask.md> --cwd <repo>
```

- **Its owner.** `new` records the bot in `<job>/owner` and tags the job's key: `~/.config/herdr-events/owners/rex-<12 hex>` holds `owner=<bot>`. A bot's job takes no `--front-door`: a bot relays its own jobs.
- **What reaches the bot**, on its own route: the lead's questions, gates and posts, and the one `done` from `finish` (source `stampede`), after any alert of its panes still waiting (queued together, so the relay sends each pane's newest, as after an outage), and after an event the watcher was handing over as `finish` began (one it hands over after counts for nothing); `finish` only queues while the watcher waits for it, and sends once it is done, so a slow webhook never holds the watcher off; and from the watcher, a pane that is `blocked` or `dead` (source `rex`). The owner's Claude and Codex hooks in a job's pane name the pane, the job's key and its folder (`STAMPEDE_JOB_DIR`), so a plain turn end stays on the machine while the job is open, and their `StopFailure` and permission prompts go to the bot.
- **Only that bot.** Every event of the job, from the watcher, `stampede` or the hooks, goes to the bot recorded in `<job>/owner` when the job was made, whatever the tag says later, before and after `finish`, and never to the fallback or the default route. An event of a Rex pane (a `rex-` key, source `rex`, or a pane `block:<id>`) with no valid key `rex-<12 hex>` binds to no job: it is dropped here, with a `rex-dropped` line in the relay's log (`--strict` refuses it, exit 6). When that bot has no route, or its route has no URL, a watcher's or hook's event, and `finish`'s `done`, are held on this computer, even once queued: a dead letter in `~/.herdr-events/dead/` and a `held` line in the relay's log, with no line to the lead. A question, gate or post is refused at once when its bot has no route or its route no URL (`herdr-event-post` exits 3, then `stampede ask` or `post` exits 2), and the lead sees the refusal; one already queued whose route then loses its URL waits in the queue with an `UNDELIVERED` line to the lead, as on every backend ([events.md](../remote/events.md#routes)). A send counts for the relay's 120-second de-dupe only once it is queued for that route, so a hold or a failed queue write never stands in for a later send.
- **Reading a pane:** the event's `output_tail`, or `rex --autostart=false capture -s <session> -b <block> --trim`. Answer with `stampede tell <job> lead "..."`; `tell` keeps its rules.
- **A gate's yes** is the event's `approve` line, and the plan's yes is `stampede approve <job> --item <n> --by "owner in <bot> chat"`, `<n>` the post event's `outbox`, each run over plain ssh: both refuse inside Rex, and `approve` refuses an item whose plan changed since its post was queued, or is not the plan now.

## What Rex trusts

The trust boundary is your Unix account, as on Herdr. A job's records, its key and its pane names are files your user can write, and the hooks know a job's pane by the `REX_BLOCK`, `STAMPEDE_JOB_KEY` and `STAMPEDE_JOB_DIR` they inherit. Any program running as you could write those files, or start a pane with those variables, and so could make an event look like another job's. stampede keeps no registry beyond them. What it guards against is a forgetful agent, not a hostile program running as you ([SAFETY.md](SAFETY.md)).

## What is not built for Rex yet

| you ask for | you get |
|---|---|
| `--lead` with a CLI that is not on `PATH` | refused before anything is made |
| `start --kind` other than `claude` or `codex` for a worker | refused: start claude or codex (a restarted lead may be any kind) |
| `start --pane`, `--parent`, `--outlive-parent`, or a program after `--` | refused: `--tab` and `--cwd` place an agent |
| `ask`, `ask --gate` on a job started locally | refused: ask in your own pane, or start the job with `--front-door` |
| `reopen`, `snapshot`, `next`, `tree`, `close` | refused: not built for Rex jobs |
| finish closing the session | `finish` leaves it open for reading, and prints the line that closes it: `rex -S <server> kill <session>`, or `env -u REX_SERVER rex kill <session>` |
| a server that does not answer (`--rex-server` or `REX_SERVER`) | `the Rex server at <server> does not answer (<what rex said>); stampede never starts a server` |
| a server on another computer | refused: run stampede on that computer ([above](#a-job-on-another-computer)) |
| no Rex server | `Rex is not running: open the Rex app (stampede never starts its server)` |

Planned, in [STATUS.md](STATUS.md): reopen, the phone, Cursor, Hermes and Kimi workers, and starting a job here that runs on another computer.
The design, with the four questions answered before the build: [the Rex design](superpowers/specs/2026-12-02-rex-backend-design.md). The lead's playbook: [references/rex.md](../skills/fleet/references/rex.md).
