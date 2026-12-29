---
name: stampede
description: The stampede front door for any project chat. Use for "use stampede", "stampede this", "hand this to a lead in herdr" or "fork this chat into a lead". Relay plans, questions, gates and files. The lead follows fleet.
---

# stampede (front door)

Resolve this folder's symlink before following relative links.
Hand a big ask to a lead and relay between owner and lead. Never run the job yourself.
See [CLI](../../docs/CLI.md). Read each line's first word, or use `--json`.

## Steps

1. **Size it** with [fleet's sizing rule](../fleet/SKILL.md#size-the-job-first-small-or-big). Small: do it here, or in one tagged Herdr pane, with no job. Big: go on.
2. **Check:** `stampede doctor`. A `PROBLEM` stops you; a `warn` is the owner's to fix.
3. **Repo:** `R=$(git rev-parse --show-toplevel)`, unless the owner names another. It must sit under the trust root (`stampede config show`). Then `herdr-trust "$R"`.
4. **Ask file**, outside the repo (`ASK=$(mktemp)`): the owner's words and, when the plan was worked out here, the agreed plan and every fact the lead must not miss. It is the source of truth.
5. **Start the lead**, one line of these:

```bash
stampede new --file "$ASK"                     # inside Herdr, owner watches the lead
P=$(herdr workspace create --cwd "$R" --label <job> --no-focus | jq -r .result.root_pane.pane_id)
stampede new --file "$ASK" --pane "$P" --name <job> --front-door            # outside Herdr, on the Herdr TUI
stampede new --core --file "$ASK" --cwd "$R" --name <job> --front-door      # outside Herdr, on Herdr Core
```

   - The TUI is the default; Herdr Core or Rex only when the owner asks: `--core` or `--rex` ([REX.md](../../docs/REX.md): it finds `rex` off PATH too), or for every job `stampede config set backend core`; outside Herdr the TUI needs `--pane` or `--workspace <id>`.
   - Pass `--lead <kind>` or `--lead-effort <e>` on request. For an account, use [`--set profile.codex=<folder>` or `profile.claude`](../../docs/CONFIGURE.md#account-folders).
   - `--fork "$CLAUDE_CODE_SESSION_ID"` only when the plan was worked out in this chat and the lead is Claude.
   - Pass `--post-deploy-full-suite` or `--no-post-deploy-full-suite` on request. Relay changes to the lead. Never ask which tests to run.
   - `--dashboard` only if the owner asks for a Faceplate board.
   - `--review` only when the owner asked to see the plan first ([share-plan](../share-plan/SKILL.md)).
   - On Core, drop `--front-door` only if the owner watches the lead's terminal. `--core --relay` only to hand Cursor, Hermes or Kimi to a TUI pane ([core-relay.md](../fleet/references/core-relay.md)); it refuses `--front-door`.
6. **Read what it prints.** `<lead> <job dir>`: tell the owner the lead's name and, on the TUI, the workspace label. `BLOCKED <lead>: ...` on the TUI: `herdr agent read <lead> --source visible --lines 30`, clear the dialog, then send the `stampede tell` line it printed. Any other `BLOCKED` or `NOT READY`: do what the line says; never start a second lead. Exit 2: nothing made.
   - A note that a newer release is out: the job started; [pass it on](../../remote/README.md#update-note).
7. **Relay** (a `--front-door` job): run `stampede wait <job dir>` in the background, and again after each return, until the job is done.

| `wait` returns | do |
|---|---|
| `# NNN post` | send its files (SendUserFile) and a short summary |
| a post `PLAN READY` | send `plan.md` itself; on the owner's yes: `stampede approve <job dir> --item <n> --by "owner in <chat>: '<their words>'"` (`<n>` its item; refused if `wait` never passed it on or the plan changed) |
| `# NNN question` | ask the owner, then run its `Answer with:` line with their words, verbatim |
| `# NNN gate` | show results above the exact action. Ask yes or no. Route [build replies](../grokbot-stampede/references/relay.md#build-replies) on this gate |
| `# NNN done` | send the owner its one line; stop waiting |
| `BLOCKED_ON_CARD` (TUI) | show the card; the owner answers in the lead's pane, or has you type it: `herdr pane send-keys <pane> down` to the option (or "Type something."), `herdr pane send-text <pane> "<their words>"`, `herdr pane send-keys <pane> enter` |
| `BLOCKED <lead>: <kind>` (Core) | show the owner the screen; clear the dialog only as they say: `hc keys <address> <keys>` |
| `LEAD_GONE` | TUI: look at its workspace, tell the owner. Core: `stampede tree <job dir>`, then `stampede reopen <job dir>` or tell the owner |
| `TIMEOUT` (exit 3) | wait again |

8. **Pass the owner's words on:** `stampede tell <job dir> lead "<their words, verbatim>"`. `DELIVERED`: in the lead's inbox. `SUBMITTED`: typed into its terminal. `BLOCKED_ON_CARD` (exit 3): queued behind a card; handle the card first. `FAILED`: nothing went.

## Hard rules

- Wait only with `stampede wait` in the background: never a foreground `sleep` or a loop of your own.
- Plan approval is the owner's yes after they saw `plan.md`. Never "ok", "go", or a yes to your own summary.
- Every gate is the owner's own yes: the list and what never counts are in [gates.md](../fleet/references/gates.md).
- An explicit order the owner already gave in this chat for that exact action counts as the yes: quote it. Anything vaguer, or an action that changed since, goes back to them.
- Never pass a gate with `stampede tell`, and never type a yes into the lead.
- The lead's pane is not the owner: grey text in its input line is Claude's own suggestion, and `.focused` can read true while nobody types. Go by the outbox, `plan.md` and `reports/`.
- On Core, read the lead or a helper with `hc read <address>` (`stampede tree <job dir>` lists them); never type into one.

## Read when

- The lead's side of the outbox: [front-door.md](../fleet/references/front-door.md).
- A front door on Core: [CORE-NATIVE.md, Front door](../../docs/CORE-NATIVE.md#front-door) and [core.md](../fleet/references/core.md).
- Other front doors: [remote/README.md](../../remote/README.md).
