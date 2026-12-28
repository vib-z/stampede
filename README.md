<h1 align="center">stampede</h1>

<p align="center">stampede helps AI agents work together on a task on your computer.</p>

<p align="center">
  <a href="https://github.com/vib-z/stampede/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/vib-z/stampede/actions/workflows/ci.yml/badge.svg"></a>
  <a href="CHANGELOG.md"><img alt="Version 0.3.2" src="https://img.shields.io/badge/version-0.3.2-black"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black"></a>
</p>

<p align="center"><img src="assets/demo.gif" alt="Demo, a drawn mock-up: one ask, add a pricing page with three plans, goes to stampede in Herdr. A Claude Code lead plans it and starts three workers in panes beside it: claude-w builds, codex-w reviews, cursor-t writes the tests. cursor-t asks which plan is the default and the lead answers. The review passes, then a gate asks before the merge, the owner says yes, and the lead reports back." width="760"></p>

<p align="center"><sub>A mock-up of a job in Herdr, drawn in HTML, 8 Dec 2026. <a href="docs/GUIDE.md#use-one-job-start-to-finish">Follow a real Herdr job, command by command</a>.</sub></p>

## What it is

Describe the job in a file or ask in a [chat that starts jobs for you](docs/GUIDE.md#front-doors), called a front door.
One agent, the lead, makes a plan and brings in helpers when the work can be split.
You can watch Claude Code, Codex and Cursor in separate panes in [Herdr](https://herdr.dev), the default terminal app.
By default, the lead asks a different AI model to review the work.
If you started in a chat, you get questions and the final report there.
The lead uses [fleet](skills/fleet/SKILL.md) and a bot that connects over SSH uses [grokbot-stampede](skills/grokbot-stampede/SKILL.md).

## What you need

- A Mac or Linux computer with Python 3.9 or later, git, jq and curl.
- [Herdr](https://herdr.dev/docs/install/) 0.9.4 or later.
- [Claude Code](https://code.claude.com/docs/en/setup), signed in. It leads by default.
- You can also use [Codex](https://developers.openai.com/codex/cli) as a helper or [choose another lead](docs/GUIDE.md#use-one-job-start-to-finish).
- For the [Rex preview](docs/REX.md), use Rex 0.1.0-preview.25 or later. On Linux, start its server.

See the [tested versions](docs/SETUP.md#what-you-need) and optional tools such as [pstack](docs/GUIDE.md#works-well-with) for coding jobs.

## Install

Open Herdr and run these lines one at a time in a terminal. The first line shows a preview. Type `y` to install.

```bash
herdr plugin install vib-z/stampede
export PATH="$HOME/.local/bin:$PATH"
stampede --version  # 0.3.2
stampede doctor
```

Herdr installs stampede as an add-on. To keep its commands available, add the `export` line to `~/.zshrc` on a Mac or `~/.bashrc` on Linux.
`stampede doctor` lists any problems and how to fix them. See [Setup](docs/SETUP.md) for other ways to install and update, including [a prompt for your agent](https://vib-z.github.io/stampede/#start).

## Your first job

1. Once per computer, run `stampede setup` to save [your preferences](docs/SETUP.md#your-preferences). Then do the [one-time settings](docs/SETUP.md#unattended-agents), so the lead can start agents.
2. Your project must use git, a tool that keeps the history of your files, inside `~/code` ([the default](docs/CONFIGURE.md)). Once per project, run `herdr-trust ~/code/my-app` with its folder.
3. Write what you want in a file outside the project, such as `~/ask.md`, or [start with a screen recording](docs/GUIDE.md#start-with-a-screen-recording).

   ```text
   Add a page that says hello.
   Test it and have another agent
   check the work.
   ```
4. Type `herdr` in a terminal. In the Herdr pane, go to your project with `cd ~/code/my-app`.
5. Start the job.

   ```bash
   stampede new --file ~/ask.md
   ```

   The last line names the lead and the job's folder. Add `--rex` to run in [Rex](docs/REX.md).
   To use your work sign-in for every Codex agent on this job, add `--set profile.codex=~/.codex-work` if that is your [account folder](docs/CONFIGURE.md#account-folders).
6. Open the `lead` tab to watch the plan and the work. In Herdr, four agents normally share a tab in a [two by two grid](docs/CONFIGURE.md#helper-panes).
   With [`start --clean-room`](docs/CLI.md#clean-rooms), a Claude or Codex helper starts in a separate folder with a copy of its brief. It can still read files elsewhere.
   For a [small fix](docs/CLI.md#targeted-fixes), ask the lead to send a fresh helper copies of just the files it needs. The helper checks the change once. The lead reviews and applies it.
7. Answer questions in the lead's tab. With [Moshi](remote/moshi.md), a Herdr job's questions can reach your phone too.
   If a chat starts the job with [`--front-door`](docs/GUIDE.md#a-front-door-outside-herdr-the-claude-desktop-app), answer there instead.
   When the lead asks [how the build looks](docs/SAFETY.md#review-a-build), you can approve it, ask for quick fixes or request bigger changes. You can also reply in chat with notes or screenshots.
   After an approved deploy, the lead checks the change. Add [`--post-deploy-full-suite`](docs/CLI.md#checks-after-a-deploy) in step 5 to run all the tests too.
8. Read the final report in the tab or the chat where you started. By default, the panes stay open until you agree to close them.

## How it keeps you safe

- By default, stampede asks before it merges changes, pushes to a shared branch, deploys, publishes, sends messages, spends money or closes panes.
- Agents can upload their own branch and open a draft pull request, a proposal for you to review.
- Only the exact version a reviewer passed can merge. Agents can close only panes their job started.

[Safety](docs/SAFETY.md) explains who can give approval and how stampede checks it.

## Read more

- [The guide](docs/GUIDE.md) walks through one job and the chats and phone bots you can start it from.
- [Setup](docs/SETUP.md) covers installation, updates and removal.
- [Herdr Core](docs/CORE.md) and [Rex](docs/REX.md) are other ways to run jobs when you ask for them.
- [Safety](docs/SAFETY.md) lists the steps that need your approval.
- [Configure](docs/CONFIGURE.md) explains every setting, including Codex and Claude account folders.
- [Dashboard](docs/DASHBOARD.md) shows jobs in [Faceplate](https://github.com/vib-z/faceplate). Add `--dashboard` to request a board for one job.
- [Troubleshoot](docs/TROUBLESHOOT.md) covers common questions and fixes.
- [Reference](docs/REFERENCE.md) lists the commands, files and credits.
- [Status and roadmap](docs/STATUS.md) describes what works and what comes next. Agents read [USING.md](USING.md) before a job.
- [Changelog](CHANGELOG.md) and [Contributing](CONTRIBUTING.md) cover releases and how to help.
- [License](LICENSE): MIT. Made by [vib-z](https://github.com/vib-z) ([@vib_z on X](https://x.com/vib_z)).
- More from the creator: [faceplate](https://github.com/vib-z/faceplate), [tremor](https://github.com/vib-z/tremor) and [herdr-layouts](https://github.com/vib-z/herdr-layouts).
