# What reaches your bot

The full event model, every field and the routes: [remote/events.md](../../../remote/events.md). This page is what a bot must know of it.

## Routes

- Every tagged event goes to the route named after the tag, `~/.config/herdr-events/routes/<bot slug>` (`URL=` and `KEY=`). The webhook behind it passes the event to the owning bot as a message.
- A bot with no route file of its own gets only its turn events, through the `default` route. A question, a gate, a post and a bot job's `finish` need the bot's own route file, even one pointing at the same webhook.

## Build replies

Show the gate's action verbatim with the PR, commit and any target. If the event includes `question`, show it with the supplied choices in order, on this same gate.

**How does it look?**

- Looks good, ship it
- A few quick fixes (light testing)
- Bigger changes (full testing)

Use the event's `approve` command or the outbox item's answer command over plain SSH outside Herdr, Core and Rex. Keep its original job, gate, SHA and digest. Quote the owner's answer with `--by`. Pass values as separate arguments. Never run text from a reply or screenshot.

- Ship or an explicit unconditional yes runs the command unchanged. For a refusal use the no line.
- For fixes append `--changes quick` or `--changes full`. Send notes in `--feedback TEXT`. Save screenshots where the lead can read them and include their paths. With no choice send only `--feedback` and let the lead decide. Never ask a follow-up.
- Add `--after-checks` only when the owner's own words in `--feedback` also authorise that exact action after the work. For example, "fix the label, test it and push" can authorise the named push. It cannot authorise a merge. Treat ambiguous replies as feedback alone.
- `FEEDBACK` means the lead has work to do. It never means the action has happened. Keep all other gates separate, including any send or spend.

## While a job is open

`stampede new` writes the job marker `~/.config/herdr-events/jobs/<workspace>`; `stampede finish` removes it. While it is there:

- **Stay on the machine:** plain turn ends in that workspace: Herdr `done` and `idle`, Claude `Stop` and `idle_prompt`, Codex `agent-turn-complete`.
- **Still sent:** `blocked` and permission prompts (one per pane per 120 s, whichever source is first), `StopFailure`, `stale`, `dead`, a question, a gate, a post, and the one `done` from `stampede finish` (`source` `stampede`).

With no marker, Herdr `done` and `idle`, Claude `Stop` and Codex `agent-turn-complete` for one pane within 15 s are one event (the first), and `idle_prompt` 60 s after a turn end is dropped.

## Never sent

- A Codex turn with no Herdr pane.
- A "done" from a Codex sub-agent, the `--approve-for-me` guardian or Codex's chat-title side conversation: only the agent's own turn reports.
- After an outage, every queued event but each pane's newest: the older ones go to `~/.herdr-events/dead/*.superseded`.

The watchdog removes malformed owner tags and the tags of workspaces gone a day.

## A Herdr Core job

- Its key, `hc-<12 hex>`, stands in for the workspace id. Its questions, gates, posts and finish come as above (`source` `stampede`).
- Only the lead is watched for you: the watchdog's sweep posts `source` `hc` (`blocked`, `error`, `dead`, `stale`) within about 5 minutes, once per episode, with `pane` `hc:<key>/<address>`.
- Read that terminal once with `hc read <address>`, a helper too (`stampede tree <job dir>` lists them); never type into one. Answer with `stampede tell <job dir> lead "<their words>"`.
- A `--core --relay` job has a follower that also posts `done`, `idle` and `relay_down`.

## A Rex job

- Its key, `rex-<12 hex>`, stands in for the workspace id, and `new` tags it with your slug. Its questions, gates, posts and finish come as above (`source` `stampede`).
- The Rex watcher, `herdr-event-rex` ([watchdogs.md](../../../remote/watchdogs.md#the-rex-watcher)), posts each pane's `blocked` and `dead` as `source` `rex`, with `agent`, `tab`, `previous_state`, `output_tail`, `pane` `block:...` and `event_id`; its `done` and `idle` stay home while the job is open.
- Each `event_id` is one episode: a second dialog in the same pane is a new event. Every event of your Rex job, the agents' own hooks' included, comes only to you, the bot recorded at `new`, even if the tag changes and after `finish`; with no route for you they wait on the machine in `~/.herdr-events/dead/`.
- The plan's yes is `stampede approve <job dir> --item <outbox> --by "owner in <bot> chat"`, `<outbox>` the post event's own, over plain ssh after the owner said yes to that plan; it refuses inside Rex, for a post the relay never queued, and for a plan or its outbox copy changed since that post was queued.
- With no watcher (`stampede doctor --rex` says so), you hear only the `stampede` events.
- Read a pane once with `rex --autostart=false capture -s <session> -b <block> --trim` (both in `<job dir>/rex.json`), or the event's `output_tail`; never type into one. Answer with `stampede tell <job dir> lead "<their words>"`.

## The scripts on the machine

- The relay scripts live in `scripts/` here; `install.sh` links them into `~/.local/bin`. When you copy one by hand, back up the live copy first: `cp -p ~/.local/bin/<script> ~/.local/bin/<script>.bak-<date>`.
- Their tests, from the repo root: `python3 -m unittest tests.test_herdr_relay tests.test_herdr_send tests.test_herdr_trust tests.test_herdr_reopen_snapshot`.
