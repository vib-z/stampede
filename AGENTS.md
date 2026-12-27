# Changing stampede

To run a job, read [USING.md](USING.md). For changes, follow the [README](README.md), its linked docs and [Core native contract](docs/CORE-NATIVE.md). The [original design](docs/superpowers/specs/2026-10-21-stampede-lean-design.md) is historical.

## 1. Keep docs current

Update every affected page under `docs/` and `remote/` in the same commit as changes to behaviour, commands, scripts, skills, front doors, layout or status. Update the README when any of its seven parts changes. At each milestone, record what works, tests and next steps in [STATUS](docs/STATUS.md). Mark unbuilt work as planned there.

Verify every claim and number against current code. Run each documented command, using a scratch job and fake Herdr for pane operations.

### README

Use short, everyday sentences for non-programmers. Explain or link technical terms and omit sales language. Keep these seven parts in order within 100 lines.

1. Name, one sentence, version badge, up to two other badges and at most one captioned picture.
2. What it does in three to five sentences.
3. Requirements with versions.
4. Quick install ending with `stampede --version` and `stampede doctor`.
5. First job step by step.
6. Safety summary linking to [SAFETY](docs/SAFETY.md).
7. One list linking to the docs, changelog, contributing and license.

### Coverage

Give each topic one home across the README, docs, remote guides and skills. Index every doc in [REFERENCE](docs/REFERENCE.md#docs). Include the following topics.

- Audience, problem, captioned real runs, roles and file locations from ask to report and reopen.
- Full setup and use for each front door (Herdr chat, Claude, Codex, Cursor, Grok Bot as preferred bot, Moshi with any, and others). Cover Claude, Codex and Cursor as agent CLIs. Herdr TUI is the default. Core requires the user's choice through `--core` or `backend`.
- A complete walkthrough with commands and output, every [config.example](config.example) key and default, owner approval gates, troubleshooting and FAQ.
- Layout, scripts with flags and exit codes, adding front doors and agent CLIs, tests, roadmap, status and license.

### Cross-client tests

When behaviour, a front door, client or worker kind changes, update `tests/test_clients.py`, `tests/clients_run.py` and [CLIENTS](docs/CLIENTS.md) together in that commit. Keep its matrix, differences and live runbook current.

- Add each front door or client to `CLIENTS` and the matrix.
- List each worker in `WORKERS` for supported backends, `REFUSED` for refusals and `HANDED` for Core handoffs to Herdr TUI panes.
- Record weaker client outcomes as findings and expected-failure tests.

### Media and checks

- Keep only used 1800 px images in `docs/images/`. Crop personal details from real screenshots. Render mock-ups from `docs/images/src/` with `system.css` and `render.sh`. Include alt text and date each caption, identifying real and mock content. Credit the owner's SVG product marks in `docs/images/logos/SOURCES.md`.
- Leave the film until the owner decides to recut after significant progress. Keep poster and teaser in `assets/` and the master only in a GitHub release.
- Before each README or docs commit, pass `python3 -m unittest discover tests`. Run `python3 -B tests/test_shape.py` for focused checks on links, anchors, size, frontmatter, dashes and privacy. Keep personal details out of historical docs too.
- Render the README and each changed page with `gh api markdown -F text=@README.md` using the corresponding path. Inspect for overflow, stacked badges and broken images.

## 2. Skills and playbooks

Change `skills/stampede`, `skills/fleet`, `skills/grokbot-stampede` and `skills/share-plan` here first. Machines link to a checkout via `install.sh` (`--replace` takes over an older install). Put front-door guides in `remote/`.

Each agent sees its own file and brief. Make each usable alone, link to one source per rule and leave history and rationale in Git. Credit outside roles and skills with owner, license and pinned commit. Keep skill files within 140 lines and other playbooks within 160. See `tests/test_shape.py` for byte and line-length limits.

## 3. Privacy and Git

- Use environment settings with defaults in [config.example](config.example). Keep individual values in the owner's config.
- Scan before every push. Exclude secrets, env files, keys, tokens, personal paths, names, hosts, owner tags and private repo or skill names. The names fleet, grokbot-stampede, herdr-fleet, grokbot-herdr and share-plan are permitted.
- Commit only your own changes on a branch. Exclude caches, scratch files and media over 10 MB. Open a draft PR. Only the owner decides on merging to main or making the repo public.
- Leave the owner's private skills repo to its own jobs in its own checkout.
