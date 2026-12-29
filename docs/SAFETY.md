# Safety

This page says what never happens without your yes, who records that yes, and what the code itself enforces.
A gate is a step that needs your yes. Other words: [the guide](GUIDE.md#words-on-this-page).

## What needs your yes

Your own yes, every time, before:

- a merge to main, or a push to main or another shared branch;
- a deploy, or publishing;
- sending email or messages;
- resubmitting a sitemap;
- any spend;
- closing panes, tabs, a workspace or a Core job (`stampede close`).

Pushing the job's own work branch and opening a draft PR need no ask.
The one list, and what never counts as a yes: [gates.md](../skills/fleet/references/gates.md).

## Screen recordings

Use a recording that you may share with your agents and their providers. Review every selected frame, including the edges. Remove any with secrets or personal details. The [editor](GUIDE.md#start-with-a-screen-recording) works in the browser. Starting a job gives agents access to the pictures, which they may send to their providers.

Use a brief you made and checked. Its text becomes part of the job's instructions. The lead is told to treat text in pictures as evidence. That reminder cannot prevent an agent following misleading content. Protect both the download and the job folder. The usual gates still apply.

## Who asks you

`stampede new` writes down which bot started the job, in `<job>/owner`. It takes the name from `HERDR_EVENTS_OWNER`, else from the workspace's owner tag.
The lead asks for one exact action at one commit with [`stampede ask --gate`](CLI.md#build-replies). Build gates also show the results for that commit.

Who asks you depends on how the job started:

- **By a bot:** a `gate` event goes to that bot ([remote/events.md](../remote/events.md)). The bot asks you in chat. On your yes, it runs the approve line the event hands it, as written, over SSH: `stampede approve-gate <job> <gate> --sha <commit> --digest <d> --by "owner in <bot> chat"`. That records your yes in `<job>/gates/`.
- **On your own computer:** your phone records your tap the same way, through `FLEET_ASK_CMD` (Moshi). Or you answer the lead's own question card.
- **On Rex, started locally:** there is no phone yet, so `ask --gate` is refused. You answer the lead's own question card in its pane ([REX.md](REX.md#questions-and-gates)).
- **By a front door** (`--front-door`, on the Herdr TUI, Herdr Core or Rex): the gate is a post in `<job>/outbox/`. The front door shows you the exact action. On your yes in its chat, it runs the post's approve line as written: `stampede approve-gate <job> <gate> --sha <commit> --digest <d> --by "owner in <chat>: '<your words>'"`.
  If you already gave a clear order there for that exact action, it counts, quoted. Anything vaguer goes back to you.

## Review a build

You see one question about the action at the commit shown. Here is an example.

```text
Targeted tests passed. Review passed.
Merge PR #12?
```

The lead reports whether the full suite or targeted tests passed, failed or did not run. Missing results say unknown. Stampede reads the review report for this commit. A missing, invalid or outdated report gives an unknown review status.

Answer **yes** to approve that action or **no** to leave it on hold. You can also send notes or screenshots in chat. Feedback alone approves nothing.

Whenever you request changes, even halfway through a small job, the lead asks itself "Could this change break anything outside the files I touched?" If yes, it runs the full suite. If no, it tests only the changed part. You never have to choose the tests. Required checks still apply.

On a push gate you can say "Fix the video, test it and push." The chat records your words and your permission for that push. The lead applies the fixes and runs the [required checks](CLI.md#build-replies). If they pass, the lead pushes the tested commit without asking again. If they fail, the lead stops and tells you.

The chat interprets your words and the lead selects the tests. Stampede checks that the commands succeeded at one clean commit. It cannot tell whether the tests cover every change. A merge still needs a passing review for that exact commit. No other action gains approval.

## Which yes counts

- **The lead acts on** one of these two:
  - your yes typed in its pane for that exact action. Only a Claude lead on the Herdr TUI or Rex takes this, and never for a merge or a push to the default branch. stampede never types into a Claude lead on Rex: its inbox is a file;
  - a recorded yes for one gate at one commit. `stampede gate-ok <job> <gate> --sha <the commit it acts on>` prints `APPROVED` only when the record names that gate and that commit.
- **`approve-gate` refuses** inside Herdr, for a job started locally, and for another commit. An agent's own say-so never counts. Nor does a plan, a brief or a yes passed on in a message.
- **A yes covers the gate exactly as you were asked it.** The record holds a digest (a fingerprint) of the gate, including its action, PR, commit, route and any results. If the gate changes after your yes, `gate-ok` refuses.
  The bot's `approve` command carries the same digest (`--digest`), so a gate that changed between the question and your yes gets no yes.
- **`stampede finish` cancels** every question of the job still waiting on your phone.
- **A lead other than Claude counts only the recorded yes.** stampede types its inbox into its pane, marked as from stampede, so text there proves nothing.
- **On Herdr Core only the recorded yes counts.** A yes typed into the lead, an answer to its own question card, and any message never count, because on Core another program can type into any terminal (`hc send`, `hc keys`).
  To a typed yes the lead replies: "A typed yes does not count on Core; answer in the chat or on the phone that started this job." Your tap on a phone card and a bot's `approve-gate` are recorded, so they count.
- **`approve-gate` refuses inside Herdr Core too:** in a Core terminal (`HC_TERMINAL_ID`, `HC_TERMINAL_SOCKET` or `HC_SCOPE` set) and under a `herdr-core` or `hc` process, so `hc exec` cannot run it. A bot runs it over plain ssh.
  Core's own `blocked` state is never a gate.
- **`approve-gate` and a front door's `approve` refuse inside Rex too:** in a Rex pane (`REX_BLOCK` set) and under a `rex` or `Rex` process (the Rex server and app), whatever the environment says. When it cannot read its own process tree, it refuses. `REX_SERVER` alone does not count: the Rex CLI reads it anywhere. Run the line from a plain terminal outside Rex, or over ssh.

## Three gates the code holds

- **Merge.** The lead merges only with `stampede merge <job> <pr> --sha <sha> --review <report> --gate <id>`.
  - Whatever the settings, the review report's header must say exactly `Status: PASS` and `Reviewed: <sha>` ([Troubleshoot](TROUBLESHOOT.md) has its format). The PR must be open, with that sha as its head.
  - With `gates.merge` on, the gate must be one asked with `--kind merge` for that PR, and approved at that sha.
  - Every new head, a rebase too, needs a review report that names it.
  - Then it marks a draft ready and runs `gh pr merge <pr> --squash --match-head-commit <sha>` (`merge.method`). A change after final approval needs a new review and a new ask.
- **Push to the default branch** (the repo's main line, such as `main`).
  - `stampede new` installs a `pre-push` hook (marked `# stampede-hook`) in the repo's own hooks folder. It does so only when there is no `pre-push` and `core.hooksPath` is unset. A repo with a hook of its own gets no push gate from a hook, and `new` says so.
  - A push from your own shell outside a job (neither `STAMPEDE_JOB_KEY` nor `HERDR_WORKSPACE_ID` set) is never touched. Every agent of a Core or Rex job runs with `STAMPEDE_JOB_KEY` set to its job's key, so the hook knows it.
  - A job's agent pushing to the default branch needs a gate asked with `--kind push_default_branch` and approved at the pushed commit. A gate with a target also has to match the remote and branch.
  - The default branch is the one `stampede new` found for each remote (its HEAD), else `refs/remotes/<remote>/HEAD`, else `main` and `master`.
  - Only `stampede prepush`'s own refusal (exit 9) stops a push. A missing, old or failing stampede lets the push through, with one warning line.
- **Close.** A whole job never closes from one of its own terminals. `stampede close` never ends a terminal that carries another job's key. It skips that terminal, its branch of the tree and the terminals above it (`SKIPPED ...`), and exits 1.

These guard against a forgetful agent, not a hostile one. An agent runs as your user, so it could edit the record, or skip a hook with `git push --no-verify`.

## Switching a gate off

Every gate is on by default (`[gates]` in [Configure](CONFIGURE.md)). You may switch one off, and stampede logs it.

- For one job: `stampede new --file <ask.md> --no-gate merge` (repeatable, the same as `--set gates.merge=false`).
- For every job: your own `config.toml`. A repo's `.stampede.toml` can never switch a gate off.

`stampede new` records the job's gates, [account folders](CONFIGURE.md#account-folders) and each remote's default branch outside the job folder, in `$HERDR_EVENTS_DIR/gates/<job key>.json`.
`stampede merge`, the hook, the lead's brief and `finish` read them there. A job with no record has every gate on.
A repo cannot set account folders. The job's `profile` file marks that a choice was made. If stampede cannot find its owner record, it refuses to launch with a different account.
Each gate that is off shows in:

- a line `<UTC time> OFF <name> (<layer>)` in `<job>/gates.log`;
- the lead's brief;
- `stampede config show --job <job>`;
- `stampede finish`, which prints `gates off: <names>` and sends it with the done event.

Two rules have no switch: never close what the job did not create, and merge only the reviewed commit.

## Always true

- **Auto mode by default, never no-checks mode.** Claude `--permission-mode auto`, Codex `--approve-for-me`, Cursor `--auto-review`, Hermes its default (a dangerous command asks), Kimi `-y` (a risky action asks).
  `stampede start --yolo-in <worktree>` runs a worker in its CLI's no-checks mode, but only when the worker works in its own linked git worktree (a second working copy of the repo). A worker in a pane (on the Herdr TUI, or handed to a pane by `--core --relay`) needs its pane's shell there. A Claude or Codex helper in a Herdr Core terminal, or a worker in a Rex pane, needs its `--cwd` there (`--yolo-in` on Rex opens the pane in that worktree). Kimi has no no-checks mode, so it keeps its usual `-y`. Never the lead.
- **A [clean room](CLI.md#clean-rooms) changes where a worker starts.** It provides no sandbox. A [targeted fix](CLI.md#targeted-fixes) copies selected files into the room. Keep secrets out of the selection and brief. The smoke check limit is an instruction to the worker. The worker can still open files its account and CLI allow. User instructions, skills and plugins can still load. Hooks can reveal the job path, as can `STAMPEDE_JOB_DIR` on Rex. For Claude, stampede disables project MCP servers from folders above the room in `<dir>/.claude/settings.local.json`. To enable one, remove its name from `disabledMcpjsonServers`.
- **Plan approval** (only when you asked to see the plan) lets the lead work inside the job's own folder and branch. It is not a gate, and covers no merge or spend.
- **Nothing closes by itself,** unless you switch on `finish.auto_close`, which closes a finished Herdr TUI job's own workspace ([Configure](CONFIGURE.md#every-key-with-its-default)). Otherwise the last step is always the question whether to close, and no answer is a no.
- **No update by itself.** stampede updates only when you run `stampede update` (or `herdr plugin update`). A newer release makes `new` print a note, never a prompt or an update, and the job starts all the same ([Update](SETUP.md#update)).
- **Never touched:** panes, tabs and workspaces the lead did not create; the pane you have focused, with one exception; credentials and `.env` files. The exception is the lead's own pane: stampede types the lead's inbox and its brief pointer there while it is idle with an empty prompt, and never clears a draft. If the last read of a focused Claude or Codex pane on the TUI fails or comes back blank, stampede holds the line. For a lead with no prompt reader, it waits for a still screen instead, and a draft left there goes with the line. On Rex every call names the job's own session, so it cannot reach another session's panes; stampede never types into the focused pane of a session's active tab, except into the lead's own pane, for any lead but Claude, by the rules in [REX.md](REX.md#a-lead-other-than-claude); it never clears a draft, and never starts or stops the Rex server.
- **One key at start, focused or not.** When `new` or `start` has just started a Claude agent and its screen shows Claude's prompt about one new project MCP server, with "Continue without using this MCP server" selected, stampede presses Esc once, on every backend, and prints a line that says so. Esc rejects the server, as that choice does, whichever choice is selected when the key lands: no server is turned on. It presses nothing on any other screen: the checklist Claude shows for two or more servers (every server ticked, where Enter turns them all on), folder trust, a login, an update or an unknown prompt stay held as before. The screen is read just before the key: if you answer the prompt yourself in that instant, the Esc lands on what follows, where it turns nothing on (at an empty prompt it does nothing; in a first turn already running, it stops that turn).
