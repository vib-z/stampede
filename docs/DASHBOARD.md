# The dashboard: your jobs on a Faceplate board

`stampede dashboard` shows your stampede jobs on a live board in [Faceplate](https://github.com/vib-z/faceplate). Faceplate is stampede's companion project, by the same maker ([vib-z](https://github.com/vib-z)): "the live board you and your agents both work from". It draws live terminal dashboards from one TOML file each, and agents read the same boards as JSON. Faceplate's own README and [site](https://vib-z.github.io/faceplate/) list stampede among the maker's other projects.

## How the two work together

- **stampede runs the jobs.** Each job keeps its state in its job folder: the lead, the gates it asked, the lines its agents' hooks wrote, and the summary `stampede finish` left.
- **Faceplate draws the board.** stampede ships two boards: [dashboards/stampede.toml](../dashboards/stampede.toml) for all your jobs, whose only source is `stampede dashboard --json`, and [dashboards/job.toml](../dashboards/job.toml), the template for an [optional job board](#the-board-for-each-job). Both read the job folders and nothing else.
- **You and your agents see the same thing.** You watch the board. An agent reads it with `faceplate --json dash <board>` once you have said yes to its source, or reads `stampede dashboard --json` directly.
- **Faceplate's other boards sit beside it.** `faceplate agents` shows your Claude Code and Codex sessions on this machine. Its `gallery/herdr.toml` shows your Herdr Core terminals.

## Install Faceplate

On macOS, with Homebrew:

```sh
brew install vib-z/tap/faceplate
```

On Linux, with Faceplate's shell installer, or with cargo: see [Faceplate's install section](https://github.com/vib-z/faceplate#install). stampede needs no other setup: once `faceplate` is on your PATH, `stampede dashboard` opens the board, and `stampede doctor` says which Faceplate it found.

## Open it

```sh
stampede dashboard
```

- **The first time,** Faceplate shows the exact command its source runs, `stampede dashboard --json`, and asks y or N. Press `y`. It asks again when the command, the path of the program it runs or the folder the board lives in changes, as it does once after you save the board in Faceplate's library ([below](#settings)).
- **Where it opens:** in the current terminal. Inside Rex too it opens in your own pane (`faceplate dash --inline`): a new Rex pane would get only part of your environment, such as no `FLEET_JOBS_ROOT` or `XDG_CONFIG_HOME`, and could show another jobs folder. `faceplate dash <board>`, run by hand, still opens beside yours. With its output piped, Faceplate prints the board once as text; until you have said yes, its panels say `not confirmed`.
- **It refreshes** every 10 seconds while it is open.

This is the board on three scratch jobs, read from a Herdr pane on 17 Dec 2026, with Faceplate 0.1.3 (the job folders' paths cut short):

```text
 ◆ stampede                                                          ○ live · 10s  updated just now   ⟳ refresh
╭ Waiting on you ───────────────────────────────────────────────────────────────────────────── 1 waiting ─────╮
│▲ blocked 2026-12-17-local-api-tests · <root>/jobs/2026-12-17-local-api-tests                                │
│  Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?                                           │
╰ 2026-12-17-local-api-tests · blocked for 1m · <root>/jobs/2026-12-17-local-api-tests ───────────────────────╯
╭ Jobs ────────────────────────────────────────────────── ▲ 1 blocked · ◐ 1 working · ✓ 1 done · 3 total ─────╮
│◐ working 2026-12-17-local-login-…      1m  TURN build-login DONE                                            │
│▲ blocked 2026-12-17-local-api-te…      1m  Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa? │
│✓ done    2026-12-16-local-docs-p…   1d 3h  PR 9 merged; the report is reports/lead.md                       │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭ Jobs in detail ─────────────────────────────────────────────────────────────────────────────────────────────╮
│Job                                          State         Lead             Backend      Started by   Changed│
│2026-12-17-local-login-page                  working       lead-login       tui          local        1m     │
│2026-12-17-local-api-tests                   blocked       lead-tests       tui          local        1m     │
│2026-12-16-local-docs-pass                   done          lead-docs        tui          local        1d 3h  │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

The board has three panels:

| panel | shows |
|---|---|
| Waiting on you | a card for each job whose gate waits for your yes, with the gate as it was asked |
| Jobs | each recent job, its state, how long since it last changed, and its newest line |
| Jobs in detail | a table: the job, its state, its lead, its backend, who started it (`local` or a bot) and when it last changed |

Each job has one state, in Faceplate's words:

| state | when |
|---|---|
| `done` | `stampede finish` ran; its newest line is the summary. A gate it left open waits on nobody |
| `blocked` | not finished, and a gate in the job has no recorded reply (`gates/<id>.json` with neither `.approved` nor `.feedback`). A no is not written in the job folder, so a gate you refused stays here until the job finishes, even when the job asks again (a new gate) |
| `idle` | not finished, and nothing in the folder, or in its folders one level down, changed for a day |
| `working` | any other job; its newest line is the last line of `inbox.log` |

The dashboard keeps each [build gate](SAFETY.md#review-a-build) on one line, with the results before the action.

The board shows the 20 jobs that started most recently, newest first. It has no actions: a gate still takes your yes where the job asked it, in chat or on your phone. Nothing on the board can approve, merge or close.

## The board for each job

By default, `stampede new` creates no board. To ask for one, say "Make a Faceplate board for this job" in the chat that starts the job. You can name the panels you want, such as pull request checks. At a terminal, use the same flag the chat passes.

```sh
stampede new --file ask.md --dashboard
```

This request applies to one job on any backend. The command copies [dashboards/job.toml](../dashboards/job.toml) to `<job>/dashboard.toml` with the job's name and full paths for `stampede dashboard <job> --json`. A failed write never stops the job.

After the plan and any required approval, the lead [adds panels](../skills/fleet/references/dashboard.md) for the work, such as a site's status or a research report. The lead checks the panels with `faceplate dash check`. Without Faceplate, the lead leaves the requested base board in place and continues.

**Open a board now or ask for one later.** Run `stampede dashboard <job>` with the folder that `stampede new` printed. A live view opens the existing board or creates the base board if missing. It keeps any panels the lead added. Inside Rex it opens in your own pane. Faceplate asks you to confirm the commands for each board and asks again for a new command.

Without Faceplate or with `dashboard.app = "text"`, that command prints the job as text. Text and JSON views never create a board. An invalid job path exits with code 2.

The base board has four panels:

| panel | shows |
|---|---|
| Waiting on you | a card for each gate of the job waiting for your yes, with the gate as it was asked. A worker's question to the lead is not a card, since no file says when the lead answered it: when its question card logged a `QUESTION` line, that line shows as the agent's newest |
| Agents | each agent of the job, its state, how long since it changed and its newest line |
| Reports | a table: the agent, its state, its report's `Status` word, when it changed and the report's path |
| Newest lines | the last 20 lines of `inbox.log` |

Each agent has one state: the first row that holds, from the top.

| state | when |
|---|---|
| `done` | the job finished |
| the pane's state | on Rex, while the agent's pane lives, the state Rex recorded for it (`rex.json`, `rex-events.json`): `working`, `idle`, `done` or `blocked` (at a dialog or a question card) |
| `error` | on Herdr Core, its terminal failed or exited with a code other than 0 (`tree.json`) |
| `done` | a report of its has a `Status:` line in its first 10 lines: the reports its start recorded (`--report`), and `reports/<agent>.md` |
| `idle` | its pane ended (on Rex) or its terminal ended (on Herdr Core), or its newest `inbox.log` line is a `TURN` or `GONE` |
| `working` | any other agent |

So on Rex a builder that wrote its report and then took review fixes reads `working` again while its pane works. On Herdr Core, `tree.json` is a record, not a live view: a terminal that ended after `stampede snapshot <job>` last ran reads as it was until the next snapshot (`finish` takes one too).

A scratch job with a gate waiting, one finished agent, one that asked the lead a question, one between turns and the lead (read on 18 Dec 2026, with no Faceplate on PATH, so the job prints as text and the last line says how to get the board):

```console
$ stampede dashboard <root>/jobs/2026-12-18-local-api-tests
blocked  2026-12-18-local-api-tests      now  Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?
  working  lead-api        now
  done     build-api       now  TURN build-api DONE
  working  review-api      now  QUESTION review-api: Which branch do I review?
  idle     build-docs      now  TURN build-docs
faceplate is not on PATH, so this is the job as text. For the live board: brew install vib-z/tap/faceplate (docs/DASHBOARD.md)
```

The first line is the job's row on the jobs board; the rest is one line per agent. `--text` prints the same without the last line.

### The job document

`stampede dashboard <job> --json` prints the job's row from the jobs board (every field in the [table below](#for-agents-the-json-document)) and three more:

| field | meaning |
|---|---|
| `ok` | `true` |
| `agents` | each of the job's agents, the lead first (from `agents.tsv` on the Herdr TUI, Rex and a Core relay job, from the nodes of `tree.json` on a Herdr Core job): `name`, `kind` (its CLI as the job recorded it, such as `claude` or `codex`), `state` (the table above), `since` and `age` (when its report, inbox file or brief last changed, else when the job recorded its agents), `last` (the newest `inbox.log` line that names it or one of its reports, such as a `TURN`, `GONE`, `REPORT` or `QUESTION` line; the lead's is its newest post in `outbox.log`), `status` (the report's `Status` word, or empty) and `report` (the full path of its first report with a `Status`, else of its first report there, or empty) |
| `needs` | each gate waiting for your yes, oldest asked first: `label` (`you`), `state` (`blocked`), `since`, `question` (the gate as it was asked) and `where` (its file). A finished job has none |
| `lines` | the newest 20 lines of `inbox.log`, the newest last |

It reads the job folder, and the briefs and reports its agents list, even outside it, and writes nothing. It exits 0, or 2 when the path is not a job folder.

## Without Faceplate

With no `faceplate` on PATH, the same jobs print as text, one line each, followed by one line on how to get the board. The exit code is 0, and no job ever waits on it:

```console
$ stampede dashboard
working  2026-12-17-local-login-page      now  TURN build-login DONE
blocked  2026-12-17-local-api-tests       now  Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?
done     2026-12-16-local-docs-pass     1d 3h  PR 9 merged; the report is reports/lead.md
faceplate is not on PATH, so these are your jobs as text. For the live board: brew install vib-z/tap/faceplate (docs/DASHBOARD.md)
```

`stampede dashboard --text` prints the list and never opens the board. `no jobs yet in <root>/jobs` means your `jobs_root` holds no job folder yet.

## Settings

Both keys are yours alone (user only), in your own `config.toml` ([Configure](CONFIGURE.md#every-key-with-its-default)):

| key | default | what it does |
|---|---|---|
| `dashboard.app` | `faceplate` | `faceplate`: the board when Faceplate is on PATH, else the text and the install line. `text`: always the text, with no line about Faceplate |
| `dashboard.board` | `""` | the board `stampede dashboard` opens: a file, or a name in Faceplate's library. Empty: `dashboards/stampede.toml` in this checkout |

**Your own board.** Faceplate keeps a library of boards in `~/.config/faceplate/dashboards/NAME.toml`. stampede never writes there by itself. To keep a copy of stampede's board there, one you can change, save it and point the setting at it:

```sh
faceplate dash save stampede ~/code/stampede/dashboards/stampede.toml
```

```toml
[dashboard]
board = "stampede"
```

Then `stampede dashboard` and `faceplate dash stampede` open the same board. Write the path of your own stampede checkout in place of `~/code/stampede`.

## For agents: the JSON document

`stampede dashboard --json` prints one JSON document, the one the jobs board reads (a job has [its own](#the-job-document)):

```json
{
 "ok": true,
 "jobs_root": "<root>",
 "jobs": [
  {
   "name": "2026-12-17-local-api-tests",
   "folder": "<root>/jobs/2026-12-17-local-api-tests",
   "owner": "local",
   "backend": "tui",
   "lead": "lead-tests",
   "state": "blocked",
   "since": 1797513004,
   "age": "now",
   "gates_open": 1,
   "question": "Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?",
   "msg": "Gate 0123456789ab (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?",
   "summary": ""
  }
 ]
}
```

| field | meaning |
|---|---|
| `name`, `folder` | the job folder's name and its full path |
| `owner` | the bot that started the job, or `local` |
| `backend` | `tui`, `native` (Herdr Core), `core` (a `--relay` job) or `rex` |
| `lead` | the lead's name |
| `state` | `blocked`, `done`, `idle` or `working`, as above |
| `since`, `age` | when anything in the folder, or one level down, last changed, in seconds since 1970, and how long ago in words |
| `gates_open`, `question` | how many gates of an unfinished job wait for a yes, and the one asked first, as it was asked |
| `msg` | the job's newest line: the open gate, else the finish summary, else the last line of `inbox.log` |
| `summary` | the line `stampede finish` left, or empty |

It reads only the job folders under `jobs_root`: no Herdr, no Herdr Core, no network, and it writes nothing in them. It exits 0, and leaves out a folder it cannot read at that moment.
