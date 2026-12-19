<h1 align="center">stampede</h1>

<p align="center">Stop driving AI agents turn by turn. Give stampede one big task, and a team of agents does it on your computer while you watch and decide.</p>

<p align="center">
  <a href="https://github.com/vib-z/stampede/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/vib-z/stampede/actions/workflows/ci.yml/badge.svg"></a>
  <a href="CHANGELOG.md"><img alt="Version 0.3.1" src="https://img.shields.io/badge/version-0.3.1-black"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black"></a>
</p>

<p align="center"><img src="assets/demo.gif" alt="Demo, a drawn mock-up: one ask, add a pricing page with three plans, goes to stampede in Herdr. A Claude Code lead plans it and starts three workers in panes beside it: claude-w builds, codex-w reviews, cursor-t writes the tests. cursor-t asks which plan is the default and the lead answers. The review passes, then a gate asks before the merge, the owner says yes, and the lead reports back." width="760"></p>

<p align="center"><sub>A mock-up of a job in Herdr, drawn in HTML, 8 Dec 2026. <a href="docs/GUIDE.md#use-one-job-start-to-finish">Follow a real Herdr job, command by command</a>.</sub></p>

## What it is

You write what you want once, in your own words, and hand it to stampede.
One AI agent (a program that writes and runs code for you), called the lead, turns it into a plan, a written brief for each helper, a review and a report.
It runs Claude Code, Codex and Cursor in [Herdr](https://herdr.dev), an app that shows each agent in its own pane (a box in the window), so you can watch. [Rex](docs/REX.md) works too, as a preview.
The lead brings in more agents only when that helps, and comes back to you only with real questions. By default, nothing is merged, sent or spent until you say yes.

## What you need

- A Mac or a Linux computer.
- [Herdr](https://herdr.dev/docs/install/) 0.9.4 or later.
- [Claude Code](https://code.claude.com/docs/en/setup), signed in: it leads the job by default.
- Python 3.9 or later.
- git, jq and curl, three small tools for the terminal.
- Optional: [Codex](https://developers.openai.com/codex/cli), to work beside the lead or [lead a job](docs/GUIDE.md#use-one-job-start-to-finish). Any agent can lead; Claude and Codex are recommended.
- Optional: [Rex](docs/REX.md) 0.1.0-preview.25 or later, a terminal app with panes, for jobs (a preview). On Linux, start its server. stampede [finds its CLI](docs/REX.md#the-rex-cli) off `PATH`.

Also optional: a [phone bot](docs/GUIDE.md#front-doors) that starts jobs, [Herdr Core](docs/CORE.md), another way to run jobs, and [pstack](docs/GUIDE.md#works-well-with) for coding jobs.
The versions we tested: [docs/SETUP.md](docs/SETUP.md#what-you-need).

## Install

Open a terminal (the app where you type commands), with Herdr open, and run these lines one at a time:

```bash
herdr plugin install vib-z/stampede    # shows a preview and asks y/N
export PATH="$HOME/.local/bin:$PATH"   # add this line to your shell profile too
stampede --version                     # 0.3.1
stampede doctor
```

The first line installs stampede as a Herdr plugin, an add-on that Herdr installs and manages.
The `export` line lets your terminal find its commands. To keep it, add it to your shell profile, a settings file your terminal reads when it opens: `~/.zshrc` on a Mac, `~/.bashrc` on Linux.
`stampede doctor` checks everything. Each line says `ok`, or names a problem and how to fix it.
To install from a copy of the code instead: `git clone https://github.com/vib-z/stampede.git ~/stampede`, then `~/stampede/install.sh`.
The full install, updating, and a prompt that has your agent install it for you: [docs/SETUP.md](docs/SETUP.md) and [the website](https://vib-z.github.io/stampede/#start).

## Your first job

1. Once per computer, run `stampede setup` to save [your preferences](docs/SETUP.md#your-preferences). Then do the [one-time settings](docs/SETUP.md#unattended-agents), so the lead can start agents.
2. Your project must use git, a tool that keeps the history of your files, inside `~/code` ([the default](docs/CONFIGURE.md)). Once per project, run `herdr-trust ~/code/my-app` with its folder.
3. Write what you want in a file outside the project, such as `~/ask.md`, or [start with a screen recording](docs/GUIDE.md#start-with-a-screen-recording).

   ```text
   Add a page that says hello, with a test.
   Have a second agent check the work.
   ```
4. Open Herdr: type `herdr` in a terminal. In its pane, go to your project with `cd ~/code/my-app`.
5. Start the job:

   ```bash
   stampede new --file ~/ask.md
   ```

   The last line it prints names the lead and the job's folder. To run the job in [Rex](docs/REX.md) instead, add `--rex`.
6. A new tab named `lead` appears, with the lead agent in it. Click it to watch. The lead writes a plan, then starts work. Each extra agent it brings in gets a pane of its own.
7. If the lead needs you, a question appears in its tab. Pick or type your answer there. With [Moshi](remote/moshi.md), a phone app, set up, a Herdr job's questions reach your phone too.
8. At the end, the lead writes a short report in its tab. Then it asks whether to close the job. By default, nothing closes until you say yes.

The same job, command by command: [the guide](docs/GUIDE.md#use-one-job-start-to-finish). If something goes wrong: [docs/TROUBLESHOOT.md](docs/TROUBLESHOOT.md).

## How it keeps you safe

- By default, you give your yes before each of these: a merge (adding the work to your project's main code), a push (an upload) to main or another shared branch,
  a deploy (putting it live), publishing, sending messages, spending money, and closing panes, tabs or a workspace.
- A merge takes only the exact version of the code that a reviewer passed.
- Agents never close anything the job did not start.
- By default, agents do small steps without asking you each time. Their agent program's own safety checks stay on.
- Without asking, agents may push the job's own branch (a separate copy of your code) and open a draft pull request (a proposed change, not yet accepted).

Every rule, and who records your yes: [docs/SAFETY.md](docs/SAFETY.md).

## Read more

- [The guide](docs/GUIDE.md): how a job flows, what stampede works with, one job command by command, and every way to start one.
- [Setup](docs/SETUP.md): the full install, updating, the one-time settings and uninstalling.
- [Herdr Core](docs/CORE.md) and [Rex](docs/REX.md): how to run a job on Herdr Core, without Herdr's tabs and panes, or on Rex, a preview. Jobs use them only when you ask.
- [Safety](docs/SAFETY.md): every step that needs your yes, and what the code holds.
- [Configure](docs/CONFIGURE.md): every setting and its default, such as effort (how hard an agent thinks): extra high for the lead, medium for the others, and how to change both.
- [Dashboard](docs/DASHBOARD.md) shows your jobs in [Faceplate](https://github.com/vib-z/faceplate), stampede's companion project. Request a job board with `stampede new --file ask.md --dashboard`.
- [Troubleshoot](docs/TROUBLESHOOT.md): each message you may see, its fix, and the FAQ.
- [Reference](docs/REFERENCE.md): every command and script with its exit codes, how the code is laid out, every doc, and the credits.
- [Status and roadmap](docs/STATUS.md): what works, how it was tested, and what comes next. An agent reads [USING.md](USING.md) before it runs a job.
- [Changelog](CHANGELOG.md) and [Contributing](CONTRIBUTING.md): what each version shipped, and how to help and run the tests.
- [License](LICENSE): MIT. Made by [vib-z](https://github.com/vib-z) ([@vib_z on X](https://x.com/vib_z)).
- More from the creator: [faceplate](https://github.com/vib-z/faceplate), [tremor](https://github.com/vib-z/tremor) and [herdr-layouts](https://github.com/vib-z/herdr-layouts).
