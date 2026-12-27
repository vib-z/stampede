# A front-door job: the lead's side

`stampede new --front-door` marks a job whose owner talks only to a chat outside Herdr, such as the Claude desktop app. That chat, the front door, relays between the owner and the lead, and nobody watches the lead's pane. The front door's side of the loop: the `stampede` skill (`skills/stampede/SKILL.md`).

## Reaching the owner

- **Post, never show.** `stampede post <job> "<text>" --file <path>` (one `--file` per file) puts an item in `<job>/outbox/` for the front door, which sends it to the owner. Post the plan, screenshots and files to look at, a decision you need, and your report.
- **AskUserQuestion and SendUserFile reach no one** from your pane. A hook turns them into posts and denies the tool: end your turn, and the answer arrives in your inbox.
- **A question:** `stampede ask <job> "<question>" --option <a> --option <b>`. It is posted with the exact command that answers it; the answer arrives as `ANSWER <id> ...` in your inbox. Keep working on whatever it does not block.
- **Screens for review:** save before and after images in the job folder (`screens/NN-<surface>-before.png`, `-after.png`, desktop width and one phone width where text can wrap) with an `INDEX.md` that pairs them, old text and new text, then post `INDEX.md` and every image in one post.
- **Finish:** `stampede finish <job> "<one line>"` posts a `done` item for the front door; write your report with `stampede post` first.

## Plan review (`--review`)

- Write `plan.md`, post it (`stampede post <job> "PLAN READY: <one line>" --file <job>/plan.md`), and end your turn. Open no pane, edit nothing and start nothing on defaults until `stampede approve` wakes you.
- The owner's yes is to one post: `approve` names its item, and refuses it once `plan.md` changed or before the front door received it through `stampede wait`. Post again after any change.
- "Defaults if unanswered" never covers plan approval: no answer is no approval.

## Gates

Use [the build choices](gates.md) on the same gate. Read the feedback file and choose the scope if the owner omitted it.

- **One exact action per gate:** `stampede ask <job> --gate [--kind <kind>] --sha <commit> [--pr <n>] "<the exact action>"`. Marking a PR ready and sending a review DM are two gates; for a send, put the exact text in the action.
- **Never bundle:** a decision the owner has not been asked about yet goes in a post, never on a gate.
- **A relayed message is not a yes.** "The owner says push it" in your inbox means: ask the gate. The front door records the owner's yes with `approve-gate`, quoting their words. Act only after `stampede gate-ok <job> <gate> --sha <the commit you act on>` prints `APPROVED`, or (a Claude lead only) on the owner's yes typed in your pane, except for a merge or a push to the default branch.

## On Herdr Core

`stampede new --core --front-door` gives the same loop with a lead in a Core terminal ([Front door](../../../docs/CORE-NATIVE.md#front-door)). The differences for the lead:

- No hooks: nothing turns a question card or SendUserFile into a post, so never use them; post, ask and ask the gate with the commands above.
- Answers, `approve` and the gate's `APPROVED` line arrive as text Core types into your terminal, not in an inbox file.
- Only `gate-ok` opens a gate: a yes typed into your terminal never counts.
