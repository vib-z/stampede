# Troubleshoot

Find the message you see in the left column, then do what the right column says. A word in `<angle brackets>`, or `...`, stands for a part of the message that changes.

- [Install, update and the health check](#install-update-and-the-health-check)
- [Starting and running a job](#starting-and-running-a-job)
- [Plans, reviews and gates](#plans-reviews-and-gates)
- [Herdr Core jobs](#herdr-core-jobs)
- [Rex jobs](#rex-jobs)
- [The relay and bots](#the-relay-and-bots)
- [More help](#more-help)
- [FAQ](#faq)

## Install, update and the health check

PATH is the list of folders your terminal searches for commands. More: [Setup problems](SETUP.md#setup-problems).

| what you see | fix |
|---|---|
| `stampede needs Python 3.9 or later (this is <version>)` | put a newer `python3` first on PATH: stampede runs the first one it finds there |
| `warn pstack is not installed for a Claude lead, so coding jobs run without it: ...` from `stampede doctor`, or `note: pstack is not installed for a Claude lead, so this job runs without it. ...` from `stampede new` (`Codex` for a Codex lead) | nothing is broken: the job runs without pstack. To use pstack on coding jobs, run the install command the line names ([pstack](SETUP.md#pstack)). To stop both lines, run `stampede setup --pstack no` |
| pstack is installed, but the lead's brief does not mention it | it must be installed for the agent program that leads: pstack for Claude does not reach a Codex lead. `stampede doctor` says what it found for the CLI in `lead.kind`. Check also that `dev.pstack` is `true` in `stampede config show`, and that a plugin installed for one project is the job's repo. Check the saved [account folder](CONFIGURE.md#account-folders) for the lead's CLI and [where it looks](SETUP.md#pstack). |
| An agent uses the wrong sign-in | Check `stampede config show --job <job>`. Check that the CLI is signed in under that folder and that no wrapper or shell startup file resets the variable. To choose a different folder, start a new job. |
| `the saved account folders are missing` | Use the same `HERDR_EVENTS_DIR` and job path as at `new`. If you lost the owner record, start a new job with the intended folders. |
| `stampede setup: <file> would change as shown: run it again with --yes to save that; nothing was changed` (exit 2) | setup ran with no terminal and your settings file already exists, so it showed the change and wrote nothing. Run the same line with `--yes`, or run `stampede setup` in a terminal and answer the question at the end |
| `stampede setup: <file>: its <key> is not one plain line <name> = <value>: edit the file by hand; nothing was changed`, or `... the change would not set only <key> ...`, or `... does not parse ...` (also from `stampede config set`) | your settings file holds that key in a form stampede does not edit, such as `lead.kind = "codex"` on one dotted line, or the file is not valid TOML. Nothing was written. Open the file, put the key on its own line under its table (`[lead]`, then `kind = "codex"`), and run the command again |
| `stampede setup: the lead may not run on <model> (lead.forbid): name another with --lead-model` (or `lead.allow: ...`) | your own lists rule out the lead's model. Give one they allow with `--lead-model`, or change the list in your settings file |
| `faceplate is not on PATH, so these are your jobs as text. ...` from `stampede dashboard`, or `warn faceplate is not on PATH, so stampede dashboard prints your jobs as text: ...` from `stampede doctor` | the live board needs [Faceplate](https://github.com/vib-z/faceplate): `brew install vib-z/tap/faceplate`. No job needs it, and the list is complete without it. To stop the line, set `app = "text"` under `[dashboard]` in your settings file ([Dashboard](DASHBOARD.md#settings)) |
| `faceplate: no dashboard <name> (<its path>): No such file or directory` from `stampede dashboard`, exit 1 | the setting `dashboard.board` names a board Faceplate cannot find: `faceplate dash` with no name shows its library; fix the name, or set `board = ""` for the board in this checkout |
| a job's board shows `not confirmed` for its source, or asks y/N again | Faceplate asks once for each job board, and again when its command, the program's path or the folder changes, or when the lead adds a command ([Dashboard](DASHBOARD.md#the-board-for-each-job)). Open it in a terminal and press `y` |
| `faceplate did not start (<why>), so these are your jobs as text` from `stampede dashboard` | the `faceplate` on your PATH could not be run: run `faceplate --version` to see why, and reinstall it if that fails too |
| the dashboard's panels say `not confirmed`, or `refresh failed` with `'dashboard' is no stampede command` | open it in a terminal and press `y` at Faceplate's question, once. If it still fails, the `stampede` on your PATH is older than this checkout: run `stampede update` |
| `PROBLEM not on PATH: ...` from `stampede doctor` | run this checkout's `install.sh`, and put `~/.local/bin` first on PATH |
| `PROBLEM on PATH from another checkout: ...` from `stampede doctor`, `skip ...: something else is there; left as is`, or `stampede kept its existing path` from `install.sh` | an older copy, or a link into another checkout, is in the way. Run the installer's printed preview command to see the targets first. This checkout's `install.sh --replace` backs each one up and prints its `rollback.sh` ([Install](SETUP.md#install)). Put `~/.local/bin` first on PATH |
| `PROBLEM` from `stampede doctor` or `herdr-doctor` | the line names the broken part and its fix. Why some gaps are only a `warn`: [Health check](SETUP.md#health-check) |
| `PROBLEM herdr <version> is older than 0.9.4` or `herdr --version printed no version` | update Herdr, then restart its server yourself |
| `PROBLEM herdr server not running` (a `warn` while Herdr Core is usable) | start Herdr (run `herdr` in a terminal), then run `herdr-doctor` again |
| `PROBLEM Herdr Core not running` from `herdr-doctor --core` | start the core yourself (`hc server start`), then check again. The doctor and stampede never start one |
| `PROBLEM no usable backend` | no backend that is installed (the Herdr TUI, Herdr Core or Rex) can run a job: fix the lines above it for one of them |
| `PROBLEM` lines for stampede on PATH, linked skills or the relay's timers from `herdr-doctor --core` in a checkout that is not installed | expected until `install.sh` runs. The Core checks are the `ok hc`, `ok Herdr Core answers`, `ok claude` and `ok codex` lines |
| `warn hc <version> is older than 0.1.20` | `hc update`, then reopen each open Core job's terminals once (end each, then `bash <job>/reopen.sh`): terminals opened before the update keep the old behaviour |
| `warn <N> terminal(s) were opened before the Herdr Core bundle here was installed` (macOS) | those terminals keep their old holder (local network and microphone access, and later fixes). Reopen each once, a job's with its `reopen.sh` |
| `warn Herdr Core was started from inside an agent or a pane` | every new terminal inherits that environment. From a terminal outside Herdr, run `hc server restart --fresh` yourself (running programs keep running) |
| `refused: ... is outside ~/code` from `herdr-trust`, or `warn no ~/code (FLEET_TRUST_ROOT)` from `herdr-doctor` | `herdr-trust` trusts repos only under `FLEET_TRUST_ROOT`: move the repo, create the folder, or set the key |
| `PROBLEM ... not in the plugin checkout ...`, or `stampede: command not found` after a Herdr restart | the links point at an old plugin checkout, which Herdr deletes at its next start. Run the current checkout's installer ([Update](SETUP.md#update)) |
| `stampede` still works after `herdr plugin uninstall stampede` | Herdr keeps its checkout until its server next starts, and never removes the links: [Uninstall](SETUP.md#uninstall) |
| `refused: ... has local changes or untracked files`, `... is on <branch>, not main` or `... the update adds <path>, already in ...` from `stampede update` | commit, stash or move the files it names, or `git switch main`, then run it again |
| no update line, though a release is out | the check runs at most once a day and says nothing offline. Delete `~/.cache/stampede/latest-release` to check now, and make sure `STAMPEDE_NO_UPDATE_CHECK` is not `1` |
| `new` printed `stampede <latest> is out, this is <mine>` | the job started all the same; nothing to fix. Update when you choose, between jobs. It comes once per release; delete `~/.cache/stampede/noted-release` to see it again |

## Starting and running a job

A refusal from `new`'s checks makes nothing: fix what the line names, then run `new` again. A `BLOCKED`, `NOT READY` or `UNKNOWN` line means the job already exists: do what the line says, and never start a second lead.

| what you see | fix |
|---|---|
| `stampede new: the ask file <path> does not exist` | write what the job is for in that file, then run `new` again |
| `stampede <command>: job folder not found: <path>`, or `not a job folder, it has no lead or ask.md file: <path>` | pass the folder `stampede new` printed (`<jobs_root>/jobs/<date>-<owner>-<name>`, or `<repo>/.herdr-<name>` for an older job) |
| `<file>: helpers.maxx is not a setting (did you mean helpers.max?); skipped`, then `stampede new: fix it or remove the key: stampede config show` (exit 2) | a config file, the environment or a `--set` holds an unknown key, a value of the wrong type, a file that is not TOML, or a user-only key in a repo's `.stampede.toml`. Fix or remove what the line names, check with `stampede config show` (exit 0 when clean), then run `new` again |
| `stampede new: new runs the job on the Herdr TUI and needs a Herdr pane: ...` (exit 2) | run it inside Herdr, pass `--workspace <id>` or `--pane <id>`, or add `--core` to run the job on Herdr Core (for every job: `stampede config set backend core`) |
| `on Herdr Core (backend auto: not inside a Herdr pane), repo <path>` then `stampede new: Herdr Core did not answer ...` (or `is not installed`, or `needs --cwd`) | your `backend` setting chose Herdr Core, which is not running. Start it (`hc server start`), or pass `--cwd <repo>` outside a git repo. For the Herdr TUI, run `new` inside a Herdr pane or pass `--workspace` or `--pane` |
| `stampede new: ...; Herdr Core answers here, so this job can run on it: new --core ...` | start Herdr, or run the job on Core with `--core` |
| `stampede new: --fork forks a Claude chat, so it takes a Claude lead, not <kind>` (exit 2) | drop `--lead <kind>` (or unset `FLEET_LEAD_KIND`), or start it without `--fork` |
| `stampede new: Herdr does not start <kind>, so it cannot lead a job on the Herdr TUI; Herdr starts ...` (exit 2) | pick one Herdr lists, or update Herdr if it is newer than yours; nothing was made |
| `stampede new: stampede has no model flag for <kind>, so it cannot give the lead ...` (or `effort`) (exit 2) | drop `--lead-model` (or `--lead-effort`) and the setting it names, and put the CLI's own flag in `lead.<kind>.args` ([Configure](CONFIGURE.md#every-key-with-its-default)) |
| `stampede new: the lead of a --core --relay job runs on claude or codex, not <kind>: ...` (exit 2) | the earlier `--relay` path takes only those two: drop `--relay`, run the job on Rex or the Herdr TUI, or pick `--lead claude` or `--lead codex`; nothing was made |
| `stampede new: <program> is not on PATH` (exit 2), on Herdr Core or Rex | install that CLI, or put its folder on `PATH`, then run `new` again; nothing was made |
| `stampede start: brief ... is missing: ...` or `brief ... does not exist` | write the brief on the [hand-off template](../skills/herdr-fleet/references/brief.md), fill every missing or empty section, then start again |
| `stampede start: fleet-job starts claude, codex or cursor ...`, or `hermes runs only as a handed agent of a Herdr Core job ...` (or kimi) | in a Core job, run any other CLI as a program (`stampede start <job> <name> -- <cli> ...`), or start it by hand and record it with `herdr-reopen-snapshot` |
| `stampede start: <agent> is already running in pane <pane>`, `... not as the launch this job recorded`, or `pane <pane> is handed to <agent> of <job>` | tell that agent instead, or pick another pane. For a replacement the job did not start, read it with `herdr agent get <pane>`, then end it or use another name |
| `stampede start: pane ...'s shell is in ..., not ...` | `--yolo-in` needs the pane's shell in that worktree: use auto mode, or `cd` the pane first. |
| `stampede start: pane ... was opened in ... and its shell is in ..., not <room>: open a pane in the room ...` | with `--clean-room` on the TUI, the pane must be opened in the room, not `cd`'d there (its reopen record keeps the folder it was opened in): `herdr pane split --cwd <room>`, then start again in that pane |
| `stampede start: --report ... is outside the room: a room's report sits in the room ...` | give `--report` a file in the room (a relative path is one), or leave it out for `<room>/REPORT.md` |
| `stampede start: <dir> is inside the git work tree ...`, `... is inside the job folder` (or `the job's repo`), `.../CLAUDE.md would load into the agent ...` | pick a room outside every repo and the job, under no `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or `AGENTS.override.md`: a folder under `trust_root` that holds no repo works ([clean-room rules](CLI.md#clean-rooms)) |
| `stampede start: <dir> is not empty: ...` | give a new or empty folder; the same room started again with the same brief is allowed |
| `stampede start: the brief names a path inside the job's repo ...` (or `the job folder`) | write the facts the room needs into the brief instead of the path |
| `stampede tell: agent <name> is not in this job (it has: ...)` | use one of the names it lists, or `lead` |
| `BLOCKED_ON_CARD <agent>` from `stampede tell` or `stampede wait` | the agent waits at a question card in its pane and reads nothing else, so your message waits in line: answer the card there. In a `--front-door` job the lead's own cards become posts, so this is rare |
| `BLOCKED <agent>: clear the startup dialog` | read the screen (`herdr agent read <agent> --source visible --lines 30`), clear the dialog, then send the printed `stampede tell` line |
| `Claude asked about a new project MCP server: stampede pressed Esc, which leaves it off as "Continue without using this MCP server" does` | nothing to fix: stampede turned that project MCP server off for this folder. To use it, run `claude mcp reset-project-choices` in the folder, then start `claude` there yourself and choose to use it |
| `BLOCKED <lead>: <kind>` from `stampede wait` on a Core job | the lead waits at a dialog (a permission, a trust prompt). Show the owner the screen `wait` printed, clear it only as they say (`hc keys <address> <keys>`), then run `wait` again |
| the lead's pane shows Claude's sign-in or first-run screen, though `stampede new` printed `DELIVERED` | sign in to Claude Code once in a plain terminal (`claude`) before your first ask. Then finish the screen in the lead's pane and send `stampede tell <job> lead "Read <job>/briefs/<lead>.md"` |
| a lead does not react to a worker's report or your `tell` | the lines of any lead but Claude, and a Claude lead's lines its file hook missed, are typed only while it is idle or done with nothing typed in its prompt (for a lead stampede cannot read: once its screen stood still), whether you look at its pane or not. Send or clear a draft you left there, and see `<job>/hooks/deliver.log` (`GAVE UP` after 4 h, `CANNOT REACH HERDR`). `stampede _wake <job>` starts the deliverer again |
| `FAILED <agent> (cannot read the focused prompt; retry later)` | The last check of a focused Claude or Codex pane showed no prompt. No text or key went in. Wait for the prompt to redraw. The inbox tries again. |
| `herdr-send` says `FAILED <agent> (the text stayed in its prompt through 3 Enter; cleared it with ctrl+c, ...)` | the agent kept the text and every Enter was lost, so `herdr-send` cleared its prompt. Read its screen (`herdr agent read <agent> --source visible --lines 30`), then send again. The deliverer sends again by itself |
| a finished job's workspace stayed open with `finish.auto_close` on | `<job>/close.log` names why (`KEPT <ws>: ...`): a pane that is not the job's, an agent still working, uncommitted changes, a gate waiting on you, another open job, or a failed reopen record. Fix that, then close it yourself |
| `refused: a workspace labelled <label> is already open` from `reopen.sh`, with `none of this job's agents runs there` | a Herdr server restart brought the job's workspace back with plain shells. Close that workspace (your yes, as for any close), then run `reopen.sh` again |
| `REFUSED <agent>: ...; nothing started.` during reopen (exit 2) | Run `stampede config show` and change the active rule at the source it reports, such as your settings file or `FLEET_LEAD_ALLOW`. Then reopen again. If `stampede start` can start the named agent, you can keep the policy and use `stampede start <job> <agent> --brief <file> --model <m> --effort <e>` with allowed values. Include `--pane <id>` on the TUI and use `--kind` if you need to select the CLI. For a native lead, a native helper whose name is still queued or a finished native job, use the policy fix. See [Configure](CONFIGURE.md) |
| `reopen.sh: workspace <id> is open but not tagged for <bot>` (exit 5) | `herdr-events-owner` failed, so the bot would not hear that workspace: run the command it prints, then carry on |
| `SKIPPED <name> (<address>): it carries another job's key ...` from `stampede close` | another job's terminal runs under this job's: close it from its own job. This one stays open around it |

## Plans, reviews and gates

A gate is a step that needs your yes ([Safety](SAFETY.md)).

| what you see | fix |
|---|---|
| `stampede start: the owner asked to see this plan` | a `--review` job: approve the plan as it stands with `stampede approve <job> --by <who>`, adding `--item <n>` in a bot's or a `--front-door` job |
| `stampede approve: ... approve names the outbox item whose plan the owner said yes to: add --item <its number>` | a `--front-door` job or a bot's job: add `--item <n>`, the number of the post that sent you the plan (`# 002 post`, or the post event's `outbox`) |
| `stampede approve: outbox <n> sent no plan.md or fleet-plan.md`, `the plan changed since outbox <n>`, or `outbox <n> changed since it reached ...` | the lead posts `plan.md` (`stampede post <job> "PLAN READY" --file <job>/plan.md`) after any change, and only your yes to that new item is approved |
| `stampede approve: outbox <n> never reached the front door` or `never reached the bot <bot>: its post was not queued` | the front door has not run `stampede wait` since the lead posted the plan: run it, send the owner the file it names, and approve only their yes to that item. For a bot, the relay refused the post: fix the route (`herdr-doctor --relay`), and the lead posts again |
| `stampede merge: no review report <file>`, `... says Status: FINDINGS, not PASS` or `... names no Reviewed: <full sha>` | the reviewer writes `Status: PASS` and `Reviewed: <full sha>` in its report's first 10 lines. Fix any findings, review again, then merge |
| `stampede merge: the review report <file> has 2 Status: lines ...`, `line <n> ... comes before or inside its header` or `says Reviewed: <text>: it takes one full sha and nothing else` | the header is a title line, then one `Status:` line and one `Reviewed: <40-hex sha>` line, before any code block, quote, comment or indented line. The reviewer fixes it |
| `stampede merge: the review report passes <a>, not <b>`, or `... but the PR head is <b>: review the new commit` | merge only the reviewed commit: review the new head, then ask the gate at it |
| `stampede merge: the merge gate is on ...`, `gate <id> is not a merge gate for PR <n> ...`, `gate <id> has no recorded yes` or `... was approved for <a>, not <b>` | run the `stampede ask ... --kind merge` line it prints for this PR at this commit. Wait for your yes, then merge with `--gate <id>` |
| `stampede merge: PR <n> is merged, not open` (or closed) | nothing to merge: check the PR number |
| `stampede merge: gh pr merge failed: <gh's line>` (exit 1), or `<job>/merges.log cannot be written (...): nothing was merged` | fix what gh names (auth, a protected branch, a head that moved), or make `merges.log` writable. Then merge again |
| `stampede gate-ok: gate <id> changed after the yes`, or `stampede approve-gate: gate <id> changed while the owner was asked` | the gate's action, PR or route changed after you were asked: the lead asks again |
| `stampede gate-ok: gate ... was approved for <sha>, not <sha>` | a push came after the yes: ask the gate again at the new commit |
| `feedback alone gives no conditional go-ahead` | Feedback leaves the action on hold. Only the owner's explicit instruction on the [same gate](CLI.md#build-replies) can authorise action after checks. |
| `checks failed for gate` | Stop and report the failure. Check `gates/<id>.check`. A failed attempt cannot approve a later commit. |
| `stampede approve-gate: approve-gate needs --digest` | a bot built the command itself: run the gate event's `approve` line as given, which carries the digest |
| `stampede approve-gate: approve-gate runs only outside Herdr` | it is the starting bot's command, over plain ssh, never `hc exec`. On the Herdr TUI, type yes in a Claude lead's pane instead, except for a merge or a push to the default branch ([Safety](SAFETY.md)) |
| `stampede prepush: a push of <sha> to main needs the owner's yes. Ask it with the next line ...` | a job's agent pushed to the default branch. Run the `stampede ask ... --kind push_default_branch` line it prints, then push again once `gate-ok` prints `APPROVED`. Or push the work branch |
| `stampede-hook: stampede is not on PATH, so the push gate was not checked` (or `stampede prepush failed (exit <n>)`) | put stampede on PATH (`./install.sh`) or run `stampede update` |
| `stampede new: the push gate is not enforced by a hook in this repo, because it has its own (...)` | the repo has its own `pre-push` or `core.hooksPath`. A push to the default branch is the lead's to ask; `stampede merge` still holds the merge gate |
| `stampede new: --no-gate <name> is no gate` | use one of the names it lists: `merge`, `push_default_branch`, `deploy`, `publish`, `send`, `spend`, `close` |

## Herdr Core jobs

| what you see | fix |
|---|---|
| `QUEUED <name> (...)` from `stampede start` on a Core job, and the helper never starts | the cap was full, and nobody started the queue since. Run `stampede next <job>` (the lead runs it on each child's note) |
| `UNKNOWN <name>: ...; run stampede next once Herdr Core answers` from `stampede next` (exit 1) | Core stopped answering after a failed start, so the request stays queued. Once `hc ls` answers, run `stampede next <job>` again; it never starts a helper twice |
| a helper of a Core job cannot reach its parent after a reopen | the parent has a new address: the helper reads it with `hc get $HC_TERMINAL_ID` (its `parent`) and sends there |
| a Core job's lead is dead (a `dead` event from the watchdog, or no lead in `stampede tree <job>`) | `bash <job>/reopen.sh` (or `stampede reopen <job>`) starts it again with its session resumed, then its helpers under it |
| `NOT READY <lead>: its brief pointer was not typed (...)` from `new --core` or `reopen` | the lead's CLI takes no first prompt, and it was not ready in 30 s (it works, or Core shows it at a dialog or in error) or `hc send` of its pointer failed, so nothing was typed. It stays the job's lead: read it with `hc read <address>`, then run the `stampede tell <job> lead "Read ..."` line printed |
| `BLOCKED <lead>: its brief pointer did not go in (...)` from `new` or `start` on the Herdr TUI | a lead other than Claude gets its brief pointer typed only once it is idle with an empty prompt (for a CLI stampede cannot read: a still screen), and it was not within 30 s: it works, waits at a dialog or holds a draft. Nothing was typed. Clear that in its pane, then run the `stampede tell` line printed |
| `stampede tree <job>` shows `<address> (<address>) plain shell live ... left in <agent>'s place` | the agent's program was lost, and Core kept its terminal as a plain shell: it is not the agent. Reopen the job if the agent is gone; a whole-job `close` ends the shell too |
| `... runs on Herdr Core HC_SESSION=<a>, but HC_SESSION here is <b>` | unset `HC_SESSION` (or `HC_SOCKET`), or set it to the job's, and run the command again |
| from a `--core --relay` job: `BLOCKED <lead>: <kind>` or `NOT READY <lead>: ...`, `FAILED <lead> (...): nothing of <job> runs`, `terminals of an earlier job at this path still run`, `UNKNOWN <agent>: ... Nothing was taken back`, `stampede start: <agent> is already running at <address>`, `is being started by another caller (pid <n>)`, `Cursor reports no OSC 7501 status ...`, `Kimi reports its status on Herdr Core, but stampede has no turn hook ...`, `FAILED <agent> (Herdr Core cancelled the send ...)`, `(hc send: no answer in <N> s ...)`, `GONE <agent> ... (a shell is in its place at <address> ...)`, `its program was lost and Herdr Core put a shell in its place`, `NOT RUNNING <agent> (pane <pane>): ...`, `NOT BRIEFED <agent> (pane <pane>): ...`, `Herdr did not see <kind> start in pane <pane>`, `UNKNOWN <agent>: Herdr did not show it in pane <pane> ...`, `RELAY DOWN <reason>` | each line and its fix: [core-relay.md](../skills/herdr-fleet/references/core-relay.md). Never run `new` again for that folder |
| `NOT ACKNOWLEDGED <file>` from a `--relay` job's `reopen.sh` (exit 3) | the restarted lead has not read that file yet: once it is up, run the printed `echo` line |
| `stampede new: --front-door on Herdr Core is for a native job: drop --relay` (exit 2) | a `--relay` job has no front door: start it with `stampede new --core --front-door`; nothing was made |
| `stampede new: a <Kind> lead on Herdr Core gets its inbox typed into its terminal, and ...` (exit 2), or `HELD: a send to <lead> got no answer ...` in a `--relay` job's `<job>/hooks/deliver.log` | a lead other than Claude on Herdr Core needs Herdr Core 0.1.20 or later with `draft_wait` at 30 or more; or use `--lead claude`. A held line most often means text sits typed in its prompt: send or clear it. If you cleared it without sending, remove `<job>/hooks/deliver-held.json` |

## Rex jobs

| what you see | fix |
|---|---|
| `stampede new: no Rex CLI found: not on PATH, nor at ...` (exit 1) | Rex is not installed in any place stampede looks ([The Rex CLI](REX.md#the-rex-cli)): install it, or set `REX` in `~/.config/stampede/config` to the CLI's full path (in a Rex pane, `echo $REX_BIN_DIR/rex` prints it) |
| `stampede new: <path> not found: REX in <where> names no program; ...` (exit 1) | `REX` is set to something that is not there: fix it, or delete it so stampede looks on `PATH` and where Rex installs it |
| `stampede new: Rex is not running: open the Rex app (stampede never starts its server)` (exit 1) | open the Rex app, then run `new` again; nothing was made |
| `stampede new: the Rex server at <server> does not answer (<what rex said>); stampede never starts a server` (exit 1) | the server `--rex-server` or `REX_SERVER` names is down, or the address is wrong: what `rex` said in brackets names which. Nothing was made |
| `stampede new: the Rex server at <server> runs on another computer: ...` (exit 2) | its panes could not reach the job folder: run stampede on that computer ([A job on another computer](REX.md#a-job-on-another-computer)). Inside a Rex pane on your own computer, a stale `REX_SERVER` can name another one: unset it or pass `--rex-server` |
| `PROBLEM Rex <version> (API revision <n>) is older than 0.1.0-preview.25 (API revision 24): update Rex` | update the Rex app |
| `stampede new: new runs the job on the Herdr TUI and needs a Herdr pane: ...; inside Rex, add --rex` (exit 2) | inside a Rex pane, `new` with no flag still means the Herdr TUI: add `--rex`, or `stampede config set backend rex` |
| `stampede new: --rex runs the job on Rex, and --core is for another backend: drop one of them` (exit 2) | one backend per job: keep one flag |
| `BLOCKED <agent>: Rex shows it at a dialog ...` from `new` or `start` on Rex | the CLI waits at a dialog, such as its folder-trust question. Open the session in the Rex app and answer the dialog. Then run the `stampede tell` line it printed: always when it says `its CLI takes no first prompt, so its brief has not reached it`, else only if the agent then sits idle |
| `NO_STATUS <agent>: no status yet after 60s ...` from `new` or `start` on Rex | nothing reported a ready status, which is no proof of a dialog: the CLI may still be starting, or wait at a dialog that reports none, such as Codex's trust screen or sign-in. Look at the pane in the Rex app, answer a dialog if one shows, then run the `stampede tell` line it printed if it sits idle |
| `FAILED <agent> (the owner is focused on its pane)` from `tell` (exit 2) | you are looking at that pane, so nothing was typed. Switch to another tab, or tell it later |
| `FAILED <agent> (a draft is in its prompt, or a prompt stampede does not know: stampede never clears one)` | text sits in the worker's prompt: send or clear it yourself in Rex, then tell again |
| `FAILED <agent> (working: tell it after its turn)` or `(blocked at a dialog: the owner answers it in Rex)` | wait for its turn to end, or answer its dialog, then tell again |
| `FAILED <lead> (...)` in a Rex job's `<job>/hooks/deliver.log`, for a lead other than Claude | the deliverer could not type the lead's inbox yet, and tries again every 5 seconds. The reason says why: it works, or its screen is moving (wait); a draft sits in its prompt (send or clear it); `status error` (it keeps that after a failed turn: type in its pane, or fix what failed); a paste that did not show, or a program with no bracketed paste (nothing more is typed there until its screen changes). [Rex](REX.md#a-lead-other-than-claude) |
| `stampede ask: a Rex job started locally has no phone yet: ...` (exit 2) | the lead asks you in its own pane instead. For a merge or a push to the default branch, start the job with `--front-door` from a chat outside Rex |
| `approve-gate runs only outside Rex and Herdr ...`, or `in a job the bot <bot> relays, approve runs only from the bot outside Herdr and Rex ...` (exit 2) | run the line from a plain terminal outside Rex (a new Terminal window), or over ssh |
| `<command> is for a native job (new --core); <job> is a rex job`, or `reopen is not built for Rex jobs yet: ...` | not built for Rex: start a lost agent again with `stampede start` under a new name |
| `stampede start: <agent> has a Rex pane already (block:...): tell it; ...` (exit 2) | that name's pane is still there, even when its CLI waits at a dialog or has ended. Tell it, close that pane in Rex, or start the agent under a new name |
| the job's Rex session is still open after `finish` | `finish` leaves it for reading. Close it in the Rex app, or with the `rex ... kill <session>` line `finish` printed |
| `warn Rex watcher not installed: ...` or `PROBLEM Rex watcher not running: ...` from `doctor --rex` | load its launchd job ([watchdogs](../remote/watchdogs.md#the-rex-watcher)); on Linux set `REX` and run `install.sh` ([LINUX.md](LINUX.md#the-rex-watcher)); a job runs without it, but a bot hears only its agents' own hooks (a permission prompt, a `StopFailure`), nothing Rex reports |
| `PROBLEM Rex watcher <label> loaded but not running (no PID ...)`, `... running, but it wrote no heartbeat` or `... its heartbeat is <n>s old` | it ends at once, often because it finds no Rex CLI: run `install.sh` again, which saves the CLI it finds as `REX` in `~/.config/stampede/config` ([The Rex CLI](REX.md#the-rex-cli)); a `REX` already there that names no program it leaves as is, so correct or delete that line first; run the restart line the doctor printed (`launchctl kickstart`; on Linux `systemctl --user restart herdr-event-rex`), and read its log (`~/Library/Logs/herdr-event-rex.log`; on Linux `journalctl --user -u herdr-event-rex`) |
| `PROBLEM Rex job rex-<12 hex> not watched: its rex do ended ...` | that job's `rex do` keeps ending; the watcher starts it again 30 s after each end. Read its log for the error (`~/Library/Logs/herdr-event-rex.log`; on Linux `journalctl --user -u herdr-event-rex`). `warn ... not watched yet` just after `new` clears within 5 s |
| a bot heard nothing from a Rex job's pane that is stuck | the watcher posts only `blocked` and `dead`, for an open bot's job; check `stampede doctor --rex`, then the `rex` lines in the relay log (`job-skip` is a plain turn end, kept home on purpose; `held` means the bot recorded at `new` has no route here: its alert waits in `~/.herdr-events/dead/`) |
| a Rex job started locally or with `--front-door` sent no event | by design: its Rex events and its finish stay on this computer |
| `stampede new: this job is the bot <bot>'s (HERDR_EVENTS_OWNER): a bot relays its own jobs, so drop --front-door` (exit 2) | a bot's job takes no front door: drop `--front-door`, or unset `HERDR_EVENTS_OWNER` for a job of your own |

## The relay and bots

| what you see | fix |
|---|---|
| `POSTED <n> to the outbox only ...: no bot or front door hears it` | a local job's post is in `<job>/outbox`, and nobody is told. A bot sets `HERDR_EVENTS_OWNER=<bot>` when it runs `new`, and a chat outside Herdr starts the job with `--front-door` |
| a bot gets no events | `herdr-doctor --relay` names the broken part ([remote/events.md](../remote/events.md)) |
| `stampede ask: the relay did not queue this for <bot>` | a job that bot started asks it by its own route only. Add `~/.config/herdr-events/routes/<bot>` with a `URL=` (the same webhook as `default` is fine), and check with `herdr-doctor --relay`. Meanwhile, answer in the lead's pane |
| `UNDELIVERED gate <id> for <bot> held: route <bot> has no URL` in `inbox.log` (or `UNDELIVERED post outbox <NNN> ...`) | put the `URL=` back in `~/.config/herdr-events/routes/<bot>`, and the flusher sends it within 2 minutes. Do not post a held post again. After 24 h it moves to `dead/`: ask or post again |
| `lock-not-taken` in the relay log | another relay held the de-dupe lock past 5 s, or there is no `lockf` (macOS) or `flock` (Linux, util-linux). The event still went out |
| relay `PROBLEM` lines on a Mac without a bot | a routes folder, a relay launch agent or a relay hook is left over. Finish its setup ([remote/events.md](../remote/events.md)), or remove what you no longer use |
| `PROBLEM event loop not running` or `systemd ... not enabled` from `herdr-doctor --relay` | on Linux, re-run `install.sh`; on macOS, load the launchd jobs in [watchdogs](../remote/watchdogs.md) |
| on Linux the systemd timers stop when you log out, or the flock loop is gone after a reboot | on a computer nobody logs in to, run `loginctl enable-linger $USER` once. After a reboot, run `install.sh` again for the flock loop ([watchdogs](../remote/watchdogs.md)) |

## More help

- Every known failure with its fix: [failure-modes.md](../skills/herdr-fleet/references/failure-modes.md) (at a start) and [failure-modes-run.md](../skills/herdr-fleet/references/failure-modes-run.md) (while running, in git, at close).
- The error format, with examples: [docs/CLI.md](CLI.md#errors).
- Startup dialogs: [unattended-setup.md](../skills/herdr-fleet/references/unattended-setup.md).

## FAQ
- *Do I need stampede for this?* Only for a big job. A job is big when it is hours long, uses more than one agent family, does anything that leaves your computer (merge, push, send, spend, publish, deploy), or must survive a restart.
  A small job runs as one agent session with its built-in subagents (helpers the agent starts inside itself). It still runs inside Herdr, in a single tagged pane of its own, so its finish arrives as an event.
  That also answers "why not subagents": for small jobs, use them. The rule: [Size the job first](../skills/herdr-fleet/SKILL.md#size-the-job-first-small-or-big).
- *Do I need pstack?* No. It is recommended for coding jobs, and a job runs without it. What it changes, and how to switch it off: [the guide](GUIDE.md#works-well-with).
- *Why two names?* `stampede` is the public name of `fleet-job`, its first name. Both names run the same command.
- *Can Codex, Cursor or another agent lead?* Yes. Claude and Codex are the recommended leads: `stampede new --lead codex`. Any other agent can lead too: on the Herdr TUI one Herdr starts (`--lead cursor`, `--lead hermes` and so on), on Herdr Core and Rex one whose CLI is on `PATH`. Only the earlier `--core --relay` path takes Claude or Codex alone ([Pick the lead](GUIDE.md#use-one-job-start-to-finish)).
- *Can workers run on Gemini, Kimi or the other agents Herdr knows?* In a Core job, any CLI runs as a program (`stampede start <job> <name> -- <cli> ...`). In a `--core --relay` job, Hermes and Kimi are handed to Herdr TUI panes. As first-class kinds, not yet ([roadmap](STATUS.md)).
- *Can a job run without the Herdr TUI?* Yes, on Herdr Core ([Herdr Core](CORE.md)).
