# Using stampede

stampede turns one ask into a job run by a lead agent in Herdr.
The lead plans in `plan.md`, starts helpers when it pays, and brings the owner only questions and gates.
A job runs on the Herdr TUI (tabs and panes), Herdr Core (a tree of terminals) or [Rex](docs/REX.md) (a preview).

## Before you start

- Install: clone the repo, run `./install.sh` ([README, Install](README.md#install)).
- `stampede doctor` checks the machine, each line with its fix (`--core`, `--rex`: one backend); warnings are the owner's.
- `stampede <command> --help`: flags and an example. `--json` on any: one object ([CLI-JSON](docs/CLI-JSON.md)).
- `herdr-trust <repo>` once per repo (under `FLEET_TRUST_ROOT`, default `~/code`), so agents skip the trust dialog.
- `stampede config show`: every setting, the layer that set it, and your config file, shaped as [config.example](config.example).
- Write the ask (the owner's words and plan) to a file outside the repo.

## Start a job

```bash
stampede new --file ask.md          # the Herdr TUI (default)
stampede new --core --file ask.md   # Herdr Core, only when asked; --rex: Rex
```

- Outside Herdr the TUI needs `--pane` or `--workspace`. Core and Rex take the git root (or `--cwd <repo>`); `stampede config set backend core` or `rex` sets your default.
- It prints `<lead> <job dir>` (on Core after `STARTED <lead> (<address>)`), exit 0. A refusal exits 2, making nothing.
- `BLOCKED` or `NOT READY`: the lead waits. Do what the line says; never start a second lead.
- An agent chat that relays the owner's answers also passes `--front-door` ([skills/stampede](skills/stampede/SKILL.md)).

## Then

| command | who runs it | what it does |
|---|---|---|
| `stampede tell <job> lead "<the owner's words>"` | the front door | passes words on, verbatim |
| `stampede ask <job> "<question>" [--option <a>]` | the lead | asks the owner; prints `ASKED <id>` |
| `stampede ask <job> --gate [--kind merge] --sha <commit> "<action>"` | the lead | asks for a gate; prints `GATE <id>` |
| `stampede post <job> "<text>" [--file <path>]` | the lead | the plan, a report; prints `POSTED <n>` |
| `stampede finish <job> "<one line>"` | the lead | ends the job; prints `FINISHED <job dir>` |

On Herdr Core also: `stampede start <job> <role>-<scope> --brief <file>` (or `-- <program>`) starts a helper, its model and effort from its role (`roles.build`).
`stampede tree <job>` lists the tree. `stampede close <job> [<agent>]` ends a subtree or the job: ask the owner first (code only stops a close from inside the job).
`stampede reopen <job>` brings back what stopped, and a whole job `close <job>` put away; a helper closed by name stays closed. A finished job reopens read-only.

## Where the job folder is

`<jobs_root>/jobs/<YYYY-MM-DD>-<owner or local>-<name>` (default root `~/code/herdr-jobs`); `<job>/workdir` holds the repo's path.

## What always needs the owner's yes

Merges, pushes to shared branches, deploys, sends, spends and closes ([gates.md](skills/herdr-fleet/references/gates.md): the list, and how a gate passes). Merge with `stampede merge`, never `gh pr merge`. Who records the yes:

- A job a bot started: the bot runs the `approve-gate` line it is handed.
- A chat outside Herdr: it starts the job with `--front-door` and does the same.
- A job started locally: the owner answers through `ask.command` (the phone by default), so it must work before the first gate.

## Go deeper

- Starting a job: [skills/stampede](skills/stampede/SKILL.md). Leading one: [skills/herdr-fleet](skills/herdr-fleet/SKILL.md), on Core [core.md](skills/herdr-fleet/references/core.md)
- A bot over SSH: [skills/grokbot-herdr](skills/grokbot-herdr/SKILL.md). Showing the plan first: [skills/share-plan](skills/share-plan/SKILL.md)
- Every command, its output and exit codes: [docs/CLI.md](docs/CLI.md). Changing stampede: [AGENTS.md](AGENTS.md). The rest: [README.md](README.md)
- `.ignore` keeps `film/`, `site/`, `assets/` and eval runs out of ripgrep.
