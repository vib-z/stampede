# Reference

Every command and helper script with its exit codes, how the code is laid out, every doc, and the credits.

## `stampede` commands and exit codes

Every command with its flags, the status words it prints (`STARTED`, `QUEUED`, `DELIVERED`, `SUBMITTED`, `BLOCKED`, `APPROVED`, `TIMEOUT`, `LEAD_GONE` and the rest) and one table of exit codes: [docs/CLI.md](CLI.md).

Every command an agent runs takes `--json` and prints one JSON object instead (`ok`, `command`, `status` and the facts the line names, or `error` and `retry` for a refusal), with the same exit code: [docs/CLI-JSON.md](CLI-JSON.md).

The command lists itself too: `stampede --help`, and `stampede <command> --help` for each one's flags and an example. `stampede` and `fleet-job` are the same command ([fleet_job.py](../skills/fleet/scripts/fleet_job.py), the entry; the [stampede package](../skills/fleet/scripts/stampede/) holds the commands, `stampede merge` and the hidden `stampede prepush` among them). In short: 0 done, 1 Herdr, Herdr Core or a program failed (or `doctor` found a `PROBLEM`), 2 a usage error or a refusal with its reason on one line, 3 `tell` queued behind a question card or `wait` timed out.

## Helper scripts

In [skills/grokbot-stampede/scripts/](../skills/grokbot-stampede/scripts/):

| script | does | exit |
|---|---|---|
| `herdr-trust <dir>` | pre-trusts a repo for Claude and Codex | 0, or 2 refused |
| `herdr-send <agent> <text>` | prompts an agent and confirms it from the status and the screen: `SUBMITTED` once a turn starts or the text leaves the prompt, a late start too. On an unfocused Claude or Codex prompt, text left there gets Enter again (never a slash command), then ctrl+c and `FAILED`. Refuses a pane you have focused before any key. One exception, set by stampede alone: the lead's own inbox and brief pointer go in while you look at its pane, and a draft there fails the send. For Claude and Codex, a missing or blank last screen read there also stops the send | 0, 1 failed, 2 usage |
| `herdr-reopen-snapshot <ws> <job dir>` | reads the live workspace (read only) and writes `REOPEN.md` and `reopen.sh` in the job folder: the tabs holding the job's agents (from `agents.tsv`), never another's agent. Given a `--relay` job's `<hc-key>`, it writes that job's record from `agents.tsv` and `core.json` | 0, or 1 with the reason |
| `<job>/reopen.sh` | recreates the workspace and resumes each agent's session; `--fresh` new sessions, `--prompt` re-sends the briefs, `--into <ws>` adds to an open workspace | 0, 2 a workspace with that label is open or policy refuses an agent, 3 a pane's folder is gone, 4 a tab did not open, 5 the new workspace could not be tagged for its bot, 64 usage |
| `<job>/reopen.sh` (a Core job) | the same as `stampede reopen <job>`: brings back what is not live from `tree.json`, parents first, under the cap | as `stampede reopen` |
| `<job>/reopen.sh` (a `--relay` job) | starts only what is not live, each once: the follower, the lead, then each worker; `--lead`, `--prompt` and `--fresh` as in [core-relay.md](../skills/fleet/references/core-relay.md#reopen) | 0, 1 a restart was not `STARTED`, 2 another caller is starting one, a folder is gone or policy refuses an agent, 3 the lead did not acknowledge a file |
| `herdr-doctor [--relay] [--tui\|--core\|--rex]` | read-only health check: `ok`, `warn`, `PROBLEM` lines; `-h` prints usage. It checks the stampede install and each backend that is installed (the Herdr TUI when `herdr` is on PATH, Herdr Core when `hc` is, Rex when its CLI is found, [The Rex CLI](REX.md#the-rex-cli)); one usable backend is enough, and `ok backend tui,core,rex` (or any of them) names where a job can run. `--tui`, `--core` or `--rex` checks that one only, each gap a `PROBLEM`. Rex: the CLI it used and where from (`ok rex at <path> (from <where>)`), API revision 24 or later (Rex 0.1.0-preview.25), and a server that answers. The event relay is checked when installed, or with `--relay`. It never starts a core or a Rex server | 0 ok, 1 a PROBLEM, 2 usage |
| `herdr-events-owner <ws> [<bot>\|--clear]` | tags a workspace, or an open Herdr Core job's key `hc-<12 hex>` or Rex job's key `rex-<12 hex>`, with the bot its events go to (a Rex job's go to the bot in its `owner` file, whatever the tag says); `-h` prints usage | 0, or 2 refused |
| `herdr-event-sweep` | run by the watchdog timer every 5 minutes: one look at the lead of each open Core job, and one `source` `hc` event per episode (`blocked`, `error`, `stale`, `dead`) ([remote/events-core.md](../remote/events-core.md#a-core-native-job-the-sweep)). `--alive` asks the selected core's socket for `hello`, never starting one; `--core-version` prints the running core's version; `--socket` prints its path | 0; `--alive` and `--core-version`: 0 up, 1 down; 2 usage |
| `herdr-event-core <job dir>` | the follower of a `--relay` job, started by `stampede new --core --relay`: follows the job's terminals, writes their lines to the lead's inbox and posts `source` `hc` events for the bot ([remote/events-core.md](../remote/events-core.md)) | 0 the job finished or never started, 1 relay down, 2 usage |
| `herdr-event-rex` | the Rex watcher, kept running by launchd on macOS and by its systemd user service, `herdr-event-rex.service`, on Linux: one `rex do -s <session> rex-watch.lua` per open Rex job (again 30 s after one ends), `TURN` and `GONE` lines a hook missed, the lead's `UNREAD` lines, and `source` `rex` events for a bot's job ([REX.md](REX.md#status-heard-from-rex)); its heartbeat, `$HERDR_EVENTS_HOME/rex/heartbeat`, holds the time and a line per open job (`<key> watched\|attaching\|down <session>`: watched once that watch's listener read every pane but one whose program ended); `-h` prints usage | 0 another one runs already, 1 it finds no Rex CLI or cannot run it ([REX.md](REX.md#the-rex-cli)); otherwise it runs until stopped |
| `herdr-event-post`, `herdr-event-flush`, `herdr-event-watchdog`, `herdr-event-claude-hook`, `herdr-event-codex-notify` | the event relay to a bot, with every exit code: [remote/events.md](../remote/events.md). While a job marker is present, a plain turn end in that workspace is not sent | 0; `herdr-event-post --strict`: 3 no route of its own or no URL, 4 not queued, 6 a malformed `workspace`; 5 an event with an `event_id` (a follower's, a Rex alert) not queued. `--owned` (a Rex job's watcher, hook and `finish` events, to the bot in its `<job>/owner`; its questions, gates and posts stay `--strict`): only its owner's route, else held in `dead/`, exit 0. Without either flag, a Rex job's event goes as `--owned`, and one of a Rex pane with no valid key is dropped (`--strict`: 6). `--echo` prints each line it logs; `--queue-only` queues it and returns without the fast-path flush, for a caller that flushes after (a Rex job's `finish`) |

## Repo layout

```text
README.md  CHANGELOG.md  CONTRIBUTING.md  RELEASING.md  SECURITY.md  LICENSE  VERSION
AGENTS.md  CLAUDE.md  SKILL.md  USING.md  config.example  install.sh  herdr-plugin.toml
.github/                issue and pull request templates, workflows/ci.yml (macOS and Linux CI)
skills/fleet/           fleet (SKILL.md), agents/openai.yaml (Codex display name),
                        references/ (core.md for Core, core-relay.md for --relay, rex.md for Rex),
                        gemini-status/ (the Gemini extension that gives a Gemini lead a status),
                        scripts/fleet-job, fleet_job.py (the entry), fleet-watch.sh, and scripts/stampede/,
                        the commands, one module per concern: base, job (the job folder), screen (screen brief
                        to text and PNGs), hcapi (Herdr Core),
                        herdrapi (Herdr), agents (per CLI), leads (one row per CLI that can lead: its flags, first prompt,
                        prompt reader and leave keys), owner (questions, gates, tell, finish), hooks, tui,
                        native (a Core job) with corebrief (its lead's brief), relay and handed (the --relay path), cli (the parser and help),
                        room (start --clean-room and --targeted-fix), rex (a Rex job) with rex-watch.lua (the Rex watcher's listener), doctor and check (stampede doctor and stampede check),
                        dashboard (stampede dashboard: the job folders as rows, or one job's document and its board, in Faceplate or as text), gates (stampede merge, the
                        pre-push hook and each job's gate record), out (--json),
                        settings (the layered config, and the editor of your own file) with defaults.toml
                        (every key and its default), setup (stampede setup), pstack (pstack for coding jobs:
                        where each lead CLI has it, the brief's sentence, the line when it is missing);
                        core_native.py re-exports native
skills/grokbot-stampede/   the bot front door: SKILL.md, scripts/ (herdr-send, herdr-trust, herdr-doctor,
                        the relay, herdr-event-sweep: the Core sweep and probes,
                        herdr-event-core: a --relay job's follower, herdr-event-rex: the Rex watcher)
skills/herdr-fleet/     alias for fleet, with links for existing callers
skills/grokbot-herdr/   alias for grokbot-stampede, with links for existing callers
skills/share-plan/      the plan review, on request
skills/stampede/        the front door: "use stampede" in any chat starts a lead
scripts/stampede        the command (also linked as fleet-job); answers --version and update
scripts/stampede_update.py   the daily release check and stampede update
scripts/herdr-plugin-event   the Herdr plugin's event hook
dashboards/stampede.toml     the Faceplate board stampede dashboard opens (docs/DASHBOARD.md)
dashboards/job.toml          optional job board for stampede new --dashboard or stampede dashboard <job>
remote/                 front-door guides
docs/                   GUIDE.md, SETUP.md, CORE.md, SAFETY.md, CONFIGURE.md, TROUBLESHOOT.md, REFERENCE.md,
                        STATUS.md, LINUX.md, RUNS.md, CLIENTS.md, CLI.md (every command), CLI-JSON.md (--json),
                        CORE-NATIVE.md (a Core job's shape), REX.md (a job on Rex), DASHBOARD.md (the Faceplate board),
                        superpowers/specs/ (the design),
                        superpowers/plans/ (the build plans), images/
assets/                 the poster, the teaser and the demo GIF
site/                   index.html sends visitors to one of two landing pages, v1/ or v2/
site/screen/            the local screen recording editor (index.html, screen.css and screen.js)
tests/                  python3 -m unittest discover tests; fake_hc.py (a fake Herdr Core),
                        fake_herdr.py (a fake Herdr TUI, for mixed jobs), fake_rex.py (a fake Rex),
                        core_smoke.py (CI, a real one)
                        test_clients.py and clients_run.py: the cross-client suite (docs/CLIENTS.md)
tests/evals/            the evals: cases.json, run.py, record.py, live/, linux/, runs/ (tests/evals/README.md)
```

## Docs

| doc | for |
|---|---|
| [README.md](../README.md) | the front page: what stampede is, what you need, install, your first job, safety in short |
| [docs/GUIDE.md](GUIDE.md) | how a job flows, with and without a bot, what it works with, the screenshots, how it works, one job walked through, the front doors |
| [docs/SETUP.md](SETUP.md) | the full setup: installer, unattended agents, the event relay, uninstall |
| [docs/CORE.md](CORE.md) | running a job on Herdr Core: the tree and the roles, one Core job start to finish, reopen and close |
| [docs/REX.md](REX.md) | running a job on Rex, a preview: when, its parts, one Rex job start to finish, tell, questions and gates, what is not built yet |
| [docs/DASHBOARD.md](DASHBOARD.md) | `stampede dashboard`: your jobs, and each job, on a live Faceplate board, how stampede and Faceplate work together, the text it prints without Faceplate, its settings and its JSON |
| [docs/SAFETY.md](SAFETY.md) | every gate that needs your yes, who records it, and what code holds |
| [docs/CONFIGURE.md](CONFIGURE.md) | the layers, every key with its default, and the environment-only variables |
| [docs/TROUBLESHOOT.md](TROUBLESHOOT.md) | each message you may see with its fix, and the FAQ |
| [docs/REFERENCE.md](REFERENCE.md) | this page: the commands and helper scripts with their exit codes, the repo layout, the docs, the credits |
| [docs/STATUS.md](STATUS.md) | what works and how it was tested, and the roadmap |
| [docs/LINUX.md](LINUX.md) | stampede on Linux: what was verified and how, the install, the timers, what differs from macOS, the gaps |
| [USING.md](../USING.md) | the one page an agent reads first to run a job: start it, the commands that follow, the job folder, the gates |
| [SKILL.md](../SKILL.md) | the skill entry point, routing each role to its skill |
| [fleet](../skills/fleet/SKILL.md) | the lead's playbook for the [Herdr TUI](../skills/fleet/references/tui.md), [Herdr Core](../skills/fleet/references/core.md), [Rex](../skills/fleet/references/rex.md) and [Core relay](../skills/fleet/references/core-relay.md), with [failure modes](../skills/fleet/references/failure-modes.md) |
| [grokbot-stampede](../skills/grokbot-stampede/SKILL.md) | how a bot starts and relays a job over SSH |
| [docs/CLI.md](CLI.md) | every command: its flags, the status words it prints, and the exit codes |
| [docs/CLI-JSON.md](CLI-JSON.md) | `--json`: the one object each command prints, its status values and facts |
| [docs/CORE-NATIVE.md](CORE-NATIVE.md) | the shape of a Core job: the tree, labels, messages, events, the job folder and the commands, for a client that draws one |
| [remote/](../remote/README.md) | one guide per front door, Moshi and the event relay |
| [docs/RUNS.md](RUNS.md) | real runs, with timelines and what changed because of them |
| [docs/CLIENTS.md](CLIENTS.md) | the cross-client suite: every client stampede claims reaching the same outcomes on the Herdr TUI, Herdr Core and Rex, the matrix, the live runbook, and which client does worse |
| [tests/evals/README.md](../tests/evals/README.md) | the evals: the dataset, how a run is recorded, the baseline and after runs |
| [the lean design](superpowers/specs/2026-10-21-stampede-lean-design.md) | why stampede is shaped this way |
| [the Rex design](superpowers/specs/2026-12-02-rex-backend-design.md) | why a Rex job is shaped this way, and the four questions answered before its build |
| [site/](../site/README.md) | the two landing pages, Screen brief and the launch link |
| [CHANGELOG.md](../CHANGELOG.md) | what each version shipped |
| [RELEASING.md](../RELEASING.md) | how a maintainer cuts a release: VERSION, the changelog, the tag, the GitHub Release |
| [CONTRIBUTING.md](../CONTRIBUTING.md), [SECURITY.md](../SECURITY.md) | how to help, and how to report a security problem privately |

## Credits and license

Built on [Herdr](https://herdr.dev) and its agent automation, with [Moshi](https://getmoshi.app/docs/herdr) for the phone. A stream of many small, independent coding tasks fits [herdr-projects](https://github.com/eliasstravik/herdr-projects) better. [tests/fixtures/hc-schema-0.1.20.json](../tests/fixtures/hc-schema-0.1.20.json) is the output of `hc schema` from Herdr Core 0.1.20, which names its licence as Apache-2.0; it is kept unchanged, for the tests only.

The dashboard is drawn by [Faceplate](https://github.com/vib-z/faceplate) (MIT), stampede's companion project by the same maker, [vib-z](https://github.com/vib-z). stampede ships a jobs board and a template for a single job. Only `stampede new --dashboard` asks the lead to add panels.

Product marks: [docs/images/logos/SOURCES.md](images/logos/SOURCES.md). The [archived brand kit](https://github.com/vib-z/stampede/blob/7f9b68f490257189928e15eeda04b316c3e8972b/site/brand/README.md) includes the Open gate logo and the [visual guide](https://github.com/vib-z/stampede/blob/7f9b68f490257189928e15eeda04b316c3e8972b/site/brand/guide.html).

[MIT](../LICENSE), copyright 2026 stampede contributors. The code licence does not grant rights to the stampede name or marks. See [brand credits](https://github.com/vib-z/stampede/blob/7f9b68f490257189928e15eeda04b316c3e8972b/site/brand/CREDITS.md).
