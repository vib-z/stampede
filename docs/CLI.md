# The stampede command

`stampede` runs a job: it makes the job folder, starts the lead and its workers, carries messages, asks the owner and records the owner's yes. `fleet-job` is the same command under its first name. Every command explains itself: `stampede --help` lists them in the order an agent meets them, and `stampede <command> --help` gives its flags and an example. The whole flow for an agent is [USING.md](../USING.md).

The entry is [fleet_job.py](../skills/fleet/scripts/fleet_job.py); the parser and its help are in [cli.py](../skills/fleet/scripts/stampede/cli.py). `stampede --version` (or `-V`) prints [VERSION](../VERSION), then on stderr the update line when a newer release is out. stampede needs Python 3.9 or later: an older `python3` first on PATH stops at once with `stampede needs Python 3.9 or later (this is <version>): ...` and exit 2.

Four kinds of job, chosen at `new`, decide what some commands do:
- **A Herdr TUI job:** `stampede new` inside Herdr. Each agent has a Herdr pane.
- **A Core job** (native): `stampede new --core`. Each agent is a Herdr Core terminal; its shape is [CORE-NATIVE.md](CORE-NATIVE.md).
- **A `--relay` job:** `stampede new --core --relay`, the earlier Core path ([core-relay.md](../skills/fleet/references/core-relay.md)).
- **A Rex job:** `stampede new --rex`, a preview. Each agent is a pane of the job's own Rex session ([REX.md](REX.md)).

## JSON output

Every command an agent runs takes `--json`: one JSON object on stdout, `{"ok", "command", "status", ...facts}`, with the same exit code, and the lines below unchanged without it. A refusal is `{"ok": false, "error": "<the line>", "retry": "<the command to run, or null>"}`. The shape, the facts and each command's status values: [CLI-JSON.md](CLI-JSON.md). `tree`, `dashboard`, `doctor`, `check` and `config show` have their own `--json` documents, named below.

## Start a job

Choose an [account folder](CONFIGURE.md#account-folders) with `new --set profile.codex=~/.codex-work` or `--set profile.claude=~/.claude-work`, or both. The choice covers every start and reopen. A `profile.*` setting on `start` exits 2. Check the saved paths with `config show --job <job>`.

On the Herdr TUI, `new --pane` uses the supplied shell. With account folders it opens a fresh shell on the right.

For a helper, pass the last agent in the tab to `start --pane`. Stampede places the helper using [`helpers.layout`](CONFIGURE.md#helper-panes). To supply a different folder or start a new tab, pass a shell opened there. Stampede uses that shell directly unless it needs a fresh one for account folders.

Every form of `new --file` also accepts a [screen brief](GUIDE.md#start-with-a-screen-recording). Its reserved opening line is `stampede screen brief v1`. The reader checks the contents, regardless of the filename. It rejects an invalid v1 payload or unsupported version number with exit 2 before creating the job folder. Ordinary text asks pass through unchanged.

| command | flags | prints |
|---|---|---|
| `new --file <ask.md>` | `--workspace <id>` (default `$HERDR_WORKSPACE_ID`), `--pane <id>`, `--name <slug>`, `--review`, `--dashboard` (request a [Faceplate board](DASHBOARD.md#the-board-for-each-job) with panels for this job on any backend, off by default), `--lead <kind>`: claude or codex (recommended), or any other agent: on the Herdr TUI one Herdr starts (`herdr agent start --help` lists them; another is refused with that list before anything is made), on Herdr Core and Rex one whose CLI is on `PATH` (`<program> is not on PATH`, before anything is made); default: the setting `lead.kind`, else claude; `--lead-model <m>` and `--lead-effort <e>` (the settings `lead.<its CLI>.model` and `.effort`; every backend; for a CLI stampede has no such flag for, refused with `stampede has no model flag for <kind>, so it cannot give the lead ...`: put its own flag in `lead.<kind>.args`), `--fork <session id>` (a Claude lead only: `--fork forks a Claude chat, so it takes a Claude lead, not <kind>`), `--front-door`. With none of `--core`, `--rex`, `--pane` and `--workspace`, the setting `backend` chooses: `tui` (default) is the Herdr TUI, refused outside a Herdr pane (inside a Rex pane the refusal adds `; inside Rex, add --rex`); `core` is a Core job, as `new --core` with `--cwd`; `rex` is a Rex job, as `new --rex`; `auto`, set by the user, is the TUI inside a Herdr pane (`$HERDR_WORKSPACE_ID` set) and a Core job anywhere else, never Rex | on the TUI `<lead> <job folder>` once its brief pointer went in; a Core job chosen by `backend` first prints `on Herdr Core (backend core), repo <repo>` (or `(backend auto: not inside a Herdr pane)`), then as `new --core`; `BLOCKED <lead>: clear the startup dialog, then stampede tell ...` |
| `new --core --file <ask.md>` | `--cwd <repo>` (default: the git root here), `--name`, `--review`, `--dashboard`, `--lead <kind>` (any agent whose CLI is on `PATH`; its flags from its row in `leads.py`, then `lead.<kind>.args`), `--lead-model`, `--lead-effort`, `--fork`, `--space <name>`, `--max-helpers <n>` (default: the setting `helpers.max`, 12), `--front-door` (refused with `--relay` and in a bot's job) | `on Herdr Core (--core), repo <repo>` (`(--core --relay)` for the earlier path; the `repo` fact with `--json`), `STARTED <lead> (<address>)`, then `<lead> <job folder>`; for a lead Core shows no status, one line between them that says what Core cannot see (`<kind> reports no status to Herdr Core, ...`); `BLOCKED`, `NOT READY` (for a lead whose CLI takes no first prompt, also `NOT READY <lead>: its brief pointer was not typed (...)`), `FAILED` or `UNKNOWN <lead>: ...` with the next step |
| `new --core --relay --file <ask.md>` | `--cwd`, `--name`, `--review`, `--dashboard`, `--lead claude\|codex` (another kind: `the lead of a --core --relay job runs on claude or codex, not <kind>: ...`, exit 2), `--fork`, `--app-space` | as `new --core`, for the earlier path |
| `new --rex --file <ask.md>` | `--cwd <repo>` (default: the git root here), `--rex-server <server>` (the job's Rex server, as `rex -S` takes it; default `REX_SERVER`, else this computer's own; refused without `--rex` or the setting `backend = "rex"`, and when the server runs on another computer: [REX.md](REX.md#a-job-on-another-computer)), `--name`, `--review`, `--dashboard`, `--lead <kind>` (any agent whose CLI is on `PATH`, else `<program> is not on PATH` before anything is made), `--lead-model`, `--lead-effort`, `--fork`, `--front-door` (refused for a bot's job). Stampede refuses `--rex` with `--core`, `--relay`, `--pane`, `--workspace`, `--app-space`, `--space` or `--max-helpers`, or when no Rex server answers, before it makes the job | `on Rex (--rex), repo <repo>` (or `(backend rex)`), `in the Rex session <label> (<session id>): open it in the Rex app to watch` ([label](REX.md#the-parts-of-a-rex-job) is `<name>` locally or `<name>-<bot>` with the bot suffix added only if missing), then `<lead> <job folder>` once the lead reports a status, or, for one that reports none, once its program runs and its screen stood still; for a lead stampede cannot fully see, one line before that says what it cannot see ([REX.md](REX.md#a-lead-other-than-claude)); `BLOCKED <lead>: no status from it yet: clear the startup dialog in the Rex session ..., tab lead; ...` and the `stampede tell` line, when it reports none in 60 seconds |

Before it makes anything, every `new` prints a note on stderr, once per release, when a newer release is out: `stampede <latest> is out, this is <mine>: run <command>`, what is new in it, then `The job starts on <mine> all the same.` It never stops the start or changes the exit code ([Update](SETUP.md#update)).

Every `new` also takes `--no-gate <name>` (repeatable, as `--set gates.<name>=false`): that gate is off for this job only, recorded outside the job folder and logged in `<job>/gates.log`; an unknown name exits 2 with the list. With `gates.push_default_branch` on, `new` installs the `pre-push` hook in the repo's own hooks folder when there is no `pre-push` and `core.hooksPath` is unset, and says so on stderr (`hook pre-push installed in <repo>/.git/hooks/pre-push: ...`); otherwise it prints `stampede new: the push gate is not enforced by a hook in this repo, because it has its own (...)`. [Safety](SAFETY.md).

### Checks after a deploy

Every `new` accepts `--post-deploy-full-suite` and `--no-post-deploy-full-suite`. After an approved deploy, the lead runs a quick smoke check by default. The first flag adds the project's full suite. The second requests just the smoke check even if [the setting](CONFIGURE.md#every-key-with-its-default) is on.
The brief tells the lead to report failures and gaps. Stampede runs no test command itself at deploy time. Neither option authorises a deploy or changes required checks before it.

## Work in it

| command | flags | prints |
|---|---|---|
| `start <job> <agent> --brief <file>` | every job: `--kind <cli>`, `--model`, `--effort`, each one not given from the setting `roles.<role>` (the role is the name up to its first `-`), else `roles.default` (every built-in role's effort: `medium`), a role's model and effort only with its own kind (a restarted lead keeps its CLI and lead model; `--kind` restarts it on another CLI that `new` takes on that backend: on Rex any CLI on `PATH`); Herdr TUI: `--pane <id>` (required); every job: `--report <path>` (repeatable), `--yolo-in <worktree>`; a Core job: `--cwd`, `--tab`, `--parent`, `--outlive-parent`; a `--relay` job: `--cwd`, and `--pane` for cursor, hermes or kimi; a Rex job: `--tab <name>` (default `lead`), `--cwd <dir>`, and a worker of claude or codex only | `STARTED <agent> (<pane or address>)` (on Rex `STARTED <agent> (Rex pane <block>, tab <tab>)`, after the line `new` prints for a lead stampede cannot fully see), `QUEUED <agent> (<n> running, cap <c>)` (a Core job at its cap), `DELIVERED <agent>` (a TUI worker's brief pointer), `BLOCKED`, `NOT BRIEFED`, `NOT READY`, `UNKNOWN` |
| `start <job> <agent> --brief <file> --clean-room <dir>` | Claude or Codex worker on the Herdr TUI, Rex or native Core. See [Clean rooms](#clean-rooms) for folder and pane rules. | same results as `start` above. The worker gets `<dir>/BRIEF.md` and writes `<dir>/REPORT.md` by default. |
| `start <job> <agent> --brief <file> --clean-room <dir> --targeted-fix <file>` | Repeat `--targeted-fix` for each file in the [fix](#targeted-fixes). | Same results as a clean room. The worker edits copies in `<dir>/files/`. |
| `start <job> <agent> -- <program> [args]` | a Core job: `--cwd`, `--tab`, `--parent`, `--outlive-parent` | as above; any CLI or program runs this way |
| `tell <job> <agent> <text>` | `lead` names the lead | `DELIVERED <agent> (inbox file)`, `BLOCKED_ON_CARD <agent>: ...` (queued; it waits at a question card), `SUBMITTED <agent> (<address>)` (`SUBMITTED <agent>` for a Codex worker on Rex, typed in under `herdr-send`'s rules: [REX.md](REX.md#telling-an-agent)), `FAILED <agent> (<why>)` |
| `ask <job> <question>` | `--option <a>` (repeatable) | `ASKED <id> ...`, saying where the answer comes back; in a local job refused (exit 2) when the program of `ask.command` is not on PATH: `the ask command is not installed (<program> is not on PATH), ...`; on a local Core-native job (the phone) an answer Core cannot type into the lead (it is blocked or gone) stays in `<job>/asks/<id>.answer` (mode 0600), and `asks/<id>.log` has `FAILED <lead> (<why>; the line is kept in <file>)`. A bot or a front door answers with `tell`, which exits 2 and keeps nothing: it sends the answer again |
| `ask <job> --gate --sha <commit> <action>` | `--pr <n>`, `--kind <kind>`, `--target remote/branch` for a default push. For [builds](#build-replies), `--tests <result>` and `--review <report>`. No `--option` | `GATE <id>` with the route and check. A missing local ask command leaves no gate |
| `post <job> <text>` | `--file <path>` (repeatable) | `POSTED <n> to <bot> (and <item>)` in a job a bot started; `POSTED <n> for the front door to relay (<item>)` in a `--front-door` job; otherwise `POSTED <n> to the outbox only (<item>): no bot or front door hears it`, with how the owner would be told |
| `wait <job>` | `--timeout <s>` (default: the setting `timeouts.wait`, 3600) | every outbox item not shown yet, `BLOCKED_ON_CARD` with the lead's screen, or `LEAD_GONE <lead>: ...` (on Rex: its pane is gone, or the watcher heard its CLI exit); on a Core job `BLOCKED <lead>: <kind>. Core says it waits at a dialog in its terminal <address> (hc read <address>)` and its screen, or `LEAD_GONE <lead>: Herdr Core holds no live lead of this job ...`; `TIMEOUT nothing new ...` |
| `next <job>` (a Core job) | | `STARTED` per helper launched or adopted, `FAILED <name> (<why>)` on refusal at launch (exit 1), or `DROPPED <name>: its parent ... is gone`, then `WAITING <k> queued (...)` while any wait, or `NOTHING QUEUED` when nothing started, failed or waits |
| `tree <job>` (a Core job) | `--json` | `space <name> (<key>)`, then one line per terminal, indented by depth (a shell Core left in a lost lead's or helper's place is a plain terminal of kind `shell`, never the agent), then the queue; `NO LEAD` |

### Clean rooms

A normal `stampede start` gives a Claude or Codex worker the job folder, even with `--cwd`. With `--clean-room <dir>`, the worker starts in `<dir>`. Its first prompt points to a copy of the brief there. Stampede omits `--add-dir <job>`.

- **Worker.** Use `--kind claude` or `--kind codex`. The lead, programs after `--` and Core relay jobs cannot use this flag. Omit `--cwd` and `--yolo-in`.
- **Folder.** Choose a new or empty folder outside every Git worktree, the job folder and its repo. Use a [location the worker's CLI trusts](TROUBLESHOOT.md#starting-and-running-a-job) to avoid a trust prompt. Stampede resolves `~` and links. The folder and its parents must contain none of `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or `AGENTS.override.md`.
- **Pane.** On the Herdr TUI, create the folder first. Pass `--pane <id>` for a pane opened there whose shell is still there. Rex and native Core start the worker in the room for you.
- **Brief.** Use the [seven section headings](../skills/fleet/references/brief.md) with the room-specific instructions below. Leave out paths into the repo or job folder. Stampede checks the brief and copies it to `BRIEF.md`. A restart can reuse the room with the same brief.
- **Report.** Ask the worker to write `REPORT.md` in the room with `Status: DONE` in the first ten lines. Each `--report` path must stay inside the room. Relative paths start there. Stampede records the room in `<job>/rooms.json`.
- **If blocked.** Replace the template's job-folder path with `QUESTIONS.md` in the room. Ask the worker to write its question there and end its turn. On native Core, the worker must also send its parent one line with the report path when done or stuck, as its first prompt explains.

The flag changes the worker's starting context. It does not restrict file access. See [what the worker can still see](SAFETY.md#always-true).

### Targeted fixes

For a small change in a running job, give a fresh worker the symptom, the expected result and one quick check. For example, change a button label and check the new text appears once. Use the [clean-room rules](#clean-rooms) above with a new worker name and an empty room. On the Herdr TUI, add `--pane <id>` for a shell opened in that room. For a targeted fix with account folders, pass the last pane instead. Stampede creates the room and opens the new shell there using the tab layout.

```bash
stampede start <job> fix-label --brief <brief> --clean-room <room> --targeted-fix label.txt
```

- Name each existing file relative to the job's repo. Repeat `--targeted-fix` for more files. Omit secrets. Hidden paths, parent steps, links, agent instruction files and directories are refused.
- Stampede copies the selected files to `files/` under the room, keeping their paths. The worker gets a copy of the brief with limits on the work. Its effort is `low` unless you set `dev.fix_effort` or give `--effort`. The worker cap still applies.
- The worker edits only those copies, runs one smoke check with existing tools and writes `REPORT.md`. Omit `--report`. If the check would need a simulator, a custom harness, a benchmark or a full suite, the worker reports the gap and stops.
- Compare each copy with the current original. Apply only the intended edits, preserving intervening work. The lead owns integration, required tests and review. Stampede never copies changes back automatically.

## Gates

| command | flags | prints |
|---|---|---|
| `approve <job> [--item <n>] --by <who>` | `--item`: the outbox item whose plan the owner said yes to, required in a bot's or a `--front-door` job | records the plan's fingerprint, then tells the lead (the `tell` line). In a bot's or a `--front-door` job: refused inside Herdr or Rex, and for an item that never reached the owner's side (`wait` handed it on; the bot's post was queued), whose copy changed since then, whose plan is not the plan now, or that an older stampede posted with no fingerprint kept (the lead posts it again). The post's copies are read-only (their write bits dropped, nothing made more readable; an older stampede's stay writable), one per file name; `approve` cannot see what the owner's side read from them, so a copy replaced and put back before the yes goes unseen. Its receipt, `outbox/.delivered`, keeps the plan's fingerprint as it was posted (`outbox/.staged`, written before anyone can see the item), never as the copy reads later, and the record stamps that |
| `approve-gate <job> <gate> --sha <commit> --by <who> --digest <d>` | For [build replies](#build-replies), optional `--feedback TEXT`, `--after-checks` | `APPROVED <gate> at <sha>` or `FEEDBACK <gate> <scope>`. Refused for a local job or from inside Herdr, Core or Rex |
| `gate-ok <job> <gate> --sha <commit>` | `--check "command"` for conditional permission only, repeatable | `APPROVED <gate> by <who> at <time>: <action> at <sha>`, only for the owner's recorded yes at that commit |
| `cancel <job> <id>` | | `CANCELLED <id>`, or `CANCELLED <id> (its waiter had already gone)`; `finish` prints a `CANCELLED` line only for a question still waiting |
| `merge <job> <pr> --sha <sha> --review <report>` | `--gate <id>` (required while `gates.merge` is on) | `MERGED <pr> <merge commit>` (`MERGED <pr>` when the merge commit cannot be read back), after the checks: the report's header in its first 10 lines (a title line, then one line each starting `Status:` and `Reviewed:`, before any code block, quote, comment or indented line) says `Status: PASS` and `Reviewed: <sha>`, the PR is open with `<sha>` as its head, and a `--kind merge` gate for this PR is approved at `<sha>`. It writes a `MERGING` line to `<job>/merges.log` (or refuses, merging nothing), marks a draft ready, runs `gh pr merge <pr> --<merge.method> --match-head-commit <sha>` and writes `MERGED` (or `FAILED`); a refusal that needs a gate prints the `stampede ask` line on a line of its own; with the gate off it logs the merge in `<job>/gates.log`. Exit 0 merged, 2 refused (the line names what is missing and what to do), 1 when `gh` failed (its one line) |
| `prepush <remote> [<url>]` (hidden) | git's lines on stdin | run by the `pre-push` hook `new` installs: exit 0 for every push but a job's agent's (`STAMPEDE_JOB_KEY` or `HERDR_WORKSPACE_ID` naming an open job's marker) to the remote's default branch (the one `new` recorded, else `refs/remotes/<remote>/HEAD`, else `main` or `master`), which needs a `--kind push_default_branch` gate approved at the pushed commit or `gates.push_default_branch` off (logged); else exit 9 and `stampede prepush: a push of <sha> to <branch> needs the owner's yes...` with the `stampede ask` line on its own line. The hook stops a push only on exit 9 |

### Build replies

Use `ask --gate` with `--kind review`, `merge`, `push`, `push_default_branch` or `publish` for a [build](SAFETY.md#review-a-build). Use `--pr` for a merge and `--target remote/branch` for a default push. The latter defaults to the job's recorded default branch for origin when available. A conditional default push needs a target.

The lead supplies the results for the commit in `--sha`. The gate shows them above one yes or no question.

- `--tests` takes `full-pass`, `full-fail`, `targeted-pass`, `targeted-fail`, `not-run` or `unknown` (default). Report the actual run. This flag does not run tests.
- `--review <report>` reads the same header as `merge`. It shows a pass or findings for this commit. No report, a bad header or a different commit gives an unknown status. A merge still checks the report and PR head.
- Other gates omit the results. They refuse both flags.

The chat uses the [original answer command](../skills/grokbot-stampede/references/relay.md#build-replies). For notes or screenshot paths, append `--feedback TEXT`. The reply stays in `gates/<id>.feedback`. The lead chooses the tests (`auto`). Older clients can still send `--changes quick` or `--changes full`. Never ask the owner to pick. Add `--after-checks` only with the owner's explicit go-ahead in `--feedback`.

Only for this conditional reply, the lead runs the required tests as part of the existing check. For example, after a targeted fix in this repo:

```bash
stampede gate-ok "$job" "$gate" --sha "$result" --check "python3 -B tests/test_review_options.py"
```

Each `--check` supplies one command, split into arguments without a shell. Output goes to stderr. Use trusted project commands, never the owner's text. The job's worktree must be clean at the result commit before and after each command. It must match or descend from the original commit.

One attempt goes in `gates/<id>.check`. A failed command stops the run with exit 2 and posts a failure notice to the starting chat. Stop and report the details. Only success writes `gates/<id>.approved` for that result. Act only on `APPROVED`, at the same commit, for the original action. The usual merge and push checks still apply.

## End and return

| command | flags | prints |
|---|---|---|
| `finish <job> <summary>` | | `FINISHED <job>`, after one `done`: in a bot's job an event (queued once, which the relay sends, later after an outage; in a bot's Rex job, queued after its panes' waiting alerts, of which the relay sends each pane's newest, held here when the bot's route has no URL, a dead letter when its route is gone, or refused while the queue fails), in a `--front-door` job an outbox item; `NOT CANCELLED <id>: ...` for a question it could not stop; first `gates off: <names>` when the job had gates off, which the done event carries as `gates_off`; with `finish.auto_close` on (Herdr TUI jobs only), `AUTO-CLOSE <ws>: ...` before it, and the done event carries `auto_close` `pending`. On a Rex job it also prints a close command for the recorded server, `rex -S <server> kill <session>` or `env -u REX_SERVER rex kill <session>`, and a job started locally sends no event |
| `snapshot <job>` (a Core job) | | the record's path, or `FAILED snapshot (<why>)` |
| `reopen <job>` (a Core job) | `--fresh`, `--prompt`, `--rerun-programs` | per agent: `LIVE`, `STARTED`, `QUEUED`, `SKIPPED`, `DONE`, `NOT TOLD` or `FAILED`. On policy refusal, one `REFUSED` line, exit 2, and nothing starts |
| `close <job> [<agent>]` (a Core job) | | `CLOSED <agent> (<address>)` per agent, deepest first; no agent closes the whole job; `SKIPPED <name> (<address>): ...` for a terminal of another job under it, its branch and the terminals above it, then exit 1 |

## Watch your jobs

| command | flags | prints |
|---|---|---|
| `dashboard` | `[<job>]`, `--text`, `--json` | with a `<job>` (the path of any job folder): that job's own board, `<job>/dashboard.toml` (created on the first live view if absent), opened as below, else the job as text: its row, then one line per agent, then, only when Faceplate is missing, the install line on stderr; `--json` is the job document: the job's row plus `ok`, `agents`, `needs` and `lines` ([Dashboard](DASHBOARD.md#the-board-for-each-job)). With no job: with the setting `dashboard.app` at `faceplate` (the default) and `faceplate` on PATH, it hands over to `faceplate dash <board>` (with `--inline` inside Rex, so the board stays in your pane): the setting `dashboard.board`, else `dashboards/stampede.toml` in this checkout, a live board of your jobs ([Dashboard](DASHBOARD.md)). Otherwise the 20 jobs that started last, newest first, one line each, `<state> <job> <how long since it changed> <its newest line>` (`no jobs yet in <root>/jobs` when there are none); then, only when Faceplate is missing, on stderr `faceplate is not on PATH, so these are your jobs as text. For the live board: brew install vib-z/tap/faceplate (docs/DASHBOARD.md)`. `--text` prints the lines and never opens the board. `--json`: `{"ok": true, "jobs_root", "jobs": [{"name", "folder", "owner", "backend", "lead", "state", "since", "age", "gates_open", "question", "msg", "summary"}]}`, the document the board reads. With no job it reads only the job folders under `jobs_root`; with one, that folder and the briefs and reports its agents list. Text and JSON never create a board. Exit 0, 2 for a path that is not a job folder; once Faceplate opens, Faceplate's own exit code (1 for a board it cannot find, with its line `faceplate: no dashboard <name> (<its path>): ...`) |

## Settings

| command | flags | prints |
|---|---|---|
| `setup` | one flag per question: `--pstack <yes\|no>`, `--lead <kind>` (any agent's name in lowercase), `--lead-model <model>`, `--lead-effort <level>`, `--worker-effort <level>`, `--backend <tui\|core\|rex\|auto>`, `--review <end\|each\|none>`; `--defaults`, `--yes`, `--json` | asks your default preferences for new jobs and saves them in your own config file ([Your preferences](SETUP.md#your-preferences)). At a terminal it asks each question that has no flag, `<n> of 7  <question> [<the answer now>]: `, and Enter keeps the answer; with no terminal, `--defaults` or `--json` it asks nothing, and a question with no flag keeps its answer. It writes only an answer that differs from your settings: every other byte kept (a replaced line keeps the comment at its end), a new key first in its table, a new table at the end, and the whole file parsed back; a new file starts with two comment lines. A new file prints `New file <path>:` and its lines; a file you have prints the change as a diff, then at a terminal `Save this change? yes or no [no]: `, where only a typed `yes` or `y` saves. Then `SAVED <path>`, `UNCHANGED <path>: your answers are what it already says`, or `NOT SAVED <path>: nothing was changed` (a no, Enter alone, or the end of input), then `What new jobs use now:` with each preference and the layer that set it, and a line on pstack while `dev.pstack` is on. Exit 0. Exit 2, with nothing written: an answer it does not take (`--pstack: it takes yes or no, not 'maybe'`), a lead model your `lead.allow` or `lead.forbid` rules out, a worker effort over `workers.max_effort`, a file you have that would change with no `--yes` and no terminal (`<path> would change as shown: run it again with --yes to save that; nothing was changed`), or a file it cannot change safely (`...: edit the file by hand; nothing was changed`) |
| `config show` | `--json`, `--job <job>` (the settings that job saved at `new`; else the repo is the git root of the current folder) | the config files it read (`# user config: <path> (found\|none)`, the repo's, a job's), then one line per setting, `key = value  (source)`, grouped by table, the source being `default`, `user`, `repo`, `env:<NAME>`, `flag` or `set`; then the environment-only variables, `NAME = "value"  (env\|default)`; then `# problems` and one line each. `--json`: `{"values", "sources", "files", "environment", "problems"}`. Exit 0, or 1 when there are problems |
| `config set backend <tui\|core\|rex\|auto>` | `--json` | writes `backend = "<value>"` to your own config file (made when missing; an existing top-level `backend` line gets the new value and keeps the comment at its end, else the line goes first; every other byte kept) and prints `backend = "<value>" (<file>)`, exit 0. A value the file already holds writes nothing, exit 0. Another key, or another value, exit 2 and nothing written. Never a repo's `.stampede.toml` or a job folder |

`new` and `start` take `--set key=value` (repeatable): a setting for that command, above every other layer; the value is read as TOML, a bare word is a string. A pair without `=` or a value exits 2. At `new` it is saved with the rest.

**pstack at `new`.** With `dev.pstack` on (the default) and pstack installed for the lead's CLI, the lead's brief gains one sentence: load pstack for coding work, and leave it alone on any other job. With it on and pstack missing, the brief is unchanged, the job starts all the same, and a `new` that ends with exit 0 prints one line on stderr (with `--json`, under `notes`); a refused `new`, or one whose lead did not start, prints only its own lines: `note: pstack is not installed for a Claude lead, so this job runs without it. To use it for coding jobs: <the install command>. To stop this line: stampede setup --pstack no`. `--set dev.pstack=false` switches both off for one job. See [where stampede looks for pstack](SETUP.md#pstack).

`new` writes `<job>/settings.json`: `{"values", "sources", "version"}`, every setting it resolved except the user-only keys (`ask.command`, `jobs_root`, `trust_root`, `lead.forbid`, `lead.allow`, `lead.<kind>.args`, `workers.forbid`, `workers.max_effort`, `backend`, `gates.*`, `profile.*`, `dashboard.*`, `claude.*` and `finish.*`). The owner record fixes gates and account folders at `new`. Other user-only settings follow your own file, environment and flags. Every later command of the job starts from it. `new` refuses, exit 2, while the config has a problem: each problem line, then `stampede new: fix it or remove the key: stampede config show`. The new keys of this kind are `backend`, `roles.<role>.kind|model|effort` (any role name), `helpers.layout` and `review.step`; a value outside a key's choices is a problem too. The model lists apply at `new` and when `start` restarts a TUI, Core relay or Rex lead. `start` checks worker model and effort after role defaults and flags. The layers and every key are in [Configure](CONFIGURE.md).

## The machine

| command | flags | prints |
|---|---|---|
| `doctor` | one of `--core`, `--tui` or `--rex` (passed to `herdr-doctor`), `--json` | one line per check, `ok ...`, `warn ...: <fix>` or `PROBLEM ...: <fix>`: Python, the checkout (VERSION and every module imports), the commands on PATH, the config files (each problem `stampede new` would refuse on, as a `PROBLEM` with its fix; with no file of your own, `ok no settings file of your own yet, so the defaults apply: stampede setup asks your preferences and saves them`), pstack for coding jobs for the CLI in `lead.kind` (`ok pstack for coding jobs: <how it is installed>, for a Claude lead`, `ok pstack is switched off for coding jobs (dev.pstack = false)`, or `warn pstack is not installed for a Claude lead, so coding jobs run without it: <the install command>; or switch it off: stampede setup --pstack no`), then `herdr-doctor`'s own lines. `--json`: `{"ok": bool, "checks": [{"name", "level", "text", "fix"}]}` |
| `check` | `--full`, `--json` | one line per test module (`ok` or `FAIL`, its tests and seconds, a failure's output), then `ok <n> tests in <s> s` or `FAILED <k> of <m>: ...`. The fast part takes a few seconds; `--full` runs the whole suite |
| `update` | `--check` | `stampede <old> -> <new>` after a fast-forward of a clean `main` and `install.sh`; `refused: ...` with what to move; a Herdr plugin install names `herdr plugin update stampede --yes`. `--check`: one line on whether a newer release is out |

`doctor` reads; it fixes nothing and starts nothing. `check` runs each module in its own process in a scratch HOME, with no `herdr` or `hc` on PATH, so it is safe beside live jobs; it needs a git checkout (an install without `tests/` exits 2).

`hook <action> <job> --agent <name>` and the commands that start with `_` are run by the agents' hooks and `reopen.sh`, never by hand, and appear in no help.

## Errors

Every refusal is one line on stderr, `stampede <command>: <what is wrong>: <what to do>`, never a traceback; one that carries a command to run prints it on the next line, exactly as you would type it. With `--json` they are the object's `error` and `retry`, and stderr holds only what a program stampede ran wrote. Among them:
- `stampede tell: job folder not found: <path>`, or `not a job folder, it has no lead or ask.md file: <path>`, for every command given a job folder, before anything else.
- `stampede tell: agent <name> is not in this job (it has: lead, <names>)`.
- `stampede new: the ask file <path> does not exist: ...`, before any other check.
- `stampede start: <dir> is inside the git work tree <root>: a clean room sits outside every repo; pick a folder outside it`, and the other `--clean-room` refusals (inside the job folder or the job's repo, a `CLAUDE.md` or `AGENTS.md` at or above it, not empty, a brief that names a path into the project, a lead, a kind other than claude or codex, `--cwd`, `--yolo-in`, a program, a `--relay` job), all before the room is made or a pane opened.
- `stampede new: new runs the job on the Herdr TUI and needs a Herdr pane: run it inside Herdr, or pass --workspace or --pane; to run the job on Herdr Core instead, add --core, or for every job: stampede config set backend core`, when `new` would run on the Herdr TUI (the default) outside a Herdr pane with no `--workspace` or `--pane`, before the `--cwd`, `--relay`, `--app-space` and `--space` checks (all exit 2); no retry line, since Herdr Core runs a job only when asked.
- After `on Herdr Core (backend auto: not inside a Herdr pane), repo <repo>` (or `(backend core)`; flushed first, so it comes before the refusal): `stampede new: Herdr Core did not answer ...` (or `is not installed`, or `needs --cwd`) `...; backend auto: not inside a Herdr pane, so start Herdr Core (hc server start) or pass --cwd <repo>, ...`, then `stampede new --file <ask> --workspace <id>` for the Herdr TUI.
- `<file>: helpers.maxx is not a setting (did you mean helpers.max?); skipped`, or a value outside a key's choices (`lead.kind must be an agent's name in lowercase, such as claude, codex or hermes, not 'Claude'; skipped`; `backend`, `review.step`, `helpers.layout`, `merge.method` and every `roles.<role>.kind`), then `stampede new: fix it or remove the key: stampede config show`. `config show` and `doctor` report the same lines and exit 1.
- `stampede: error: ...` with the usage line, for a flag or command it does not know; bare `stampede` prints the help.

The full list, each with its fix, is in [TROUBLESHOOT.md](TROUBLESHOOT.md).

Reopen checks the current model and effort policy before starting anything. If policy refuses an agent, it exits 2 and prints one line on stderr. The line reads `REFUSED <agent>: <reason>; nothing started. Run stampede config show, change the rule at the source it reports, then reopen again. See docs/TROUBLESHOOT.md.` This also applies to newly generated TUI scripts and Core relay scripts. See [Configure](CONFIGURE.md) for older TUI scripts.

## Exit codes

| code | means | from |
|---|---|---|
| 0 | done; also `new` and `start` on the Herdr TUI that print `BLOCKED <agent>: clear the startup dialog ...`: the agent runs, held at a dialog; clear it, then send the printed `tell` line; on Rex, `BLOCKED` (a dialog Rex shows) or `NO_STATUS` (no status yet, no proof of a dialog) | every command |
| 1 | Herdr, Herdr Core, Rex or a program failed (one `stampede <command>: ...` line); on Herdr Core (a Core job, a `--relay` job, or an agent handed to a TUI pane) a `new` or `start` that did not end with a ready agent (`BLOCKED`, `NOT READY`, `NOT BRIEFED`, `UNKNOWN`, `FAILED`); on the Herdr TUI a lead other than Claude whose brief pointer did not go in (`BLOCKED <lead>: its brief pointer did not go in`); a failed `next`, `snapshot`, `reopen` or `close`; `doctor` found a `PROBLEM`; `check` had a failure; `update` refused or failed; `update --check` saw a newer release; `merge` when `gh` failed; `close` that skipped another job's terminal | any command for a failure; the rest as named |
| 2 | a usage error or a refusal, with the reason: no such job folder, an agent not in the job, a kind it does not run there, a start before approval, yolo outside a worktree, a gate with no yes at that commit, a `merge` whose review report, PR head or gate does not hold, an unknown `--no-gate` name, no route for the bot, `approve-gate` inside Herdr, a Python older than 3.9; also `tell` when nothing was typed (`FAILED`, every backend), `start` of a non-Claude worker on the Herdr TUI whose brief pointer was not sent (the same `FAILED`), and `check` with no `tests/` | every command |
| 3 | `tell`: `BLOCKED_ON_CARD`, the message is queued; `wait`: nothing came before `--timeout`; a `--relay` job's `reopen.sh` (`_reopen`): `NOT ACKNOWLEDGED` | `tell`, `wait`, `_reopen` |
| 9 | `prepush`: a job's push to the default branch with no `push_default_branch` gate approved at that commit; the hook stops the push on 9 only | `prepush` |

The `wake` hook exits 2 on purpose: that wakes Claude.

A Core job's commands, one by one (what each does: [CORE-NATIVE.md](CORE-NATIVE.md#commands)):

| command | 0 | 1 | 2 |
|---|---|---|---|
| `new --core` | the lead started | `BLOCKED`, `NOT READY`, `FAILED`, `UNKNOWN` | bad flags, Core silent before anything was made (a name used that day gets `-2`, never a refusal) |
| `start` | `STARTED` or `QUEUED` | a `FAILED` start, during the drain too | a refusal: the name taken, `--pane`, a bad brief or kind, an unknown parent, a finished job, a job that is not native |
| `next` | `STARTED`, `WAITING`, `NOTHING QUEUED`, `DROPPED` | a `FAILED` start, or `UNKNOWN` | a finished job; not a native job |
| `tree` | the tree | `NO LEAD` | not a native job |
| `wait` (`--front-door`) | the items, `BLOCKED <lead>: <kind>`, `LEAD_GONE` (exit 3: `TIMEOUT`) | | |
| `tell` | `SUBMITTED` | | `FAILED` (nothing typed) |
| `snapshot` | the record's path | `FAILED snapshot`: Core did not answer | not a native job |
| `reopen` | only `LIVE`, `STARTED`, `QUEUED`, `SKIPPED`, `DONE`, `NOT TOLD` | any `FAILED` restart | policy refusal, wrong backend, or `--fresh` or `--rerun-programs` on a finished job |
| `close` | every `CLOSED` | any `FAILED`; the rest still closed | from inside the subtree, no such agent, not a native job |

Before its result line, `new` or `start` may print `Claude asked about a new project MCP server: stampede pressed Esc, which leaves it off as "Continue without using this MCP server" does`: the new Claude agent showed that prompt with its safe choice selected, and stampede pressed Esc once ([SAFETY.md](SAFETY.md#always-true)). On a native job a Claude helper's start leaves that check to the hidden `_mcp-skip <job> <address>`, run in the background; it logs to `<job>/mcp-skip.log`.

`hook`, `_deliver` and `_wake` exit 0 and do nothing on a Core job; `_reopen` exits 2 there and names `stampede reopen`.

On a Rex job, `next`, `tree`, `snapshot`, `reopen` and `close` exit 2 (`<command> is for a native job (new --core); <job> is a rex job`), and `_reopen` with `reopen is not built for Rex jobs yet: start each agent again with stampede start`. On a Rex job started locally (no `--front-door`, no bot), `ask` and `ask --gate` exit 2 with `a Rex job started locally has no phone yet: ...`, and nothing is asked ([REX.md](REX.md#questions-and-gates)). `new --rex --front-door` with `HERDR_EVENTS_OWNER` set exits 2: `this job is the bot <bot>'s (HERDR_EVENTS_OWNER): a bot relays its own jobs, so drop --front-door`.

Two hidden commands serve the Rex watcher ([REX.md](REX.md#status-heard-from-rex)). `_rex-watch` is `herdr-event-rex`: it runs until stopped, and exits 0 at once with `herdr-event-rex is already running` when another holds its lock. `_rex-event` reads one event as JSON on stdin from `rex-watch.lua` (`status`, `notice`, `exited`, `closed` or `attach`), prints what it did (`TURN <agent> (heard from Rex: ...)`, `GONE <agent> (...)`, `DELIVER <lead>` when the lead's hook left lines unread, `RELAY <state> <agent>: <what herdr-event-post did>`), and exits 0, also for a pane that is not a job's.
