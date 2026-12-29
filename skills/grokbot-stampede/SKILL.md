---
name: grokbot-stampede
description: Use when Grok Bot or another bot starts stampede jobs over SSH on the Herdr TUI, Herdr Core or Rex. Check health, start the lead and relay events.
---

# grokbot-stampede

Start and relay jobs over SSH. Use the Herdr TUI by default. For Herdr Core or Rex, use the requested backend.
Follow [fleet](../fleet/SKILL.md) for that backend.
Every `stampede` command and its output: [docs/CLI.md](../../docs/CLI.md). An event's line may say `fleet-job`: the same command.

## Steps

1. **Connect.** Every call: `ssh -o BatchMode=yes -o ConnectTimeout=10 <host> '<command>'`. Not found: prefix `export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH;`. ssh fails: bring Tailscale up, retry once, then tell the owner.
2. **Health check:** `stampede doctor --tui` (a Core job: `--core`; Rex: `--rex`), read only.
   - Exit 0: go on; report each `warn`, fix only your own (a stale tag or worktree).
   - Exit 1: stop and tell the owner the `PROBLEM` lines. A `PROBLEM herdr`: never start the server.
   - `event relay not installed`: run `herdr-doctor --relay`, same backend flag; stop on its `PROBLEM` lines.
3. **Size the job** by fleet's sizing rule. Small on the TUI: one tagged pane of your own, `herdr-send` to a [brief](../fleet/references/brief.md); never a bare agent CLI over SSH or `nohup`.
4. **Workspace and tag** (a TUI job):
   - Make your own: `herdr workspace create --cwd <repo> --label bot-<task> --no-focus`, and keep its literal ids.
   - Tag it before any agent starts: `herdr-events-owner <workspace id> <bot slug>`. Untagged, your bot hears none of its events.
   - Ids, the first tab, a project workspace: [workspace.md](references/workspace.md).
5. **Start the lead.** Copy the owner's words in `ask.md`: `ssh -o BatchMode=yes <host> 'cat > /tmp/ask-<task>.md' < ask.md`. Then on the machine:

```bash
herdr-trust <repo>   # a repo under the trust root
stampede new --file /tmp/ask-<task>.md --pane <root pane id>   # or --workspace <id>
HERDR_EVENTS_OWNER=<bot slug> stampede new --core --file /tmp/ask-<task>.md --cwd <repo>
HERDR_EVENTS_OWNER=<bot slug> stampede new --rex --file /tmp/ask-<task>.md --cwd <repo>
```

   - Pass `--post-deploy-full-suite` or `--no-post-deploy-full-suite` on request. Relay changes to the lead. Never ask which tests to run.
   - Use `--dashboard` only on request.
   - `--lead <kind>` when the owner asks for one; `--review` to show the plan first ([share-plan](../share-plan/SKILL.md)). Never `--front-door`: a bot relays its own jobs.
   - Use panes on Herdr TUI and Rex, child terminals on Core. No hidden subagents.
   - It prints `<lead> <job dir>`: tell the owner its name and any [update note](../../remote/README.md#update-note). Read the screen once: `herdr agent read <lead> --source visible --lines 30` (Core, Rex: [relay.md](references/relay.md)); a dialog: [workspace.md](references/workspace.md).
6. **End your turn.** Only an event wakes you; hooks wake the lead.
7. **On an event,** read once, act, end your turn. A TUI job: first read the new lines of `<job dir>/inbox.log` once.

| event (`source` `state`) | do |
|---|---|
| `stampede question` | ask the owner in chat, then run its `answer` with their words |
| `stampede gate` | show the exact action, PR, commit and target. For a build show the supplied question with results. Ask yes or no. Route feedback [on the same gate](references/relay.md#build-replies). For yes use `approve` over plain ssh, for no use `deny` |
| `stampede post` | show the owner its text and files; their yes to its plan: [relay.md](references/relay.md) |
| `stampede done` | report its `summary`, then ask the close question (below) |
| `herdr`, `claude`, `herdr-watchdog`: blocked, a permission prompt, `StopFailure`, `stale`, `dead` | read that pane once, tell the owner |
| `hc` or `rex`: blocked, error, stale, dead | read it once as [relay.md](references/relay.md) says, never type into it; answer with `stampede tell <job dir> lead "..."` |
| a turn end, no open job | read the pane once and finish |

## Hard rules

- Target only `<host>`, the owner's own machine; a work machine only when the owner asks in chat for that job.
- Run herdr over SSH: never `herdr --remote` or `--machine` from the box, never start or stop `herdr server` or the TUI, never set `HERDR_ENV`.
- Never poll a job (no `herdr agent wait` for a result, sleep loops, repeated reads or watchers). Fine: `agent start`, `herdr-send`, `herdr agent wait <name> --until idle --timeout 30000` after clearing a dialog.
- On the TUI, prompt only with `herdr-send <name or pane> "<text>"` or `herdr agent prompt`, never `pane send-text` and Enter. Go on only on `SUBMITTED`; on `FAILED` read the screen first ([send.md](../../remote/grokbot/send.md)). Never `ctrl+c` an idle Codex: it quits.
- Touch only the workspaces, tabs and panes you created; never the owner's project workspaces.
- Questions for the owner go to them in chat, never into a pane.
- Only the owner can open [gates](../fleet/references/gates.md). Never type a yes into a pane or change the supplied commit. Only an explicit conditional reply can cover a tested update.
- Never read, copy or print credentials or env files, on either machine.
- Login, payment, an account switch, trust for a folder outside the trust root, or anything unfamiliar: stop and ask the owner.
- Nothing closes when the job ends: refresh the reopen record and end with "Close workspace <label>? Reopen with <job dir>/reopen.sh." No answer is a no.
- Moshi is read-only for a bot: report a dead pairing, never re-pair. Never delete receipts or invoices.

## Read when

- The workspace, dialogs, trust, the reopen record, closing, Herdr's docs: [references/workspace.md](references/workspace.md).
- What reaches your bot and when, installing the relay scripts: [references/relay.md](references/relay.md).
- Every event field: [remote/events.md](../../remote/events.md). The one-time setup: [remote/grokbot/](../../remote/grokbot/README.md).
