# Real runs

Each run here really happened. Times are local, names are the real agent and tab names, and personal details (home paths, hostnames, accounts) are removed.

## Contents
- [Run 1: the fleet that built stampede v0](#run-1-the-fleet-that-built-stampede-v0)
- [Run 2: a landing page, through stampede, by a fresh tester](#run-2-a-landing-page-through-stampede-by-a-fresh-tester)
- [Run 3: stampede improves itself, by a fresh tester](#run-3-stampede-improves-itself-by-a-fresh-tester)
- [Run 4: a landlord app's competitors, features and site, by a fresh tester](#run-4-a-landlord-apps-competitors-features-and-site-by-a-fresh-tester)
- [Run 5: a property-data research and build job, by a fresh tester](#run-5-a-property-data-research-and-build-job-by-a-fresh-tester)
- [Core-native sandbox fleet test, 13 Nov 2026](#core-native-sandbox-fleet-test-13-nov-2026)
- [0.2.0 release check, 13 Nov 2026](#020-release-check-13-nov-2026)
- [0.2.1 release check, 14 Nov 2026](#021-release-check-14-nov-2026)
- [0.2.2 release check, 14 Nov 2026](#022-release-check-14-nov-2026)
- [0.2.3 release check, 15 Nov 2026](#023-release-check-15-nov-2026)

## Run 1: the fleet that built stampede v0

**18 Oct 2026, 18:04 to 20:24.** From the plan's approval to the build review's final pass.

stampede did not exist yet, so this fleet ran by hand, with the owner's own fleet playbooks that stampede is built from: a lead agent, a written plan with lanes, briefs, reports as files, a watch, a reviewer on a different model. It is the job stampede is meant to automate, run once the slow way.

### The ask, in plain words

Build stampede v0: the playbooks for every step from ask to reopen, roles by link for eight example domains, worked patterns, the agent and remote guides, the helper scripts, the Herdr plugin and installer, a review app with a live status page, and a README a stranger can install and use from.

### How it was sized

- **Mode:** gated in effect. The owner approved the plan in chat, then four amendments (v2 to v4, and two contract changes), each with a yes.
- **Size:** a fleet. Eleven lanes of 30 to 120 minutes, each owning its own folders in one shared checkout on branch `v0`; only the lead commits.
- **Kind:** code, with heavy research and writing.

### The layout

One Herdr workspace, `stampede`, with four tabs (and a scratch tab for live delivery checks). Models follow agents/priority.md: one builder model, a different reviewer model, and Codex as the second vendor.

![The build tab of this fleet: four panes. build-steps-plan (Claude Code) has just finished steps 0 to 5; build-steps-run (Claude Code) is checking its files; build-scripts and build-app (Codex) are working, each about eleven minutes into their turn.](images/fleet-build-tab.png)

*Real: the `build` tab at 18:42, drawn from each pane's own screen text (`herdr agent read`), personal paths replaced with `~`.*

| tab | agent | CLI and part | job |
|---|---|---|---|
| lead | lead-stampede | Claude Code, builder model | the contract, hardening, integration |
| lead | observer-stampede | Claude Code, builder model, lower effort | a friction log of the old playbooks while they build the new |
| lead | review-stampede | Claude Code, reviewer model | reviews the plan, then the build (no builder runs on its model) |
| research | research-roles-build | Claude Code, builder model | roles research, then product, engineering, design and QA indexes |
| research | research-roles-gtm | Claude Code, builder model | roles research, then marketing, video, browser-forms and research indexes |
| research | research-roles-biz | Claude Code, builder model | business roles research, then the setup brainstorm |
| research | research-patterns | Claude Code, builder model | orchestration research, prior art, then the patterns |
| build | build-steps-plan | Claude Code, builder model | steps 0 to 5 |
| build | build-steps-run | Claude Code, builder model | steps 6 to 11 and reopen |
| build | build-scripts | Codex, its default model | the delivery check, then the scripts, plugin and installer |
| build | build-app | Codex, its default model | the review app and the status page |
| docs | copy-stampede | Claude Code, builder model | the agent and remote guides, then this README and docs |

### Timeline

| time | what happened |
|---|---|
| 18:04 | plan v1 approved by the owner in chat; launch |
| 18:06 | first wave starts: observer, four researchers, build-scripts (delivery check) |
| 18:07 | the planner hands over to lead-stampede |
| 18:14 | patterns research lands |
| 18:16 | the contract is committed; review-stampede starts on the plan |
| 18:17 | the delivery check lands: Claude and Codex probed; Cursor, Hermes, Kimi and Gemini blocked (quota, detection, trust, sign-in), so unverified |
| 18:19 to 18:24 | the three roles research reports land |
| 18:21 to 18:29 | plan v2, v3 and v4: business roles research added; the live status page joins the app lane; role folders only for eight example domains, with a setup brainstorm for any other business |
| 18:26 | plan review done: 1 blocker, 7 major, 13 minor findings |
| 18:29 | the contract is hardened (all 21 findings accepted) and committed |
| 18:31 | builders start: steps, scripts, app, roles writing, setup, patterns, agent and remote guides |
| 18:31 to 18:32 | the owner's changes: a thin agents layer (link official docs, never copy install steps); "just do it" becomes the default mode |
| 18:33 | a prior-art lane is added: existing Herdr plugins, so stampede does not rebuild what exists |
| 18:37 to 18:42 | roles indexes, steps 0 to 5, the agent and remote guides, steps 6 to 11, prior art and patterns land |
| 18:40 | the README lane starts early on the finished lanes, to shorten the critical path |
| 18:43 | five finished lanes are committed: both roles lanes, the setup brainstorm, the patterns, steps 0 to 5 |
| 18:53 | the build review starts early on the finished lanes; the rest follow as they land |
| 18:58 | the review app and status page land; a live check finds an upstream Herdr bug with Hermes, which becomes a known issue |
| 19:02 to 19:08 | the owner's changes: a batch of small coding tasks routes to herdr-projects; panes follow the plan's grid with an explicit ratio; nothing hard-coded (a new test); launch becomes a compiled pipeline |
| 19:13 | build review part 1 passes with 7 findings (R1 to R7), each fixed by its lane |
| 19:16 to 19:17 | the owner's changes: run anywhere (setup B) and a story-first README, its opening lines approved word for word |
| 19:18 | the review of the app passes with no findings |
| 19:20 | a ledger maps every lesson from the old playbooks to where it now lives: 142 landed, the rest routed to lanes or dropped with a reason |
| 19:33 | the scripts lane lands: the dispatcher, the compiled launch, the installer and the plugin; the suite passes |
| 19:38 | the cloud research lands: cloud machines and cloud lanes become v0 docs, their automation v1 |
| 20:14 | the full suite passes in the lead's run |
| 20:17 | the lead integrates and opens draft PR #1 (`v0`) on the reviewed commit; the suite passes |
| 20:18 | the observer's friction report and the retro (plan against actual for every lane) land |
| 20:20 | with the owner's yes, the live plugin check: `herdr plugin link` (server 0.9.4, client 0.9.5) accepts the manifest, a pane status change reaches `stampede event` twice within 30 seconds, exit 0; then the plugin is unlinked |
| 20:24 | the build review on a model no builder used passes, all five parts |

![The watch log of this fleet: a column of times and events. GONE lines for the short-lived delivery probe agents, then REPORT lines as each lane's report lands, and one BLOCKED line.](images/events.png)

*Real: the lead's `watch.log`, 18:10 to 18:42. Each line arrived as an event; the lead never polled a pane. Paths shortened to the report's file name.*

### What went wrong, and what changed because of it

- **A file named `claude.md` became instructions.** On macOS's case-insensitive disk, Claude Code loaded `remote/claude.md` as a nested `CLAUDE.md` the moment it was written. The files became `claude-code.md`, and a test now forbids `claude.md` and `agents.md` below the root.
- **A startup prompt on every Claude pane.** A project MCP server asked for approval in each new pane; the lead cleared each one and turned the server off in the project's local settings. Step 6 now says: read each new screen and clear startup dialogs.
- **A dangerous command was stopped.** A test asked to run a removal on what looked like the real home folder; the permission prompt caught it, the lead denied it, and the rule became: make a temporary home with `mktemp -d` and remove only that.
- **Live probes need signed-in CLIs.** Four of six CLIs could not be probed (quota, detection, trust, sign-in). The docs now say: start each CLI once by hand, and Cursor stays documented but untested.
- **Overlap with existing plugins.** The prior-art lane found that herdr-projects already covers a steady stream of coding tasks; the README now says so, and stampede borrows its PATH launcher and doctor ideas with credit.
- **A watch alarm that was not a stall.** At 19:37 the watch flagged `STALL?` for an agent whose work was long done: its screen sat at an empty prompt while Herdr still read it as working. The lead read the screen before acting, which is why the first check in troubleshooting is to read the screen.

### How it ended

Draft PR #1 (`v0`), waiting for the owner's merge. What the run taught stampede, ranked by the observer, fed the next round: one door to the fleet after launch, report files as the only done signal, and every time taken from the clock.

## Run 2: a landing page, through stampede, by a fresh tester

**18 Oct 2026 20:18 to 19 Oct 2026 00:55.** The first job run through stampede itself. A tester agent that took no part in the build (Claude Code, in a Herdr workspace of its own) gave stampede one ask as it was written, and used only this README and the repo. stampede ran from the checkout by path, never installed.

### The ask, in plain words

A landing page for stampede, in light and dark: a brand guide, a logo (options first, then an animation), marketing images made alongside, and copy that tells a story. The owner keeps three picks (the brand direction, the logo, the final page), and nothing is deployed or published without asking.

### What happened

- **Sized:** gated, kind code (no pattern fits brand, logo and assets, so the tester chose the closest), with three stage gates: brand pick, logo pick, page pick.
- **Planned:** one ask became a 15-task plan, a 30-lane fleet plan on 16 panes in 5 tabs, and a plan review on another model that changed 8 things.
- **Built:** draft PR #3 (`landing-page` into `v0`): the page, the brand guide, the logo with its animation and 16 marketing images. The suite passes; Lighthouse 97, 100, 100, 100 on a phone and 100 across the board on desktop.
- **Held:** every paid image round waited for the owner's yes; nothing was deployed, published or merged.
- **Not reached:** the owner's answer at the end gate, step 11 (cleanup) and reopen. Every pane, tab and worktree of the run is still open, for the owner to decide.

### Timeline

| time | what happened |
|---|---|
| 20:18 | the tester reads the README, `SKILL.md`, steps 0 and 1 and the gates |
| 20:20 to 20:22 | triage and collect, by the tester as the entry agent; one question card, every default taken |
| 20:22 to 20:34 | plan, roles and fleet plan by three fresh step agents (1.5, 2 and 6.5 minutes) |
| 20:35 | the plan review: 8 findings accepted, 1 rejected with a reason |
| 20:37 to 21:27 | the plan gate on the review page, worked from the owner's phone over Tailscale; a mis-tapped Cancel ended it once, and it was served again; approved at 21:27 |
| 21:27:50 | the first live compiled launch: all 11 stages, 5 tabs, 16 named panes, 3 agents started, the watch on, in 50 seconds |
| 21:28 | launch had skipped the plan's worktree; the lead made it and rewrote the briefs (4 minutes) |
| 21:31 to 22:05 | research, three brand directions (10 minutes each against 30 planned), the design review, the brand pick |
| 22:11 | the money gate for the first logo images; the owner's yes |
| 22:12 to 23:32 | copy through three review rounds, two logo rounds and the logo pick, the brand guide, and lanes added from the owner's notes |
| 23:36 to 00:44 | the page build, then code, assets, accessibility, QA and brand reviews, two fix rounds |
| 00:49 | the lead integrates; the suite passes; draft PR #3 |
| 00:55 | the end gate: `delivery.md` names the reviewed commit and the exact merge command; with no answer (the owner asleep), nothing is merged |

Ask to plan gate: 6 minutes. Ask to draft PR: 4 hours 31 minutes, 50 minutes of it at the plan gate.

### What went wrong, and what changed because of it

The tester logged 22 places where it got stuck, guessed or needed help. Each is addressed on branch `fixes-dogfood-1`, by a fix or, where the cause is outside stampede, a documented workaround (troubleshooting); the ones that changed how stampede works:
- **`stampede` was not on PATH from a checkout.** Briefs now name the checkout's `scripts/stampede` by absolute path, and the README says how to run without an install.
- **A report counted as done whatever it said.** Two designers wrote "not ready" notes at their report paths. A report now counts only with `Status: DONE` (or `PASS` for a review) in its first lines; progress goes to `work/progress/`.
- **Launch skipped the plan's worktree.** Launch now reads the `Worktrees:` line and makes the worktree before any agent starts.
- **Gates ran on two channels and raced.** The tester asked the owner a gate question the step pane was already asking. `SKILL.md` and the [Safety](SAFETY.md) section now say where each gate is answered.
- **The phone approval link died** when its server stopped. Serving on a Tailscale address is now documented, the server keeps serving until approve or a confirmed Cancel, and Cancel needs a second tap.
- **The lead's pane was too narrow for its question cards**, sharing a tab with researchers. The lead now gets a tab of its own, and the fleet a new workspace by default.
- **Four of five watch alarms were false**, for finished step agents and finished lanes. The watch now follows only lane agents with a lane still open, and the reopen record leaves out the entry pane.

## Run 3: stampede improves itself, by a fresh tester

**19 Oct 2026, 08:16 to 18:36.** The second job run through stampede, and the first to reach the close. A fresh tester agent (Claude Code, in a Herdr workspace of its own) gave stampede the owner's 65-line ask, a Markdown file, with `stampede new`, and used only the README and the repo. stampede ran from the checkout by path, never installed; the checkout stayed unedited, and the job worked in its own worktree on branch `chart-plan`.

### The ask, in plain words

The fleet plan was too complicated to read: run 2's 15 tasks became 30 lanes on 16 agents, in Herdr words, with no clear order. Show it instead as a team in rounds: the lead on top, a row per round with the boxes that run at the same time side by side, checkers as small badges, the owner's picks as stops between rounds, three lines per box. Let the owner move a task, change the order, add or remove agents and swap an app or model with a drag or a tap, every edit checked at once; after the yes, the same chart is the live view. In stampede's own look, which the owner picks. Then re-test run 2's 22 fixes and fix whatever else needs it. Nothing merges without the owner.

### What happened

- **Sized:** gated, small, kind code; gates at the plan, the fleet plan, a look pick and the end. Triage wrote a default for each of six open questions and asked none.
- **Planned:** an 11-task plan; a fleet plan of 17 lanes on 9 agents in 4 tabs, 5 h 15 min planned; a plan review on another model (fail: 2 must-fix, 4 advisory), every point taken.
- **Built:** the plan as a team in rounds (run 2's 15 tasks come out as 7 agents in 5 rounds), the review app as one chart to edit and approve, the same chart as the live view, and a jobs view the owner added mid-run, which step 8 put into plan v2 for a second yes. The re-test found 14 of run 2's 22 fixes working live. Every piece had Important findings from a reviewer on another model, each fixed by its builder.
- **Delivered:** draft PR #5. At the end gate the owner asked for a polish round first, then said yes to everything; squash-merged at 18:34 with 217 tests passing.
- **Closed:** the lead exited ten agents and closed the job's tabs, worktree and workspace, each on the owner's yes. Reopen was not tried.

### Timeline

| time | what happened |
|---|---|
| 08:17 | `stampede new` with the ask file's text: the job folder, `ask.md` word for word, a fresh entry agent in a new `plan` tab, in 7 seconds |
| 08:20 | triage: gated, small, code; collect starts as a fresh agent in a second pane and asks question 1 of 6 |
| 10:13 to 10:17 | the owner answers all six, each the written default; the first answer came 1 h 53 min after the question |
| 10:19 to 10:21 | the plan gate: 11 tasks, approved in 2 minutes |
| 10:22 | Claude Code's auto mode refuses step 2's hand-off, `stampede step 3`; step 2 stops and asks. The tester runs it from its own pane, a mistake that works around the check; step 2's own run, after the owner adds a narrow permission rule, gets `ALREADY_WORKING` |
| 10:24 to 10:32 | roles (8), the fleet plan and its review on another model, every point taken |
| 10:32 to 11:10 | the plan gate on the review page, served on the Tailscale address and approved from the owner's phone |
| 11:10:31 | launch: a new workspace, the lead alone in its tab, 9 named panes, the worktree on `chart-plan` made before any agent, 12 stages in 40 seconds; the last stage, exit-steps, fails on its first step agent |
| 11:20 to 11:34 | the re-test, three looks in light and dark for laptop and phone, and the plan in rounds |
| 11:36 to 14:02 | the look pick, asked as a card that blocked the lead's pane; with the owner away, nothing moves for 2 h 26 min, and review findings wait unread in the lead's inbox |
| 14:04 to 14:56 | new scope from the owner, a jobs view; step 8 writes plan v2; the owner approves it on the review page |
| 14:57 | `stampede next` refuses v2 until the lead sets its digest by hand; round 2 starts |
| 15:07 | the first commit on `chart-plan` |
| 15:13 to 16:31 | the chart, the live view, the jobs view and QA on Codex; each piece reviewed in two or three loops |
| 17:22 | the second commit; draft PR #5 |
| 17:25 to 17:27 | the end gate: the owner asks for a polish round on the editing panels first |
| 17:28 to 18:33 | the polish round, reviewed again; 217 tests pass |
| 18:34 | PR #5 squash-merged |
| 18:35 to 18:36 | ten agents exited; the job's tabs, worktree and workspace closed, each on the owner's yes |

**Where the time went.** Ask to end gate: 9 h 9 min; ask to close: 10 h 20 min. Of that, 5 h 39 min was the owner's questions and gates: collect 1 h 57 min, the plan 2 min, the fleet plan 38 min, the look pick 2 h 26 min, plan v2 36 min. Each time the owner was away, nothing else moved. The work itself ran on time: 568 lane minutes against 570 planned. Launch to end gate: 6 h 15 min against 5 h 45 min planned; builds ran at about a third of their planned time, and reviews took two or three loops.

### What went wrong, and what changed because of it

The tester logged 35 places where it got stuck, guessed or needed help; the job's own reviewers found more in its work, each fixed before the merge. The ones that change how stampede works are fixed in `main` (PR #6, branch `fixes-improve`, merged 19 Oct 2026):
- **Questions with a default stopped the job.** Collect asked six questions again, one at a time, each with a written default the owner then kept; the first waited 1 h 53 min. Triage now writes a safe default for every open question, and collect shows them on one card, "Keep these defaults, or change one?"; only a question with no safe default is asked on its own.
- **A gate held as a card stopped the fleet.** The look pick blocked the lead's pane for 2 h 26 min, and review findings waited unread for 3 h 22 min. The lead now asks only the gate's own question, never as a card that holds its pane, and work that does not need the answer goes on. A pick page (`review.py pick`) shows visual options on a phone.
- **A running job could not take an amended plan.** `stampede next` refused plan v2, and the lead set its digest by hand. `next` now takes an amended plan when the check passes and every started lane is unchanged (a gated plan approved again), and otherwise names the lane that changed.
- **Launch put the job folder's own files in the worktree.** The re-test list and the looks landed in a second, git-ignored job folder inside the worktree, and at cleanup the lead copied them out by hand before removing it. Owned paths in the job folder now stay there, and step 11 runs `stampede keep-files` before any worktree removal, never with `--force`.
- **Finished step agents did not exit.** Herdr 0.9.5's `agent wait` returns at once for an idle agent, and Claude's "Background work is running" dialog held `/exit`. The job's own work fixed both; steps 0 and 1 now exit too.
- **Step 8 could not tell when step 9 was done** (11 minutes). A review now carries the done marker, `Status: DONE`, and `Verdict: pass` or `Verdict: fail` on its own line; step 8 waits for the marker.
- **A refused hand-off was run by another agent.** Auto mode refused `stampede step 3`, and the tester ran it from its own pane. A step whose hand-off is refused now stops and asks the owner, never another agent (troubleshooting).
- **The job was named after a heading.** The ask file began with one, so every pane was `...-the-ask-for-the-self`. `stampede new --file <ask.md> --name <slug>` takes the file and the name; without a name the slug skips headings, quotes and blank lines. Each Claude session is named `<agent> · <job>`, so the Claude app's search finds one job.
- **A yes on a condition was judged by the lead.** The owner said "fix that, then yes"; the lead judged the fix itself and merged two commits after the one that was asked about. A yes on a condition is now a no plus a task: do it, then ask again with the new commit and a way to see it.
- **A loose process kill.** An agent stopped another session's server by matching a word. Every brief now says to stop only your own processes, by PID or full path.
- **One agent's tool state broke the suite.** A browser tool's `.gstack/` in the worktree failed the shape tests for every agent. They now skip git-ignored files, and `.gstack/` is ignored.
- **The reopen record forgot the closed tabs.** Its last refresh came after the fleet's tabs had closed. A snapshot now keeps the tabs of earlier snapshots.
- **The register was left with placeholders**, and the lead typed start times by hand. Launch now fills the plan's version and sha, the approval, the launch time and the job, and each agent's start time.
- **The lead heard back through a watch that expired.** Its watch ran under Claude's monitor tool, which stops after 30 minutes; re-arming it once needed the owner's yes, and for 22 minutes the lead heard nothing. A Claude lead now starts with hooks that watch the job's report, question and review files and wake it the moment one lands; nothing polls and nothing expires, and agents never wait or watch. Checked live the same evening: a lead started by launch's own code woke on two files with nothing typed into its pane.
- **Nothing paged the owner while the lead was blocked.** The watch logged `BLOCKED` for the lead six times, into the blocked lead's own monitor. The watch now pushes a blocked lead through `STAMPEDE_NOTIFY_CMD`, the lead's own hook pages too, and the README says how to turn on Herdr's system notifications and Remote Control's push.
- **Looking at a pane stalled it**, for 30 minutes and then 20, because `herdr-send` never types into the selected pane. Messages to a Claude agent now go to its inbox file, so selecting its pane holds nothing up; for other CLIs the message waits, then is queued for the lead's next wake.
- **The Codex reviewer's messages never arrived**, each failing as "not a live classified agent" while the lead was live. `herdr-send` now says why it failed (the tester's unchecked guess: Codex's sandbox could not reach Herdr), and a question file wakes the lead whatever the sender's kind.

## Run 4: a landlord app's competitors, features and site, by a fresh tester

**19 Oct 2026, 21:00, to 20 Oct 2026, still running at 21:00.** The third job run through stampede, and the first on a product of the owner's that real users run. A fresh tester agent (Claude Code, in a Herdr workspace of its own) gave stampede the owner's ask with `stampede new --file`, and used only the README and the repo. stampede ran from the checkout at `main` (PR #6) by path, never installed; Herdr 0.9.4, Claude Code 2.1.303.

### The ask, in plain words

Research the competitors of the owner's portfolio app for UK landlords, using a public reverse-engineering repo the owner named; make the app feel modern and world class with new features; and update its site to promote them. A real test: merging, deploying, publishing, sending or spending each need the owner's yes.

### What happened

- **Sized:** gated, a fleet, kind other (code the closest); eight open questions, each with a default, and a pick of the features.
- **Planned:** from `new` to the fleet plan's approval in 52 minutes, about 22 of them waiting on the owner. The fleet plan had 6 rounds, 12 workers, 4 checkers and 3 stops, 5 h 47 min planned. The plan check caught 8 errors in the first draft, which step 4 fixed in under 2 minutes; the plan review on another model failed it with 3 majors, the first that preview deployments shared production's database and paid keys.
- **Built:** a competitor study (a 22-row capability matrix, every citation resolving) and a ranked shortlist of 12 features. The owner picked three and the site fixes, and four draft PRs opened on the app's repo: a remortgage radar, documents in and dates out, rent and yield against the local market, and the site update. Every paid evaluation of the app's assistant ran on the owner's yes, about $0.15 by 20:34.
- **Merged:** the owner said yes to all four, then asked for every nit fixed and three of four out-of-scope items added first, which made a new build round. By 21:00 on 20 Oct two PRs had merged and deployed to production, each on a yes typed in the lead's own pane; the other two were in their last review.

### Timeline

| time | what happened |
|---|---|
| 21:00 | the tester reads the README, `SKILL.md` and the ask |
| 21:02 to 21:05 | `stampede new` from a fresh folder: the trust gate (the owner's yes in 24 seconds), then a startup dialog, a refusal to start again in the same pane, and a time-out on the old screen's text; it worked once the tester cleared the pane |
| 21:06 to 21:23 | triage, collect (one card, every default kept), the plan and its gate, roles, the fleet plan, each by a step agent in its own pane |
| 21:27 to 21:39 | the plan review lands; step 4 does not wake on it for 11 min 40 s, until typed into |
| 21:41 to 21:58 | the plan gate on the review page, served on localhost and out of the owner's reach for 12 minutes, until served again on the Tailscale address; approved at 21:58 |
| 21:59 | launch: 17 panes in 42 seconds. The two agents it started, the lead and a researcher, both on the model `default`, got `--model default,`, and every turn failed at once: the fleet was dead |
| 22:34 | with the fix in `main` (PR #7), the two started agents restarted by hand; down about 35 minutes |
| 22:37 to 22:42 | stop 1 (trim the competitor list, 42 seconds); round 2's four research lanes done in 4 minutes |
| 22:42 to 23:02 | the lead does not wake on the four reports for 19 minutes, until typed into |
| 23:02 | the preview gate (point previews at staging, skip them, or accept production data), asked as a card that holds the lead's pane overnight |
| 23:04 | the checker fails all four lanes; two of the four workers never wake on its fix requests |
| 07:30 | the owner answers the preview gate after 8 h 28 min; the lost fix requests are typed in, 8 h 27 min late |
| 07:34 to 07:49 | round 2 passes; the lead misses the four passes for 15 minutes |
| 07:55 to 07:57 | the competitor study and the shortlist |
| 08:09 | the wake fix merges to `main` (PR #8); the lead restarts on it, and from 08:21 wakes on its own within seconds |
| 08:22 to 08:36 | stop 3, the features: three of the twelve, plus the site fixes |
| 08:36 to 09:05 | three builders and the copywriter, each on a worktree of the app's repo; pushes held until the preview settings change |
| 08:51 to 09:46 | a money gate for a paid evaluation, then three owner answers on how its key reaches the builders |
| 09:49 to 10:14 | 25 minutes with nothing moving and no alarm, until the lead is typed into |
| 10:19 to 12:43 | a second money card holds the lead for 2 h 24 min; a recheck that needed no owner waits behind it |
| 12:47 to 13:38 | round 5: the site's words and update, phone and desktop checks, every check passed |
| 13:22 to 13:24 | the owner finds staging previews impossible and chooses production data; the push hold (4 h 47 min) lifts and four draft PRs open within 2 minutes |
| 13:39 to 14:05 | the summary and stop 6 (which PRs to merge); the owner asks to see the features, and four local demos give about 45 screenshots |
| 18:34 | stop 6: the owner's yes to all four, relayed into the lead's pane, 4 h 54 min after the card |
| 18:43 | Claude Code's auto mode refuses the merge on a relayed yes; the lead does not work around it |
| 18:45 to 20:02 | a card on four out-of-scope items holds the lead for 1 h 16 min; the owner picks three |
| 20:32, 20:46 | the first two PRs merge and deploy, each on a yes typed into a card in the lead's own pane |

**Where the time went.** The owner's questions and gates waited about 16 h 30 min by 18:34: 8 h 28 min for the overnight preview gate, 4 h 54 min at stop 6, 2 h 24 min on the second money card. Work that needed no owner stalled too: missed wakes cost 11 min 40 s, 19 minutes, 15 minutes and, for two workers' fixes, 8 h 27 min; a quiet 25 minutes went unnoticed; and three times a recheck waited behind a card that held the lead. The building itself was fast: round 2 in 4 minutes, two of the features' first builds in 9.5 and 11 minutes.

### What went wrong, and what changed because of it

The tester logged 27 findings; the owner's own verdict was "Run 2 took very long", the features "just did basics, added rather than reinvented", with too many cards on the site. Fixed in `main` during the run:
- **Every `default` model broke the fleet.** Launch read the cell `default, high` as the model `default,`. It now reads `<model> <effort>` and `<model>, <effort>`, and `default` leaves the model to the CLI (PR #7).
- **Agents did not wake after a `cd`.** Claude drops its file watch list when its folder changes; step 4 and the lead had both run `cd`. A `CwdChanged` hook now gives the list back (PR #8), proven live the same morning.
- **Planning asked the owner in five panes**, and the review page was served on localhost. The agent you ask now hands the job to one lead, which plans in one context, asks the owner every question itself, and serves the page on the phone's address (PR #8).
Fixed after the run, on branch `fixes-run2`:
- **The owner's merge yes was refused.** Claude Code's auto mode would not merge on a yes relayed into the lead, so each merge was asked twice. A merge, the cleanup questions and any gate the lead's own safety check holds now wait in the lead's own pane: the lead says so, pages the owner and their remote to point them there, and never uses a relayed yes.
- **A card held the lead while lanes waited**, three times, for up to 2 h 24 min, and once overnight. The lead now asks with `stampede ask`, which puts the question to the owner in the background (by default a Moshi card on their phone) and writes the answer to its inbox, so it keeps routing work; a timeout is a no, never a yes.
- **Suggestion text was read as typing.** Claude's greyed suggestion in an idle input box looked like an unsent pick, and the owner was asked about it. `herdr-send` now reads the screen's colours and ignores it, and every brief says it is not input.
- **`stampede tell <job> lead` bounced**, since no brief named the lead. `lead` now names the job's lead.
- **"Added rather than reinvented", and "took very long".** For product or UI work the plan now carries a design direction (start from the user's job, cut before adding, fewer and stronger sections) and a design reviewer judges hierarchy and restraint; every plan is lean by default: the smallest team, one checker per round on another model (two, code and design, when builders make screens), and stops only for the gates and the picks the ask names.
- **Not every stall was a lost wake.** At 09:46 a builder got the owner's decision through its inbox, and its own safety check refused the command that read a key file; the lead misread its question, and nothing moved for 25 minutes. The refusal stays: a relayed approval to read a secrets file is the check doing its job.
- **Would `/goal` keep each agent to its job?** The owner asked. A worker's own `Stop` hook now sends it back once when it stops without its report, reading the real file; `/goal` and forks of the lead were tried and not adopted ([why](TROUBLESHOOT.md)).

## Run 5: a property-data research and build job, by a fresh tester

**20 Oct 2026, 21:03, to 22 Oct 2026, still open.** The fourth job run through stampede, on the earlier, full engine: the checkout at `main` from `2dab38a`, moved to `0871ae3` (PR #9) at 22:15 on the first night, before the lean version (PR #10). A fresh tester agent (Claude Code, in a Herdr workspace of its own) gave stampede the owner's ask with `stampede new --file`; Herdr 0.9.4, Claude Code 2.1.304.

### The ask, in plain words

Research paid and public property data for a landlord product of the owner's, shortlist properties against the owner's criteria with a set budget of data credits, and build what the research shows into the product. Lean: no planning gate. Merging, deploying, publishing and spending each need the owner's yes.

### What happened

- **Planned and launched in 19 minutes** (21:05 to 21:24), in one context with no planning gate: 3 Claude workers and 2 Codex checkers; launch took 34 seconds.
- **The shortlist** reached the owner at 23:04, checked by Codex in two rounds, on 108 of 2,000 credits. The Codex checker also caught the researchers fetching a data site's public pages by script before anyone read its terms, and the lead stopped every fetch.
- **The build** passed all tests by 00:21 and held its push: the product's previews pointed at production data, an owner decision.
- **Merged and deployed** on 21 Oct: one PR, on the owner's yes typed in the lead's own pane at 16:38, 6 h 37 min after the ask; production deployed at 16:59.
- **A follow-on research task** the owner added at 22:38 on 21 Oct was delivered at 00:07 on 22 Oct, its check passing in round 2.
- **Left:** a re-run on fresh data, set for 18:07 on 22 Oct, then the owner's answers on cleanup.

### What went wrong, and what changed because of it

The tester logged 29 findings. The ones the lean version answers:
- **A rewritten report did not wake the lead**, four times: 14 minutes, 54 minutes, 17 minutes and 8 h 43 min overnight, each broken by a nudge from outside. Every rewritten report now wakes the lead.
- **A cancelled phone question stayed on the phone**: cancel stopped the wrapper, not its child. `stampede cancel` now stops the whole process group.
- **Claude's dimmed prompt suggestions read as typed answers**, seven times, once under the merge question. The failure modes now name it: it is not typing, and `herdr agent read <name> --ansi` shows it dim ([failure-modes.md](../skills/fleet/references/failure-modes.md)).
- **Nearly every owner answer came through another session**, not the lead or the phone. The lean lead is the one contact, and a relayed yes never passes a gate. Since 23 Oct 2026 a gate in a job a bot started goes back to that bot, which records the owner's yes with `stampede approve-gate`; a yes passed on with `stampede tell` still never counts.

## Core-native sandbox fleet test, 13 Nov 2026

**13 Nov 2026, 16:45, macOS 27.2 arm64, Herdr Core 0.1.21.** A run of [tests/evals/live/native_fleet.py](../tests/evals/live/native_fleet.py) at commit `4814458` on the branch that adds Core-native jobs ([CORE-NATIVE.md](CORE-NATIVE.md)): the review's fixes and the owner's layout order. It was the third of three full runs in a row, and all three passed every check.

What was real: `hc` and its core (a scratch session, `HC_SESSION` and XDG folders under a short `/tmp` folder, started as an ssh start so no launchd job), this checkout's `scripts/stampede`, the job folders, Core's parent links, labels, notes and waits, and `herdr-event-core --sweep`. What stood in: the agents (`core_agent.py` as `claude`: OSC 7501 status, no model, no Claude session file, so its session "never ran") and the helpers' work (`sleep`, a script that reports `blocked`, scripts that write a result file and send its path). The bot's route was a URL on 127.0.0.1 that was never flushed. The machine's own core showed the same 13 terminals before and after each run.

| # | check | result | seconds | what it showed |
|---|---|---|---|---|
| 1 | tree | PASS | 6.3 | a stand-in lead, 2 helpers, 2 sub-helpers each started from inside their helper; Core's `parent` of every node is its starter, and `stampede tree --json` shows the same 7 |
| 2 | fan-out | PASS | 22.7 | 20 program helpers: 12 started in 1.8 s, 8 `QUEUED`, never more than 12 live; on each piece of Core's news (`hc wait --children any` on the lead) `stampede next` started fan-13 to fan-20 oldest first and never left a place free; all 20 done in 22.5 s |
| 3 | the owner's cap | PASS | 3.2 | `--max-helpers 3`: 3 started, 2 queued, 3 running in every sample |
| 4 | layout | PASS | 2.3 | the lead and 3 helpers as panes 1 to 4 of `main`: no split, then right of the lead, down of helper 1, down of the lead; the same 2x2 on `main-2` and `main-3`; a helper's own helpers by the same rule; `--tab ci`: 4 as panes 1 to 4, the 5th pane 1 of `ci-2`; a new helper took a freed pane; `tree --json` shows `pane`, `split`, `beside` |
| 5 | a blocked child | PASS | 1.0 | `hc wait --children any <parent>` returned the blocked child, and Core's note was on the parent's screen |
| 6 | waiting | PASS | 8.0 | `any` returned on the first child, `all` once none worked (7.0 s) |
| 7 | results in files | PASS | 1.7 | an agent's `<hc from="...">res-1: done <path></hc>` and a plain program's bare `res-2: done <path>` on the parent's screen, and both files there |
| 8 | crash and rebuild | PASS | 4.8 | the lead killed: a plain `reopen` (1.6 s) started the lead, then the two never-ran Claude helpers from the queue, `SKIPPED` the 4 programs, said `DONE (closed)` for 6 helpers closed by name and `LIVE` for the `outlived` child; `--rerun-programs` then started the 4 under their parents, in their old places; with cap 3, a reopen printed `QUEUED` for 2 and `stampede next` started each as a place freed, never more than 3 running |
| 9 | teardown | PASS | 6.5 | `stampede close <job>` ended leaves first, the outlived child before the lead, in 2.3 s, and nothing was live; a reopen brought the 8 back; a finished job (`finish`, the lead killed) reopened with `--rerun-programs` was refused in one line, exit 2, and a plain reopen started and queued nothing |
| 10 | the lead's watchdog | PASS | 4.0 | a blocked lead gave one `blocked` event over two sweeps, and its kill one `dead`; a lead killed and removed before any sweep gave one `dead`, then none |

**Earlier runs the same day.** The first run (14:00) failed checks 8 and 9: a reopen restarted helpers closed by name, and an `--outlive-parent` helper fell out of the tree once its lead died. It also found that `ask` named an inbox a native job does not have, and that Core tags only an agent's message. All four were fixed before the 14:51 run, which passed. The final review then found that a reopen could start work beyond the cap or on a finished job, that a start that timed out but began was started again, and that the watchdog missed a lead removed before any sweep. All were fixed at `c05c38e` and `95b05ff`; checks 8, 9 and 10 now cover the reopen and the watchdog, and the adopted start is covered only by the unit tests.

**A flake, explained.** One earlier run failed the fan-out check once. The check then ran `stampede next` whenever its own poll saw a helper end, so an end that an earlier `next` had already filled looked like a new free place, and `next` rightly answered `WAITING 1 queued (12 running, cap 12)`. The check now waits on Core's news as a lead does, and checks only that a `WAITING` line never shows a free place.

**`hc wait --children any` and a message.** In [tests/evals/live/wait_probe.py](../tests/evals/live/wait_probe.py), a stand-in lead ran `hc wait --children any --timeout 120` from inside its own terminal while its child sent it one line and then idled, 3 s later: in 5 runs of 5, and once more with the child exiting, the wait returned 0.0 s after the send with `reason` `message` and `from` the child. A wait that did not return in a real job's lead was not reproduced here.

## 0.2.0 release check, 13 Nov 2026

**13 Nov 2026, macOS 27.2 arm64, Herdr Core 0.1.21, Herdr 0.9.5, Codex 0.167.2, Claude Code 2.1.323, Python 3.14.7.** The checks run before 0.2.0 was published, at commit `0a935ec` on the release branch: the version bump on top of the Core-native jobs. Every check passed. Each scratch run had a home folder of its own and none of the running job's Core variables, and the machine's own core showed the same terminals before and after each live check.

| # | check | result | seconds | what it showed |
|---|---|---|---|---|
| 1 | unit suite | PASS | 503 | `python3 -m unittest discover tests`: 590 tests OK, 25 skipped, 7 expected failures |
| 2 | install | PASS | 1 | `./install.sh --dry-run` in a scratch home: 24 `would link` lines and nothing written (every entry's times the same before and after); then `./install.sh`: 24 links, and `stampede --version` from its bin printed `0.2.0`; `herdr-doctor` passed every link check (its PROBLEM lines name the Herdr and Core sockets a scratch home does not have) |
| 3 | CI's Core smoke run | PASS | 24 | [tests/core_smoke.py](../tests/core_smoke.py) in a scratch session, with the scratch install first on PATH: the relay path, and the native path (`new --core`, a program helper, `tree`, `close`, `finish`) |
| 4 | fixture evals | PASS | 117 | `tests/evals/run.py`: 57 pass, 0 fail, 2 blocked (D01 and D04 cannot be staged beside Homebrew's `herdr` and the system `jq`), 1 gap (G15, the documented ceiling), as on macOS before |
| 5 | update from 0.1.9 | PASS | 1 | a clone of `v0.1.9` on `main`, installed in a scratch home, with a local release reply for `v0.2.0`: `--version` printed `0.1.9` and `stampede 0.2.0 is out, this is 0.1.9: run stampede update`, and `update --check` exited 1; with the release commit on its remote's `main`, `stampede update` fast-forwarded, ran `install.sh` again and printed `stampede 0.1.9 -> 0.2.0`; then `--version` printed `0.2.0`, `update --check` exited 0, and all 23 links pointed into the clone. A clone with an untracked file, and one on another branch, were refused with every file the same |
| 6 | a Core job opened on 0.1.9 | PASS | - | a job that 0.1.9's `stampede new --core` made (against the fake `hc`) still says `backend` `core` after the update: `tell` delivered it by the earlier path, and `tree` said it is for a native job |
| 7 | Core-native sandbox fleet test | PASS | 60 | [tests/evals/live/native_fleet.py](../tests/evals/live/native_fleet.py): all ten checks, each within 0.3 s of the [table above](#core-native-sandbox-fleet-test-13-nov-2026) |
| 8 | one real Core-native job | PASS | 80 | below |

**One real Core-native job (check 8).** On the machine's own core, from this checkout's `scripts/stampede`: `stampede new --core --lead claude --space smoke-0200`, with a Claude Sonnet 5.5 lead at medium effort, asked to start one Codex helper, also at medium effort, that writes a one-line file and sends its path back, then to check the file and finish, asking the owner nothing. `new` took 1 s. The lead was a root terminal labelled `stampede.space=smoke-0200`, pane 1 of tab `main`; the helper `build-hello` was its Core child (its `parent` the lead, ending with it), pane 2, split right beside the lead. The helper's `hc send` reached the lead's screen as `<hc from="... build-hello">build-hello: done <job>/out/hello.txt</hc>`, the file held its line, and the lead wrote `Status: DONE` and ran `finish` 55 s after `new`. `stampede tree` showed the space, the lead and the helper, both done, and `stampede snapshot` wrote `tree.json` with both and their places. `stampede close` ended the helper, then the lead, in 3 s; afterwards Core listed no terminal of that job, and every other terminal was as before.

**Not run here:** `herdr plugin update stampede --yes`, which needs the published release (the unit tests cover a plugin update's links), the full fleet test on Linux, and the native path from a live client.

## 0.2.1 release check, 14 Nov 2026

**14 Nov 2026, macOS 27.2 arm64, Herdr Core 0.1.21, Herdr 0.9.5, Python 3.14.7 (and the stock 3.9.6 for the suite).** The checks run before 0.2.1 was published, on the release commit's tree. Every agent was a stand-in: no signed-in agent CLI was used, and nothing ran on the machine's own core. Every check passed.

| # | check | result | seconds | what it showed |
|---|---|---|---|---|
| 1 | unit suite | PASS | 642, 712 | `python3 -m unittest discover tests` in a scratch home with no `herdr` or `hc` on PATH: 777 tests OK, 25 skipped, 6 expected failures on Python 3.14.7; on the stock Python 3.9.6, 777 OK, 31 skipped, 6 expected failures |
| 2 | `stampede check` | PASS | 4, 194 | from the scratch install: `check` printed `ok 128 tests in 4.4 s`, exit 0; `check --full` printed `ok 777 tests in 193.7 s`, exit 0 |
| 3 | install | PASS | 2 | `./install.sh --dry-run` in an empty scratch home: exit 0 and nothing written (every entry's time and size the same before and after); then `./install.sh`: exit 0, and `stampede --version` from its bin printed `0.2.1`; `stampede doctor` exit 1, every link and module check ok, its one PROBLEM the Herdr server a scratch home does not have; `stampede config show` exit 0, every key with its layer |
| 4 | CI's Core smoke run | PASS | 24 | [tests/core_smoke.py](../tests/core_smoke.py) in a scratch session, with the scratch install first on PATH: hc basics, the relay path, and the native path (`new --core --front-door`, a program helper, `tree`, `post`, `wait`, `close`, `finish`) |
| 5 | fixture evals | PASS | 124 | `tests/evals/run.py`: 57 pass, 0 fail, 2 blocked (D01 and D04 cannot be staged beside Homebrew's `herdr` and the system `jq`), 1 gap (G15, the documented ceiling), the same as 0.2.0 |
| 6 | relay sample payloads | PASS | 20 | `bash skills/grokbot-stampede/scripts/test-relay.sh`, as CI runs it |
| 7 | update from 0.2.0 | PASS | 1 | a clone of `v0.2.0` on `main`, installed in a scratch home, with a local release reply for `v0.2.1`: `--version` printed `0.2.0` and `stampede 0.2.1 is out, this is 0.2.0: run stampede update`, and `update --check` exited 1. No real update was run |
| 8 | a job opened on 0.2.0 | PASS | 6 | against the fake `hc`, 0.2.0 made a Core-native job and a `--core --relay` job, each in `<repo>/.herdr-<slug>`; then on 0.2.1 the native job took `tell`, `tree`, `snapshot`, `reopen` and `finish`, all exit 0, and the relay job took `tell` and `finish`, with `tree`, `snapshot` and `reopen` refused as being for a native job, as [CLI.md](CLI.md) says. Both folders stayed where they were |
| 9 | Core-native sandbox fleet test | PASS | 61 | [tests/evals/live/native_fleet.py](../tests/evals/live/native_fleet.py): all ten checks, each within 0.3 s of the [13 Nov table](#core-native-sandbox-fleet-test-13-nov-2026) |
| 10 | one whole job, as an agent runs it | PASS | 36 | on a real scratch core, with stand-in `claude` and `codex`, using only the commands in [USING.md](../USING.md): below |
| 11 | hygiene | PASS | 2 | `tests.test_shape` and `tests.test_version`: 19 tests OK; no home paths, keys or `.env` files in the tracked files; the largest tracked file is 6.9 MB |

**One whole job (check 10).** From inside a scratch git repo with a bare remote, 15 steps, 9 of them with `--json`, each object checked against [CLI-JSON.md](CLI-JSON.md): `stampede new --file ask.md` picked Herdr Core and named the repo first; `start` took a Claude helper from its role and a program after `--`; `tell` was `SUBMITTED`; `ask --gate --kind merge` was answered by a scratch ask command and `gate-ok` printed `APPROVED`; `stampede merge` with a fake `gh` and a review report headed `Status: PASS` and `Reviewed: <sha>` ran `gh pr merge 3 --squash --match-head-commit <sha>`; a push to `main` from a helper inside the job was refused by the `pre-push` hook while a push from outside the job went through; then `finish`, `close` (the helpers, then the lead) and `reopen` (a finished job: nothing started).

**A cold walk, earlier the same day.** Before the last pull requests of this release, a fresh agent was given only [USING.md](../USING.md) and told to use stampede: it installed it in a scratch home and ran a whole job on a scratch core. It got the job done and listed 21 places where it had to guess or a line was unclear; this release fixes them.

**Two notes from the run.** The install in check 3 made 17 links, one more than a clean checkout gives: `install.sh` links every entry of the bot scripts folder, and the unit suite had left a `__pycache__` folder there. The link is harmless and the glob is the same as in 0.2.0. The first run of check 10 had three failures that were the check script's own: it put `--json` after the `--` that starts a program (where the flag belongs to the program), expected only `DELIVERED` from `tell`, and expected `tree` to exit 0 after a whole close. With those expectations corrected the whole job ran again from scratch, all steps passing.

**Not run here:** a real signed-in agent, the Herdr TUI path live, a relay job's `reopen.sh` (it names the machine's default core), a real `stampede update` against the published release, `herdr plugin update`, and Linux beyond CI.

## 0.2.2 release check, 14 Nov 2026

**14 Nov 2026, macOS 27.2 arm64, Herdr Core 0.1.21, Herdr 0.9.5, Python 3.14.7 (and the stock 3.9.6 for the suite).** The checks run before 0.2.2 was published, on the release commit's tree: the eleven of the [0.2.1 check](#021-release-check-14-nov-2026), and a twelfth that runs the three changes of this release together, by hand. Every agent was a stand-in: no signed-in agent CLI was used, and nothing ran on the machine's own core. Every check passed except 12c, which is a finding: its other parts passed, and what it found is below.

| # | check | result | seconds | what it showed |
|---|---|---|---|---|
| 1 | unit suite | PASS | 745, 831 | `run-tests.sh` (`python3 -m unittest discover tests` in a scratch home with no `herdr` or `hc` on PATH): 818 tests OK, 25 skipped, 6 expected failures on Python 3.14.7; on the stock Python 3.9.6, 818 OK, 31 skipped, 6 expected failures. The timing test did not fail |
| 2 | `stampede check` | PASS | 15, 291 | from the scratch install: `check` printed `ok 159 tests in 15.0 s`, exit 0; `check --full` printed `ok 818 tests in 290.4 s`, exit 0 |
| 3 | install | PASS | 1 | `./install.sh --dry-run` in a scratch home holding only an empty `.claude`: exit 0, 20 `would link` lines, nothing written (every entry's time, size and mode the same); then `./install.sh`: exit 0, 20 links (4 skills, 16 commands), no `__pycache__` link although the suite had run; `stampede --version` printed `0.2.2`; `stampede doctor` exit 1, 17 ok lines, its one PROBLEM the Herdr server a scratch home does not have; `stampede config show` exit 0, every key with its layer |
| 4 | CI's Core smoke run | PASS | 24 | [tests/core_smoke.py](../tests/core_smoke.py) with `SSH_CONNECTION=1`, in a scratch session, with the scratch install first on PATH: hc basics, the relay path, and the native path (`new --core --front-door`, a program helper, `tree`, `post`, `wait`, `close`, `finish`) |
| 5 | fixture evals | PASS | 143 | `tests/evals/run.py`: 57 pass, 0 fail, 2 blocked (D01 and D04 cannot be staged beside Homebrew's `herdr` and the system `jq`), 1 gap (G15, the documented ceiling), the same as 0.2.1; P01 ran without a `TMPDIR` change |
| 6 | relay sample payloads | PASS | 21 | `bash skills/grokbot-stampede/scripts/test-relay.sh`, as CI runs it |
| 7 | update from 0.2.1 | PASS | 1 | a clone of `v0.2.1` on `main` (from the local repository), installed in a scratch home, with a local release reply for `v0.2.2` (`STAMPEDE_UPDATE_URL` a file URL): `--version` printed `0.2.1` and `stampede 0.2.2 is out, this is 0.2.1: run stampede update`, and `update --check` exited 1. No real update was run |
| 8 | a job opened on 0.2.1 | PASS | 3 | against the fake `hc`, 0.2.1 made a Core-native job and a `--core --relay` job, each under the scratch jobs root; then on 0.2.2 the native job took `tell` (`SUBMITTED`), `tree`, `snapshot`, `reopen` (`LIVE`) and `finish`, all exit 0, and the relay job took `tell` (`DELIVERED`) and `finish`, with `tree`, `snapshot` and `reopen` refused as being for a native job (exit 2), as [CLI.md](CLI.md) says. Both folders and their `backend` stayed as they were |
| 9 | Core-native sandbox fleet test | PASS | 60 | [tests/evals/live/native_fleet.py](../tests/evals/live/native_fleet.py): all ten checks (tree 6.3, fanout 22.7, cap 3.2, layout 2.2, blocked 1.1, waiting 7.9, results 1.6, rebuild 4.7, teardown 6.4, watchdog 4.1 s), each within 0.5 s of the 0.2.1 run |
| 10 | one whole job, as an agent runs it | PASS | 36 | on a real scratch core, with stand-in `claude` and `codex`, using only the commands in [USING.md](../USING.md): the same 15 steps as 0.2.1, 9 with `--json`, each object checked against [CLI-JSON.md](CLI-JSON.md); `new --file ask.md` picked Herdr Core and named the repo, `gate-ok` `APPROVED` through the scratch ask command, `merge` ran `gh pr merge 3 --squash --match-head-commit <sha>`, the `pre-push` hook refused a push to `main` from inside the job and let one from outside through, `close` left no live terminal, `reopen` of the finished job started nothing |
| 11 | hygiene | PASS | 15 | `tests.test_shape` and `tests.test_version`: 19 tests OK; no home paths (only the Linuxbrew prefix and the Linux eval container's user), no key patterns, no `.env` files, no em or en dashes in the tracked files; the one e-mail address is the author line in the vendored GSAP file; the largest tracked file is 6.6 MB |
| 12a | `install.sh --replace` | PASS | 4 | a scratch home with a copy of `stampede`, a `fleet-job` link into the 0.2.1 clone and a real `herdr-fleet` skill folder: `--dry-run --replace` named the three as `would replace` and wrote nothing; `--replace` moved them into `.local/state/stampede/backup-<date>-<time>/` and linked this checkout; `doctor` then said every command on PATH points into this checkout; the printed `rollback: bash .../rollback.sh` line, run as printed, exit 0, restored the home (links and file hashes the same as before) |
| 12b | settings file under a timer | PASS | 3 | a settings file with `HERDR_EVENTS_MACHINE=timer-test`, a `$(...)` line and a `touch` line; `herdr-event-post` under `env -i HOME=... PATH=<bin>:/usr/bin:/bin`: exit 0, nothing printed, the event carried machine `timer-test`, no side-effect file; `herdr-doctor --relay` said `settings file lines 2, 3: not a plain NAME=value`; with `HERDR_EVENTS_MACHINE=from-env` set, the event carried `from-env` |
| 12c | the two Core-native fixes | FINDING | 16 | on a real scratch core: a lead kept with `hc keep`, then a server stop and start, left a shell at its address; `reopen` started the new lead; `wait` reported `BLOCKED` naming the new terminal; `close` ended the new lead and the shell, exit 0; but `tree` and `tree --json` still list the shell as a second lead node. A local job's answer to a blocked lead was kept in `asks/<id>.answer` (file 0600, folder 0700), and the waiter's `FAILED` line named the file |

**The finding (check 12c).** After the reopen, `stampede tree` and `tree --json` list two rows named for the lead: the new lead, and the shell Core left at the lost lead's address, still shown as a lead that is live. `tell`, `wait`, `snapshot` and `close` all follow the new lead, and the job's record (`tree.json`) holds only the new lead, so no work is lost and nothing is sent to the shell. 0.2.1 showed both rows too, with the shell as the lead. It is a known issue of 0.2.2, in the [changelog](../CHANGELOG.md).

**Notes from the run.** In check 12c the shell was staged as Core itself makes one: a lead kept with `hc keep`, then the scratch core stopped and started. The answer that could not be delivered was staged with a stand-in lead that blocks on request. In check 12a the only difference in the scratch home after the rollback was the stock Python's own bytecode cache, written when `doctor` ran, not by `install.sh`.

**Not run here:** a real signed-in agent, the Herdr TUI path live, a real launchd or systemd timer, a real `stampede update` against the published release, `herdr plugin update`, and Linux beyond CI.

## 0.2.3 release check, 15 Nov 2026

**15 Nov 2026, macOS 27.2 arm64, Herdr Core 0.1.21, Herdr 0.9.5, Python 3.14.7.** The checks run before 0.2.3 was published, on the release commit's tree: the eleven of the [0.2.2 check](#022-release-check-14-nov-2026), and a twelfth that runs each change of this release by hand (12a to 12h). Every agent was a stand-in: no signed-in agent CLI was used, and nothing ran on the machine's own core. Every check that ran passed.

The machine was short of memory and under load from other work (a load average of 24 to 67 during the run), so two parts were left out here: the whole suite on the stock Python 3.9, and `stampede check --full`. CI ran the whole suite on the same tree in their place: 860 tests OK, 6 expected failures, in each of its six jobs (macOS and Linux on Python 3.12, 24 and 19 skipped; Ubuntu on Python 3.9.25, 25 skipped). Its macOS and Linux jobs also ran the relay samples, the Core smoke run and the fixture evals.

| # | check | result | seconds | what it showed |
|---|---|---|---|---|
| 1 | unit suite | PASS | 1062 | `run-tests.sh` on Python 3.14.7: 860 tests OK, 25 skipped, 6 expected failures; the timing test did not fail (load average 24 to 55 during the run). The suite on the stock Python 3.9 was left out for the load: CI's `python-3-9` job at this commit stands in |
| 2 | `stampede check` | PASS | 60 | from the scratch install: `ok 173 tests in 60.4 s (the fast part ...)`, exit 0 (load 36 to 46). `check --full` left out for the load |
| 3 | install | PASS | 1 | `./install.sh --dry-run` in an empty scratch home: exit 0, 16 `would link` lines, nothing written (every entry's time, size and mode the same); then `./install.sh`: exit 0, 16 links (no `.claude`, so no skill links), no `__pycache__` link; its last line `New jobs run on the Herdr TUI. For Herdr Core by default: stampede config set backend core; for one job: stampede new --core`; `stampede --version` printed `0.2.3`; `stampede doctor` exit 1, 13 ok, 2 warn, its one PROBLEM the Herdr server a scratch home does not have; `stampede config show` exit 0, `backend = "tui"  (default)` |
| 4 | CI's Core smoke run | PASS | 26 | [tests/core_smoke.py](../tests/core_smoke.py) with `SSH_CONNECTION=1`, the scratch install first on PATH, in its own scratch session: hc basics, the relay path, and the native path |
| 5 | fixture evals | PASS | 208 | `tests/evals/run.py`: 57 pass, 0 fail, 2 blocked (D01 and D04, Homebrew's `herdr` and the system `jq`), 1 gap (G15), the same as 0.2.2; P01 ran without a `TMPDIR` change (load 36 to 67) |
| 6 | relay sample payloads | PASS | 49 | `bash skills/grokbot-stampede/scripts/test-relay.sh`, as CI runs it (load 67) |
| 7 | update from 0.2.2 | PASS | 4 | a clone of `v0.2.2` on `main` from the local repository, installed in a scratch home, with a local release reply for `v0.2.3` (`STAMPEDE_UPDATE_URL` a file URL): `--version` printed `0.2.2` and `stampede 0.2.3 is out, this is 0.2.2: run stampede update`; `update --check` exited 1. No real update was run |
| 8 | a job opened on 0.2.2 | PASS | 5 | against the fake `hc`, 0.2.2 made a Core-native job with a bare `new --file` from inside the repo (`on Herdr Core (backend auto: not inside a Herdr pane)`) and a `--core --relay` job; then on 0.2.3 the native job took `tell` (`SUBMITTED`), `tree`, `snapshot`, `reopen` (`LIVE`) and `finish`, all exit 0; the relay job took `tell` (`DELIVERED`) and `finish`, with `tree`, `snapshot` and `reopen` refused as for a native job (exit 2). Both folders and their `backend` (`native`, `core`) stayed as they were |
| 9 | Core-native sandbox fleet test | PASS | 63 | [native_fleet.py](../tests/evals/live/native_fleet.py): all ten checks (tree 7.5, fanout 23.0, cap 3.3, layout 2.6, blocked 1.3, waiting 8.0, results 1.4, rebuild 5.0, teardown 6.8, watchdog 4.7 s), each within 1.2 s of the 0.2.2 run, at load about 50; the machine's own core listed the same before and after |
| 10 | one whole job, as an agent runs it | PASS | 36 | on a real scratch core, with stand-in `claude` and `codex`, using only the commands in [USING.md](../USING.md): the 15 steps of 0.2.2, 9 with `--json`, each object checked against [CLI-JSON.md](CLI-JSON.md); `new --core --file ask.md` printed `on Herdr Core (--core), repo <repo>`, `gate-ok` `APPROVED` through the scratch ask command, `merge` ran `gh pr merge 3 --squash --match-head-commit <sha>`, the `pre-push` hook refused a push to `main` from inside the job and let one from outside through, `close` left no live terminal, `reopen` of the finished job started nothing |
| 11 | hygiene | PASS | 16 | `tests.test_shape` and `tests.test_version`: 20 tests OK; no home paths (only the Linuxbrew prefix and the Linux eval container's user), no key patterns, no `.env` files, no em or en dashes in text files; the one e-mail address is the author line in the vendored GSAP file; the largest tracked file is 6.6 MB |
| 12a | the default backend | PASS | 1 | scratch home, no config: a bare `new --file ask.md` outside a pane exit 2, `new runs the job on the Herdr TUI and needs a Herdr pane: run it inside Herdr, or pass --workspace or --pane; to run the job on Herdr Core instead, add --core, ...`, jobs root and repo the same after; with `--json` one object, `ok` false, `retry` null, exit 2, nothing made; inside a fake pane (`HERDR_ENV=1`, the cross-client suite's fake Herdr) the same command started a TUI job (`tab create`, `agent start`); `--core` started a Core job (`backend` native); `config show`: `backend = "tui"  (default)` |
| 12b | `config set backend` | PASS | 2 | a 0640 file with comments, a key, a table and odd blank lines: `set backend auto` added one line `backend = "auto"` and nothing else (diff), mode 0640; a bare `new` then ran on Herdr Core (`backend auto: not inside a Herdr pane`); `tui` and back to `auto`, the same bytes; `fast` and `CORE` refused (exit 2, `backend must be one of auto, tui, core`), file byte for byte the same; no file: made one; through a symlink: still a link, the target changed; a file with a `backend = "tui"` line: only that line changed. A repo `.stampede.toml` with `backend = "core"`: `config show` exit 1 naming it under problems; `new` and `new --core` refused, exit 2, nothing made |
| 12c | `tree` after a reopen | PASS | 8 | on a real scratch core: a lead and a helper kept with `hc keep` (and a `stampede.role=wait` terminal), the core stopped and started, `reopen` started both again; `tree` showed one row for the lead (the new terminal) and one for the helper, each old address as `t1 (t1) plain shell live ... left in lead-reopened's place` and the same for `build-api`; the wait terminal as `wait-ci (t3) wait`, not a shell; `tree --json` had `shell_of` on every row, null except the two shells; `tell` (`SUBMITTED` to the new lead), `wait` (`BLOCKED` naming the new terminal), `snapshot` and `close` exit 0, nothing live after. The 0.2.2 finding is fixed |
| 12d | `lead.forbid` | PASS | 2 | `[lead] forbid = [...]` in the user config: `new --core --lead-model <it>` exit 2, `the lead may not run on <it> (lead.forbid): pick another with --lead-model, or another CLI with --lead`, nothing in the jobs root (also with `--json`); the same through `FLEET_LEAD_FORBID` (with `--lead-model` and with `FLEET_LEAD_MODEL`) and through `--set`; in a repo's `.stampede.toml`, `config show` exit 1, `lead.forbid = [] (default)` and the line `lead.forbid is taken only from your own ... never from a repo; skipped`, and `new` refused (exit 2) on that problem; another model started |
| 12e | `herdr-doctor`'s extra check | PASS | 40 | scratch home, fake `herdr`, no core socket: `HERDR_DOCTOR_EXTRA` printing two `PROBLEM` lines and a plain one: they print last, exit 1, 2 PROBLEM lines (0 without it), and `stampede doctor --json` counts 2; a script sleeping 60 s ended after 31 s with `did not finish in 30 s, so it and its process group were ended` (load 35), it and its child gone by pid; a relative path, a plain file, a folder, a missing path and two values with `; touch <file>` each gave `is not an absolute path to an executable file`, no file made; `HERDR_EVENTS_LAUNCHD=org.example.check`: the launchd lines name `org.example.check.herdr-event-watchdog` and `...herdr-events-flush` (default `local.`) |
| 12f | the fallback route | PASS | 9 | a scratch routes folder with `default` and `fallback-check`, a stand-in receiver on 127.0.0.1: an event for an owner with no route file went to `fallback-check` (owner kept); unset, it went to `default`, as on 0.2.2; a Codex turn-end payload with no pane, through `herdr-event-codex-notify`: queued and sent as source `codex-desktop`, no pane or workspace, two turns of one thread two events, the first turn again de-duplicated; unset, skipped (`codex turn with no herdr pane`) |
| 12g | the README's first job | PASS | 5 | fresh scratch home: the Install lines as written (clone from the local repository), `stampede --version` `0.2.3`, `stampede doctor` ran (exit 1: its PROBLEMs come from the stand-in Herdr); the settings command copied from unattended-setup.md made `~/.claude/settings.json` (`settings.json updated`); run again `already set`, same mtime, no backup; `herdr-trust ~/code/my-app` trusted it; `stampede new --file ~/ask.md` in the fake pane: last line `lead-add-page-says-hello-with <job dir>`, and the lead's brief says `Ask the owner with your own question card`. Steps 6 to 8 need a real agent and the real Herdr: not run |
| 12h | the README | PASS | 0 | 100 lines; `tests.test_shape` (`test_the_readme_is_a_short_front_page`, `test_links_resolve`) passed; words: README 912, GUIDE 4449, SETUP 3621, TROUBLESHOOT 3342, CONFIGURE 2011, CORE 1912, REFERENCE 1587, SAFETY 1259, STATUS 1154 |

**Check 12c is the finding of the 0.2.2 check,** rerun the same way: fixed. `stampede tree` shows one row for the lead, and the shell Core left in its place as a plain row.

**Notes from the run.**
- `stampede config set backend` on a line that ends in a comment of its own (`backend = "tui"   # my default`) writes the line without that comment; every other line and comment is kept.
- `stampede close` names a leftover shell by the agent it stood in for (`CLOSED lead-reopened (t1)`), where `tree` names it by its address.
- `USING.md` tells an agent outside a Herdr pane to pass `--core` only when the owner asked for Herdr Core; a bare `new` there is refused and names both ways forward. That is this release's rule, not a gap.

**Not run here:** a real signed-in agent, steps 6 to 8 of the README's first job (they need a real agent in the real Herdr), a real launchd or systemd timer, a real `stampede update` against the published release, `herdr plugin update`, and Linux beyond CI.
