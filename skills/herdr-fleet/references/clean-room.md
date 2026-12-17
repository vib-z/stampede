# Clean rooms: a rethink run

A clean room is a worker started in an empty folder outside every repo, with only its brief: no job folder, no project files, no project instructions.
Two or three rooms, on different models, each rethink the same thing from scratch. The owner picks one direction, and the pick goes back to the project's lead.

## When to use it

- The owner wants something rethought from scratch: a site, a page, a product, a feature, a flow, an API, pricing.
- The ask says "rethink", "fresh eyes", "from first principles", or "what would this be if we started today".
- Not for a fix, a small change, or work where the project's constraints are the point. Those are ordinary workers.

## The brief

One brief, the same for every room. It holds the essential facts only:

- what the thing is, in a few sentences;
- who it is for, and what they need from it;
- what it must do;
- the hard limits: budget, deadline, law, platform, anything that is not up for debate.

Never put in it a repo path, a file name, the current structure, a screenshot of today's version, or the team's opinions. They anchor the room on what exists. `stampede start` refuses a brief that names a path inside the job's repo or the job folder.

It still has the seven sections of [brief.md](brief.md), filled for a room:

- **Inputs:** the facts above, and any public link the owner is happy to share. No path into the project.
- **Done when:** a written direction and a rough prototype or spec, in this folder.
- **Report back:** `REPORT.md` in this folder, `Status: DONE` in its first 10 lines, then the direction in under 60 lines, and where the prototype or spec is.
- **If blocked:** write the question to `QUESTIONS.md` in this folder and end your turn.
- **Constraints:** work only in this folder; do not look for an existing version of the thing.

Write it once in `<job>/briefs/rethink.md`. Each room gets its own copy as `BRIEF.md`.

## The rooms

- **Two or three.** One gives no choice; four is more than the owner will read.
- **Different models.** For example one Claude, one Codex, a third on another model of either.
- **Named by letter:** `rethink-a`, `rethink-b`, `rethink-c`. The side-by-side then does not show which model made which. Keep the model of each in `plan.md`, not in the names.
- **One folder each,** empty, outside every repo and the job folder, under no `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or `AGENTS.override.md`. stampede checks this and refuses a folder that fails, before it makes anything.
- **Under a trusted folder.** Put the rooms under the folder both CLIs already trust, the setting `trust_root` (default `~/code`), for example `~/code/rooms/<topic>/a`. On Rex and Herdr Core nobody can clear a trust dialog, so a room outside it may never start.

`rethink` is no built-in role, so a room takes `roles.default` unless you name its kind and model on the start line: name them.

## Start them

On Rex or a native Herdr Core job, stampede makes the folder and opens the agent there:

```bash
stampede start <job> rethink-a --kind claude --model <model> --brief <job>/briefs/rethink.md --clean-room ~/code/rooms/<topic>/a
stampede start <job> rethink-b --kind codex --model <model> --brief <job>/briefs/rethink.md --clean-room ~/code/rooms/<topic>/b
```

On the Herdr TUI, make the folder and open a pane whose shell already sits in it, then start the agent in that pane:

```bash
mkdir -p ~/code/rooms/<topic>/a
P=$(herdr pane split --pane "$LAST" --direction right --cwd ~/code/rooms/<topic>/a --no-focus | jq -r .result.pane.pane_id)
stampede start <job> rethink-a --kind claude --model <model> --brief <job>/briefs/rethink.md --clean-room ~/code/rooms/<topic>/a --pane "$P"
```

A `--core --relay` job takes no clean room. Only Claude and Codex run in one, never the lead, and never with `--cwd`, `--yolo-in` or a program after `--`.

What each start does:

- copies the brief into the room as `BRIEF.md`; the agent's first prompt names that copy;
- gives the agent no `--add-dir <job>`: it never gets the job folder;
- makes `REPORT.md` in the room its report, unless you pass `--report`;
- records the room in `<job>/rooms.json`;
- for a Claude room, turns off every project MCP server of the folders above the room, in `<room>/.claude/settings.local.json` (`disabledMcpjsonServers`), so Claude never stops at its prompt about one. To turn one on, delete its name from that file.

Starting the same room again with the same brief is allowed: its `BRIEF.md` already matches. You may also pass the room's own `BRIEF.md` as `--brief`. Started without `--clean-room`, that name is an ordinary worker again.

## What each room writes

In its own folder:

- `REPORT.md`: the direction, in plain words, with `Status: DONE` in its first 10 lines;
- a rough prototype (a page, a sketch, a small app) or a spec, whichever the brief asked for;
- `QUESTIONS.md`, if it got stuck.

A Claude room that tries to stop without a done report is sent back once to write it, or to put its question in `QUESTIONS.md`. You hear `REPORT <room>/REPORT.md` when a Claude room is done, and `TURN <agent> ...` when it stopped with a question or a Codex room ended a turn: read its `QUESTIONS.md` or `REPORT.md`.

## While they work

- **Wait. Do not steer.** A hint from you carries the project's context into the room. Answer only a question the room asked, and answer with facts, not with how the project does it today.
- `stampede tell <job> rethink-a "..."` reaches a room as it reaches any agent.
- Never copy project files into a room, and never point a room at the repo.

## Line them up

When every room has reported:

1. Read each `REPORT.md` and open each prototype or spec.
2. Write one page for the owner, `<job>/rethink-options.md`: for each room, by letter only, the direction in three to five lines, what it would change for the people it is for, what it would cost, and a link to its folder.
3. Add one line on what the rooms agree on: usually the strongest signal.
4. Post it to the owner: `stampede post <job> "Three directions for <topic>: pick one" --file <job>/rethink-options.md`.

Do not say which model made which until the owner has picked.

## The pick

- The owner picks one room, a mix of two, or none.
- Record the pick and why in `plan.md`. Then name the models.
- A mix is a new short brief for one room, or the hand-off below with both reports.

## Hand it to the project's lead

The rooms never saw the project. The project's lead does:

1. Give the project's lead the picked `REPORT.md`, its prototype or spec, and the owner's reasons.
2. The project's lead maps it onto the real code, the real constraints and the team's decisions, and says what fits, what does not, and what it would cost.
3. From there it is ordinary work, in the project, with the usual gates.

Leave the room folders as they are until the job is finished: they record where the direction came from.

## The limits

A room is a clean start, not a sandbox.

- The agent can still open any path it learns of. Nothing stops it reading the repo if it guesses the path.
- It carries what its CLI loads for every session of yours: your user-level instructions (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`), your skills and plugins, your MCP servers. An `.mcp.json` in a folder above the room is turned off for a Claude room, as above, not for a Codex room.
- Its hooks still name the job folder: that is how the lead hears of its turns and its report. Nothing stampede says to the agent names the job folder or the repo.

**Check a room afterwards** from its own session log:

- Claude: `~/.claude/projects/<the room's path, with all but letters and digits as ->/<session>.jsonl`.
- Codex: the newest `~/.codex/sessions/<yyyy>/<mm>/<dd>/rollout-*.jsonl` whose first line names the room as its `cwd`.

Search it for the repo's path and the job folder's: `grep -c '<repo path>' <log>` should print 0. A room that read the project is not a clean result: say so next to its direction.
