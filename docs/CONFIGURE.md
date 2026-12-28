# Configure

This page lists every setting, its default and where to change it.
A setting changes how stampede behaves. Each one has a default, the value it takes when you set nothing, so you need to set none.

- [Account folders](#account-folders)
- [Effort: the default, and how to change it](#effort-the-default-and-how-to-change-it)
- [Every key, with its default](#every-key-with-its-default)
- [Environment only, with defaults](#environment-only-with-defaults)

stampede reads each setting from these layers, in this order. When two layers set the same key, the later one wins:

1. the defaults, in [defaults.toml](../skills/fleet/scripts/stampede/defaults.toml), the list of every key;
2. yours: `~/.config/stampede/config.toml` (`$XDG_CONFIG_HOME/stampede/config.toml` when that is set);
3. the project's: `.stampede.toml` at the root of the repo (your project's folder), which the project can commit (save in its history);
4. the environment variables in the key table below. Core launches also pass along `XDG_CONFIG_HOME` when it is set, so commands in those terminals read the same config;
5. the command's own flags (`--lead`, `--lead-model`, `--lead-effort`, `--max-helpers`, `--post-deploy-full-suite`, `--no-post-deploy-full-suite`, and `start`'s `--kind`, `--model`, `--effort`), then `--set key=value`.
   `--set` works on `new` and `start`, and you can give it more than once. Its value is read as TOML, the format of these files, and a bare word is read as text.

**The short way.** `stampede setup` asks the settings most people choose (pstack for coding jobs, the lead, effort, where jobs run and the review step) and writes your file for you: [Your preferences](SETUP.md#your-preferences).

[config.example](../config.example) holds every key with its default. For any other key, copy it to `~/.config/stampede/config.toml` and keep only what you change:

```bash
mkdir -p ~/.config/stampede && cp config.example ~/.config/stampede/config.toml
stampede config show                     # every setting and the layer that set it; exit 1 when the config has problems
stampede config show --json              # {values, sources, files, environment, problems}
stampede config show --job <job>         # what that job saved at new
stampede new --file ask.md --set helpers.max=6 --set lead.kind=codex
```

**What a job remembers.** `stampede new` saves the settings it worked out, with the layer of each value, in `<job>/settings.json`. Every later command of that job reads them there.
Anything not saved then follows your current config. A later command's own `--set` still wins for that command, and `<job>/max-helpers` for its job.

**User-only settings.** `jobs_root`, `trust_root`, `ask.command`, `lead.allow`, `lead.forbid`, `workers.forbid`, `workers.max_effort`, `backend`, every `profile.` key, every `gates.` key, every `dashboard.` key and every `finish.` key are yours alone to set.
stampede reads these only from your file, the environment or a flag. It skips each one in a repo's `.stampede.toml`, with a problem line. It never saves them in `settings.json`, because the job's agents can write that file.

**Model lists.** The lists match exact model names. stampede refuses a model in `lead.forbid` even when it is also in `lead.allow`. Use these lists for your own choices, for example to let only Claude Opus 5.5, Claude Fable 5.2, GPT-6.2 Sol and GPT-6.2 Astra lead.
A job's gates and account folders are fixed at `stampede new`, in the owner-side record ([Safety](SAFETY.md)). The lists and the other user-only settings follow your live config at every command.

**Reopen checks the rules too.** Before a reopen (plain or `--fresh`) starts anything, stampede checks the recorded model and effort of each agent it would start again against your current `lead.allow`, `lead.forbid`, `workers.forbid` and `workers.max_effort`.
If either lead list is set, reopen refuses when the job has no recorded lead, and checks the recorded model of a lead it would restart. It does not check agents still running, or plain programs.
An older TUI `reopen.sh` still works as it was written, without this check. Run `herdr-reopen-snapshot` to write a new one that checks.

**Problems.** `stampede config show` names each problem and exits 1. stampede skips unknown keys, values of the wrong type or outside a key's choices, and files that do not parse. `stampede new` refuses to start a job while there is a config problem (exit 2).

## Account folders

Use a separate sign-in folder for each account. Sign in with the CLI first. For example, if your work account uses `~/.codex-work`, choose it for one Rex job with:

```bash
stampede new --rex --file ask.md --lead codex --set profile.codex=~/.codex-work
```

To use that account by default, put these lines in your own `~/.config/stampede/config.toml`. Omit either line to leave that CLI alone.

```toml
[profile]
codex = "~/.codex-work"
claude = "~/.claude-work"
```

- Give an absolute path or a path starting with `~/`. On the computer that runs `new`, `CODEX_HOME` and `CLAUDE_CONFIG_DIR` override the file. A `--set` on `new` wins over both. To pick the usual personal folders explicitly, use `--set profile.codex=~/.codex` and `--set profile.claude=~/.claude`.
- With no selection, each CLI keeps its usual environment. A selection applies to the lead, workers, reviewers and restarts, including reopen where supported. Each CLI reads its own folder. Other CLIs keep their own sign-ins.
- Check `stampede config show --job <job>` for the saved paths. The [owner record](SAFETY.md) holds the expanded paths, never sign-in details. The job keeps using those paths if the settings change. Changing the sign-in inside a folder affects every job using it.
- On the Herdr TUI, a job with an account folder opens a new shell for each agent. For helpers, pass the last agent pane in the tab as `--pane` and let stampede [place the new pane](#helper-panes). For a new lead tab, use `--workspace`. Stampede also passes `HERDR_EVENTS_DIR` to each of these shells so helpers can find the owner record. Avoid shell startup commands that overwrite the chosen variables.

## Effort: the default, and how to change it

Effort is how hard an agent thinks before it acts. By default:

- **The lead** runs at extra high (`xhigh`) on either CLI.
- **Worker roles** default to `medium` for build, research, review, design, qa, copy, test, and any other role, which takes `roles.default`.
- A [targeted fix](CLI.md#targeted-fixes) uses `dev.fix_effort` instead of the role's effort on both Claude and Codex. An explicit `--effort` wins.
- **On any model.** Picking another model keeps the effort. Only an effort you set changes it.

You can change both, for one job, one worker or every job: see the table below.

**A cap on worker effort** is optional. Set `workers.max_effort`, and stampede checks each worker's effort after role defaults and flags. It refuses an effort above the cap, or outside the listed levels.
With a cap set, if no effort is found for Claude, Codex or Hermes, give `--effort`. Cursor and Kimi can start without one, because stampede passes them no effort flag. Each CLI's levels are in [clis.md](../skills/fleet/references/clis.md).

| to change | do this |
|---|---|
| the lead, for one job | `stampede new --file ask.md --lead-effort max` |
| the lead, for every job | `effort = "max"` under `[lead.claude]` (or `[lead.codex]`) in your config |
| one role, for one job | `stampede new --file ask.md --set roles.research.effort=high` (the job saves it) |
| one role, for every job | `effort = "high"` under `[roles.research]` in your config, or in a repo's `.stampede.toml` |
| one worker | `stampede start <job> build-api --brief <file> --effort high` |
| one worker on another model or CLI | `stampede start <job> build-ui --brief <file> --kind codex --model <model> --effort high` |

On the Herdr TUI, `start` also needs `--pane <id>`, the pane the worker runs in.
A role's effort goes only with its own CLI. Outside targeted fixes, with `--kind codex` on a Claude role, give `--effort` too, or Codex uses its own default.

## Every key, with its default

| key | default | environment | what it does |
|---|---|---|---|
| `backend` | `tui` | | where `stampede new` runs a job given no `--core`, `--rex`, `--pane` or `--workspace`: `tui` (the Herdr TUI; outside a Herdr pane `new` refuses), `core` (Herdr Core), `rex` ([Rex](REX.md), a preview), or `auto` if you ask for it (the TUI inside a Herdr pane, Core anywhere else; never Rex). A flag for another backend wins over it. `stampede config set backend <tui\|core\|rex\|auto>` writes it to your file (user only) |
| `jobs_root` | `~/code/herdr-jobs` | `FLEET_JOBS_ROOT` | where job folders go: every job folder, on every backend, is `<root>/jobs/<date>-<owner or local>-<slug>`, never in a repo (user only) |
| `trust_root` | `~/code` | `FLEET_TRUST_ROOT` | the folder your trusted repos sit in. A Core job's repo must sit under it (user only). `herdr-trust` and `herdr-doctor` read only `FLEET_TRUST_ROOT`: if you move the root, export that too |
| `profile.codex` | `""` | `CODEX_HOME` | [Account folder](#account-folders) for Codex across the job (user only) |
| `profile.claude` | `""` | `CLAUDE_CONFIG_DIR` | [Account folder](#account-folders) for Claude across the job (user only) |
| `lead.kind` | `claude` | `FLEET_LEAD_KIND` | the lead's CLI when `stampede new` has no `--lead`: `claude` or `codex` (recommended), or any other agent: on the Herdr TUI one Herdr starts (`herdr agent start --help` lists them), on Herdr Core and Rex one whose CLI is on `PATH`. `--core --relay` takes `claude` or `codex` only, `--fork` `claude` only |
| `lead.forbid` | `[]` | `FLEET_LEAD_FORBID` (comma-separated) | exact models that may not lead a job. `stampede new` refuses one before it makes anything. Restarting a TUI or Core relay lead with `stampede start` checks the list too (user only) |
| `lead.allow` | `[]` | `FLEET_LEAD_ALLOW` (comma-separated) | when set, the only exact models that may lead. Checked at `new`, on a lead restart with `start`, and before a reopen starts the lead again (user only) |
| `lead.claude.model`, `lead.claude.effort` | Claude Opus 5.5 (its id is in config.example), `xhigh` | `FLEET_LEAD_MODEL`, `FLEET_LEAD_EFFORT` | a Claude lead's model and effort |
| `lead.codex.model`, `lead.codex.effort` | GPT-6.3 Astra (its id is in config.example), `xhigh` | `FLEET_LEAD_MODEL`, `FLEET_LEAD_EFFORT` | a Codex lead's model and effort. `FLEET_LEAD_MODEL` and `FLEET_LEAD_EFFORT` set a pair: a `gpt-...` model sets the Codex pair, any other (or none) the Claude pair. `new --lead-model` and `--lead-effort` set the pair of the lead's own CLI |
| `lead.<kind>.model`, `lead.<kind>.effort`, `lead.<kind>.args` | empty: the CLI's own default; `[]` | | a lead of any kind: its model and effort (strings), and `args`, its CLI's own flags, added after stampede's, such as `[lead.opencode]` `args = ["--model", "<model>"]`. stampede sets a model and an effort with its own flags for `claude`, `codex`, `hermes` and `grok`, a model only for `cursor`, `kimi` and `gemini` ([clis.md](../skills/fleet/references/clis.md)); for any other kind it refuses `--lead-model` and `--lead-effort` and names `args`. `args` reaches the lead on every backend, a Claude or Codex lead on Herdr Core too. `args` is user only: it is read from your own file at every start of the lead, never from a repo's `.stampede.toml` or the job folder, so no repo can give your lead a flag |
| `dev.pstack` | `true` | | coding jobs. `true`: when [pstack](SETUP.md#pstack) is installed for the lead's CLI, the lead's brief tells it to load pstack for coding work (a feature, a fix, a refactor or a code review) and to leave it alone on any other job; when pstack is missing, the job runs without it, `stampede new` prints one line with the install command, and `stampede doctor` shows a `warn`. `false`: no sentence in the brief and no line. Yours, a repo's or one job's (`--set dev.pstack=false`). `stampede setup --pstack <yes\|no>` writes it to your file |
| `dev.fix_effort` | `"low"` | | Effort for `start --targeted-fix`. Choose a level supported by the CLI from the list under `workers.max_effort`. |
| `dev.post_deploy_full_suite` | `false` | | Set to `true` to ask the lead for the full suite as well as a smoke check [after an approved deploy](CLI.md#checks-after-a-deploy). Override per job with `new --post-deploy-full-suite` or `new --no-post-deploy-full-suite`. |
| `workers.forbid` | `[]` | | exact models workers may not use. Checked by `stampede start` on every backend after role defaults and flags. With a non-empty list, give `--model` if no model resolves (user only) |
| `workers.max_effort` | `""` | | highest worker effort allowed. Levels rise from `none` through `minimal`, `low`, `medium`, `high`, `xhigh`, `max` and `ultra`. Empty leaves the effort open (user only). Programs run after `--` skip both worker checks. Queued native workers are checked again against live policy before their first launch |
| `roles.<role>.kind`, `.model`, `.effort` | every role at `medium`: `build`, `research`, `copy`, `default`: Claude Opus 5.5; `test`: Claude Sonnet 5.5; `review`, `qa`, `design`: Codex GPT-6.2 Astra (the ids are in config.example) | | what `stampede start <job> <role>-<scope>` gives a helper that names no `--kind`, `--model` or `--effort`. The role is the name up to its first `-`; any other role takes `roles.default`. A role's model and effort go only with its own kind, so `--kind codex` on a Claude role leaves the model to Codex. Add a role of your own as `[roles.<name>]`. Not for a program after `--` |
| `review.step` | `end` | | the review step the lead's brief asks for, with its reviewer from `roles.review`: `end` (one pass at the end, by another model than the builder's), `each` (one per pull request or step) or `none` (no review step: the brief says you switched it off). Nothing enforces it |
| `ask.command` | `moshi-hook ask --require-remote --source fleet --timeout 24h` | `FLEET_ASK_CMD` | what `stampede ask` runs, for a question or a gate, in a job started here (a bot's job asks its bot). The options and the question are added at the end (user only) |
| `brief.sections` | the seven headings of the [hand-off template](../skills/fleet/references/brief.md) | | the sections every worker's brief must fill |
| `helpers.max` | `12` | `STAMPEDE_MAX_HELPERS` | a Core job: how many helpers may work at once in the lead's tree, at any depth; a start over it is queued (`--max-helpers` or `<job>/max-helpers` per job) |
| `helpers.layout` | `grid` | | [Helper panes](#helper-panes) on Herdr TUI, Rex and Core. Choose `grid`, `columns` or `rows` |
| `helpers.tab_panes` | `4` | `STAMPEDE_TAB_PANES` | a Core job: live terminals per layout tab label (`main`, `main-2`, ...) before a helper goes to the next |
| `timeouts.wait` | `3600` | | seconds `stampede wait` waits before exit 3 (`--timeout` per call) |
| `timeouts.hc_call` | `60` | | seconds one `hc` call may take on top of what the command itself waits for |
| `timeouts.leave` | `15` | | seconds an idle agent has to leave after `/exit` or `/quit` at `stampede close` |
| `timeouts.hold_settle` | `5` | | seconds a `--relay` terminal must have been at rest before its turn count can start a hold |
| `gates.merge` | `true` | | `stampede merge` needs a gate approved at the reviewed commit; `false` merges a passing review without one, logged (user only) |
| `gates.push_default_branch` | `true` | | the `pre-push` hook (git's check before a push) stops a job's agent pushing to the default branch without a gate; `false` lets it, logged (user only) |
| `gates.deploy`, `gates.publish`, `gates.send`, `gates.spend` | `true` | | the lead asks before a deploy, publishing, sending or any spend; `false` tells it that one needs no yes (user only) |
| `gates.close` | `true` | | the lead asks before closing a helper's terminals; a whole job never closes from inside it, except by `finish.auto_close` (user only) |
| `merge.method` | `squash` | | how `stampede merge` merges: `squash`, `merge` or `rebase` |
| `dashboard.app` | `faceplate` | | what `stampede dashboard` opens: `faceplate`, a live board of your jobs in [Faceplate](https://github.com/vib-z/faceplate) when it is on PATH, else the jobs as text with one line on how to install it; `text`, always the jobs as text ([Dashboard](DASHBOARD.md)) (user only) |
| `dashboard.board` | `""` | | the Faceplate board `stampede dashboard` opens: a file, or a name in Faceplate's library (`~/.config/faceplate/dashboards/NAME.toml`). Empty: `dashboards/stampede.toml` in this checkout (user only) |
| `claude.idle_compaction` | `true` | | `false`: every Claude agent a job starts gets `"idleCompaction": false` in its settings file, so Claude Code (2.1.290 or later) does not [compact it while it waits](https://code.claude.com/docs/en/settings-reference.md#idlecompaction) for its next prompt. `true` leaves Claude Code's own setting, which compacts a long conversation idle for about an hour (user only) |
| `finish.auto_close` | `false` | | `true`: after `stampede finish`, a Herdr TUI job's own workspace closes by itself once every agent is idle and `finish.close_after` has passed. It stays open, with the reason in `<job>/close.log` and a `kept` event, when any pane is not one of the job's agents, an agent is working or blocked, a git folder its panes use has uncommitted or untracked files, a gate waits on you, another job is open there, or the reopen record fails. Otherwise it writes the reopen record, clears the owner tag, closes the workspace and sends a `closed` event. Herdr Core jobs are left alone (user only) |
| `finish.close_after` | `600` | | seconds the workspace stays open after every agent went idle, so a bot or you can read the lead's last screen (user only) |

## Helper panes

On the Herdr TUI, pass the last agent pane in the tab to [`start --pane`](CLI.md#start-a-job). Stampede keeps focus where it is. The new shell uses the given pane's folder even when the split goes elsewhere in the tab.

- `grid` uses the largest live agent pane of this job in the tab. The newest wins a tie. Stampede compares the pane's width and height as fractions of the space the job occupies. It splits right if twice the width exceeds the height, otherwise down. With equal splits, agent 2 goes right of 1, 3 below 2 and 4 below 1.
- `columns` splits the given pane to the right. `rows` splits it down.
- If Herdr cannot show the layout, `grid` splits the given pane to the right. A prepared shell without account folders starts the worker in place.

[Rex](REX.md#the-parts-of-a-rex-job) uses the same grid rule with its own window sizes. [Herdr Core](CORE-NATIVE.md#layout-labels) records layout labels.

## Environment only, with defaults

Other programs read these, so they stay environment variables (named values your shell passes to every program it starts).
Export them in your shell profile, or in the shell file `~/.config/stampede/config` (`$XDG_CONFIG_HOME/stampede/config` when that is set), sourced from your profile.
The relay scripts read that file themselves, so the hooks and the timers see it with no line in your profile.
- They read only its plain lines, `NAME=value` or `export NAME=value`: the value bare or quoted, with `$HOME` or a leading `~/` at most. They run nothing in it, so a value worked out by a command belongs in your shell profile. `herdr-doctor --relay` names the lines they skip.
- A file over 4 KB or 100 lines is not read, and `herdr-doctor --relay` says so.
- A value the environment already holds wins over the file. The Herdr plugin event is the exception: it sources the file as shell, and there the file's value wins.
- `stampede config show` lists them with their current values. A Core job passes them, and the environment names above, to every terminal it starts.

| variable | default | what it does |
|---|---|---|
| `FLEET_WATCH_INTERVAL` | `30` | seconds between `fleet-watch.sh` passes (a bot outside Herdr) |
| `FLEET_WATCH_PASSES` | `0` | stop the watch after this many passes; 0 runs until stopped |
| `FLEET_WATCH_NOTIFY` | `1` | `0` turns off the watch's phone push. A `--core --relay` job's follower pushes stalls and ended terminals to the phone (`moshi-hook notify`) only when it is `1`; unset, it does not |
| `HERDR_EVENTS_MACHINE` | short hostname (`hostname -s`, else the name before the first dot) | the machine label sent with every event |
| `HERDR_EVENTS_HOME` | `~/.herdr-events` | the event queue and dead letters |
| `HERDR_EVENTS_ROUTES_DIR` | `$HERDR_EVENTS_DIR/routes` | one file per route, `URL=` and `KEY=` |
| `HERDR_EVENTS_STALE_MINUTES` | `30` | the watchdog's sweep of a Core job's lead, and a `--core --relay` job's follower: minutes a working terminal's screen may stay unchanged, with no status or turn change, before one `stale` (the TUI watchdog's fixed 30) |
| `HERDR_EVENTS_DIR` | `~/.config/herdr-events` | owner tags (`owners/`), job markers (`jobs/`), handed panes' marks (`handed/`), and the routes when `HERDR_EVENTS_ROUTES_DIR` is unset |
| `HERDR_EVENTS_FLUSH_LOG` | `~/.herdr-events/flush.log` | the flusher's log |
| `HERDR_EVENTS_FALLBACK_ROUTE` | unset | a route's name, a file in the routes folder: an owner with no route file of its own goes there instead of `default`, and a Codex turn with no Herdr pane and no Core terminal (the Codex desktop app) is sent there as source `codex-desktop`, with no workspace or owner, instead of skipped. Any other value is ignored (logged), and events go as when it is unset. A question or a gate never uses it |
| `HERDR_EVENTS_LAUNCHD` | `local` | macOS: the label prefix of the launchd jobs `herdr-doctor` checks, `<prefix>.herdr-event-watchdog` and `<prefix>.herdr-events-flush`, and with `--rex` the Rex watcher's `<prefix>.herdr-event-rex` |
| `HERDR_DOCTOR_EXTRA` | unset | an absolute path to an executable of your own that `herdr-doctor` runs last, never through a shell, with empty stdin. Its first 64 KB print with control bytes removed (cut at a line end, with a line that says so). Each line that starts `PROBLEM` counts toward exit 1, all of them. A missing or failing one, or one not done in 30 seconds (it and its process group are ended), is one `warn` |
| `HERDR_EVENTS_OWNER` | unset | set per command by a bot, never in a config file: at `stampede new`, the bot that started the job (else the workspace's owner tag), so its gates go back to it |
| `HC` | `hc` | the Herdr Core binary, 0.1.13 or later |
| `REX_SERVER` | unset: this computer's own | Rex's own: the Rex server, as `rex -S` takes it; a Rex pane sets it to its own server. `stampede new --rex` records it as the job's server unless `--rex-server` names one, and never reads it again; the server must run on this computer ([A job on another computer](REX.md#a-job-on-another-computer)). `herdr-doctor --rex` checks the server it names |
| `REX` | unset: `rex` on `PATH`, then `$REX_BIN_DIR/rex`, then where Rex installs it | the [Rex](REX.md) CLI, 0.1.0-preview.25 or later (API revision 24). `install.sh` saves the one it finds here, so a shell over `ssh` and the Rex watcher find it too. When it holds a value, it is the only place stampede looks; empty counts as unset ([The Rex CLI](REX.md#the-rex-cli)) |
| `HC_SESSION` | `default` | Herdr Core's own: which core; each name is a separate core with its own terminals and state. A Core job keeps the one it was made with (`<job>/endpoint`) and passes it to every terminal; a command from a shell set to another is refused |
| `HC_SOCKET` | Core's default path for the session | Herdr Core's own: that core's socket; passed on like `HC_SESSION`. Set to the default socket's own path, it is the default core |
| `STAMPEDE_APP_SPACE` | `0` | `1`: every `stampede new --core --relay` job labels its lead and workers for the Herdr app, as `--app-space` does ([core-relay.md](../skills/fleet/references/core-relay.md#in-the-herdr-app)); a Core job always carries the app's labels |
| `STAMPEDE_NO_UPDATE_CHECK` | `0` | `1` turns off every check for a newer release: the daily line, and the note `new` prints ([Updating](SETUP.md#update)) |
| `STAMPEDE_UPDATE_URL` | `https://api.github.com/repos/vib-z/stampede/releases/latest` | where the check reads the latest release and its notes, at most once a day; the tests point it at a local file |
