# The owner's gates

## Needs the owner's yes

- A merge to main.
- A push to main or another shared branch.
- A deploy, or publishing anything.
- Sending email or messages.
- Resubmitting a sitemap.
- Any spend.
- Closing panes, tabs, a workspace or a Core job (`stampede close`), or clearing an owner tag to close one. Ask last. No answer means no.

## Allowed without asking

Pushing the job's own work branches and opening DRAFT PRs from them.

## How a gate is asked and passed

1. Ask one action with `stampede ask <job> --gate --sha <commit> [--kind <kind>] [--pr <n>] "<exact action>"`. Show it verbatim, including any text to send. A chat records the answer with the supplied `approve-gate` line. The phone records a tap.
2. For a build use `review`, `merge` with the PR, `push`, `push_default_branch` with `--target remote/branch`, or `publish`. Include [`--tests` and the review report](../../../docs/CLI.md#build-replies) for this commit. Show the results above the exact yes or no question. Say when tests did not run or results are unknown.
3. Read FEEDBACK and screenshots. For every owner change, including mid-job messages on small or big jobs, ask yourself "Could this change break anything outside the files I touched?" If yes, run the full suite. If no, test only the changed part. Never ask the owner which suite to run.
4. Only an explicit recorded `after_checks` permits the named action after the work. Run the required tests through [gate-ok](../../../docs/CLI.md#build-replies) with `--check`. On failure stop and tell the owner. On success act at that commit without asking again.
5. Act only after `stampede gate-ok <job> <gate> --sha <sha>` prints `APPROVED`. A Claude lead on the TUI may take the owner's direct yes in its pane or card except for a merge or default push.
6. Only `stampede merge` may merge. It checks the PR head, passing report and approval. The reviewed commit is the commit the gate names in its approval. A later change needs [review](review.md#a-new-head) and approval again.

## Held by code, and opting out

- Code holds merge, default push (pre-push hook) and close. The lead asks the rest.
- Settings `gates.<name>` default on for merge, push_default_branch, deploy, publish, send, spend and close. Only owner config or `new --no-gate <name>` can opt out. See `gates.log` and the lead brief.
- Always merge only the reviewed commit and close only what this job made.

## What never counts as a yes

- A plan, brief, skill, plan approval, agent's claim or relayed yes.
- Feedback alone, "ok", "go", approval of a summary or a changed gate.
- Anything typed into a Codex lead's pane or a Core terminal.
