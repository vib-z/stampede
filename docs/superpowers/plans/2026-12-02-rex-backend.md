# Rex backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `stampede` runs a job on Rex as a fourth backend, `rex`, as [the spec](../specs/2026-12-02-rex-backend-design.md) says.

**Architecture:** One new module, `skills/herdr-fleet/scripts/stampede/rex.py`, holds every `rex` call (sessions, panes, status, screen, the send rules). The existing commands branch on `job_.backend(job) == 'rex'` where Rex differs, as they do for `core` and `native`. A fake `rex` (`tests/fake_rex.py`) answers every call in the tests.

**Tech Stack:** Python 3.9+ stdlib, bash (`herdr-doctor`), the `rex` CLI. No new dependency.

Run every test with `python3 -m unittest discover tests` (and the Xcode Python 3.9 at the end). Run the build as `scripts/stampede` from this checkout, never the `stampede` on `PATH`.

---

## File map

| file | change |
|---|---|
| `tests/fake_rex.py` | new: a fake `rex` (state in `FAKE_REX/state.json`, every call a JSON line in `FAKE_REX/calls`) |
| `tests/test_rex.py` | new: the backend's unit tests (inside check, send rules, new, start, tell, gates, finish, refusals) |
| `skills/herdr-fleet/scripts/stampede/rex.py` | new: `rex()`, `RexError`, `status`, `focused`, `screen`, `open_session`, `open_pane`, `wait_started`, `send`, `lead_alive`, `card` |
| `herdrapi.py` | `inside_herdr`: `REX_BLOCK`, and ancestors named `rex` or `Rex` |
| `job.py` | `backend()` returns `rex`; `rex_state` / `rex_bind` for `<job>/rex.json` |
| `settings.py`, `setup.py`, `cli.py` (config set help) | `backend` takes `rex` |
| `cli.py` | `new --rex`, `start --tab/--cwd` on Rex, refusals, the Rex `new` and `start` paths |
| `agents.py` | `lead_brief(..., rex=session)`: the Rex lead brief |
| `owner.py` | `tell`, `lead_alive`, `lead_card`, `ask`, `ask_gate`, `pane_yes`, `approve_gate`, `approve`, `finish` on Rex |
| `tui.py` | `wakes()` false on Rex |
| `grokbot-herdr/scripts/herdr-doctor`, `doctor.py` | `--rex`, `rex_checks`, `ok backend ...,rex` |
| `tests/test_clients.py`, `tests/clients_run.py` | `rex` in `WORKERS`, `REFUSED`, `LEADS`; client `rex-chat`; Rex play steps and checks; findings F19, F20 |
| `tests/test_doctor.py`, `tests/test_choices.py` | the doctor's Rex lines; `backend` choices |
| docs | `docs/REX.md` (new), CLIENTS, STATUS, REFERENCE, CONFIGURE, CLI, CLI-JSON, SAFETY, TROUBLESHOOT, GUIDE, SETUP, USING.md, config.example, CHANGELOG, README (Read more), `skills/stampede/SKILL.md`, `skills/herdr-fleet/SKILL.md`, `skills/herdr-fleet/references/rex.md` (new) |

## Task 1: the fake Rex

**Files:** Create `tests/fake_rex.py`; Test: `tests/test_rex.py`

State (`FAKE_REX/state.json`): `{"server": true, "sessions": {sid: {"label", "active_window", "windows": {wid: {"label", "focused"}}}}, "blocks": {bid: {"session", "window", "label", "cwd", "argv", "records", "screen", "sent", "keys", "foreground"}}, "next": n, "on_send": {bid: {...}}}`. A test shapes it; the fake answers as Rex 0.1.0-preview.25 did live:
- `--autostart=false` first; `server: false` is exit 4 with `Error: no Rex server is running...`.
- `new LABEL -c DIR --window TAB --keep-open --json -- CMD...`: a session, a window, a block running CMD, answer `{session_id, initial_windows: [{window_id, block_ids: [bid]}]}`.
- `run -s S --label L -c DIR --focus=false --keep-open --json -- CMD`: a new window in S; `{window_id, block_ids}`.
- `split -s S -b B --split right --label L -c DIR --focus=false --keep-open --json -- CMD`: a block in B's window; `{anchor_id, block_ids}`.
- `block rename -s S B LABEL`, `window rename -s S W LABEL`.
- `do com.superlogical.terminal.program_status -s S -b B`: `{"records": block.records}`; a block outside S is exit 3 `Error: block target not found`.
- `session inspect S --json`: `{session_id, active_window_id, windows: [{window_id, label, focused_block_id}]}`.
- `capture -s S -b B --format=vt --trim`: `block.screen`.
- `send -s S -b B TEXT`: appends to `sent`; `on_send[B]` then changes the block (a status that moves, or a dropped Enter).
- `send-key -s S -b B KEY`: appends to `keys`; `enter` after a send applies `on_enter[B]`.
- `version --json`: `{"rex_version": ..., "api_revision": ...}` from state (default `0.1.0-preview.25`, 24); `ls`: exit 0.
- A new block running a CLI gets `records` from `on_start[label]` (default `[{"state": "idle"}]`), so a test shapes a blocked or silent start.

- [ ] Write `tests/fake_rex.py` with the calls above; `test_rex.FakeRex` checks new, run, split, status scoped to a session (exit 3 elsewhere) and exit 4 with no server.
- [ ] Run `python3 -m unittest tests.test_rex -v`: PASS.

## Task 2: `rex.py`, the calls and the send rules

**Files:** Create `skills/herdr-fleet/scripts/stampede/rex.py`; Test: `tests/test_rex.py`

```python
class RexError(RuntimeError):  # code: the rex CLI's exit status (3 not found, 4 no server)
def rex(*args, as_json=True): argv = [os.environ.get('REX', 'rex'), '--autostart=false', *args]  # never starts a server
def status(session, block): '' (no record) or the first record's state; RexError(code=3) when the block is gone
def focused(session, block): block == the active window's focused_block_id (session inspect)
def screen(session, block, lines=30): vt capture, ESC[nC turned back into spaces, its last lines
def open_session(label, cwd, tab, argv): rex new ...; returns (session, block)
def open_pane(job, agent, tab, cwd, argv): rex run (new tab) or rex split beside the tab's last agent; labels; records in rex.json
def wait_started(session, block, timeout=60): 'started' | 'blocked' (blocked record, or none by the timeout)
def send(job, name, text): the rules of herdr-send (spec: Telling an agent); returns (ok, line)
def lead_alive(job), card(job, name)
```

Send rules, each a test in `test_rex.Send` against the fake:
- [ ] no record: `FAILED build-codex (not a live agent: no status in its pane)`; nothing sent
- [ ] focused: `FAILED ... (the owner is focused on it)`; nothing sent
- [ ] working: `FAILED ... (working: tell it after its turn)`; blocked: `FAILED ... (blocked at a dialog: ...)`
- [ ] a draft in an idle Codex prompt (`› my draft` + footer) or Claude prompt: `FAILED ... (a draft is in its prompt; stampede never clears one)`; no ctrl+c ever
- [ ] an empty prompt: text sent as one line (newlines and control bytes to spaces), then `enter`; status moves to `working` → `SUBMITTED build-codex`
- [ ] status does not move in the wait → `FAILED build-codex (status before: idle, now: idle)`
- [ ] dropped Enter (still idle, prompt shows the text's first 30 chars) → one more `enter`, then `SUBMITTED`
- [ ] `/exit`: records gone → `SUBMITTED build-codex (the agent exited)`
- [ ] the vt screen with `ESC[3C` runs reads as empty / draft right (fixture from the spike)
- [ ] Implement, run `python3 -m unittest tests.test_rex`: PASS.

## Task 3: inside Rex counts as inside

**Files:** Modify `herdrapi.py:5-37`; Test: `tests/test_rex.py::Inside`

- [ ] Tests: `inside_herdr({'REX_BLOCK': 'block:x'}, 1)` is True; `inside_herdr({'REX_SERVER': 'unix:///x'}, 1)` is False; a process under a fake ancestor named `rex` and one named `Rex` is True (the `herdr-core` test's shape in `test_core.py`).
- [ ] Add `REX_BLOCK` to the env markers and `'rex', 'Rex'` to `AGENT_HOSTS`. Tests pass.
- [ ] Test env hygiene: `CoreCase.setUp` and `clients_run.Job.client_env` drop `REX_BLOCK`, `REX_SERVER`, `REX_BIN_DIR`, `REX_SESSION`, so the suite passes run from a Rex pane.

## Task 4: the backend value

**Files:** `job.py:85-90`, `settings.py:42,257`, `setup.py:70-72`, `cli.py` (config set help); Test: `tests/test_choices.py`, `tests/test_rex.py`

- [ ] `job_.backend()` keeps `rex`; `job_.rex_state(job)` / `job_.rex_bind(job, **fields)` read and write `<job>/rex.json` under `rex.json.lock` (the `bind` shape).
- [ ] `CHOICES['backend']` adds `rex`; the refusal text in `test_choices` becomes `auto, tui, core or rex`; setup's question takes `rex`.

## Task 5: `new --rex`

**Files:** `cli.py` (parser, `run`, `new`), `agents.py` (`lead_brief`); Test: `tests/test_rex.py::New`

- [ ] Tests: from outside (no Herdr or Rex ids) and from a Rex pane (`REX_BLOCK` set), `new --rex --file ask.md --cwd <repo> --name demo` prints `on Rex, repo <repo>` then `lead-demo <job>`; `<job>/backend` is `rex`; one `rex new stampede-demo -c <repo> --window lead --keep-open --json -- <claude> ... '<pointer>'` call; the lead block labelled `lead-demo`; `rex.json` holds session, lead block and tab `lead`; the pointer is the CLI's last argument; nothing sent, no key.
- [ ] Tests: the setting `backend = "rex"` picks Rex; `--core` beats it; `--rex` with `--core`, `--relay`, `--pane`, `--workspace`, `--app-space`, `--space`, `--max-helpers` is refused; `--lead codex` refused (`a Rex job runs a Claude lead`); `HERDR_EVENTS_OWNER` set refused (bot relay); no server: `Rex is not running: open the Rex app (stampede never starts its server)` and no job folder; `--fork <uuid>` puts `--resume <uuid> --fork-session` first; a blocked start prints `BLOCKED lead-demo: ...`.
- [ ] Test: TUI refusal inside a Rex pane (no Herdr pane, default backend) ends `; inside Rex, add --rex`.
- [ ] Test: the Rex lead brief names `fleet-job start <job> <agent> --kind claude|codex --brief <file> [--tab <workstream>] [--cwd <dir>]`, says a yes typed in its pane counts except merge and push to default branch, and that `fleet-job ask` has no phone on a local Rex job (ask in its own pane); no `herdr` command in it.
- [ ] Implement: `rex_for(a)` beside `backend_for` (flags first, then the setting); `run` prints `on Rex (--rex|backend rex), repo <repo>`; `new_rex(...)` in `cli.py` makes the job as the TUI path does (`new_folder`, `make_job`, `settings_.save`, `gates_.begin`, brief), then `rex_.open_session`, `job_.record`, `wait_started`, STARTED or BLOCKED. `agents_.lead_brief(..., rex=session)`.

## Task 6: `start` on Rex

**Files:** `cli.py:start`; Test: `tests/test_rex.py::Start`

- [ ] Tests: `start <job> build-api --kind codex --brief <b>` opens tab `main` with `rex run` (labels `build-api`, window `main`), the pointer last; a second start with no `--tab` splits beside `build-api`; `--tab docs` opens a new tab; `--cwd <dir>` is the block's folder; `--yolo-in <linked worktree>` starts there with the yolo flag, a plain folder is refused; `--pane`, `--parent`, a program are refused (`--tab and --cwd place an agent on a Rex job`); `cursor`, `hermes`, `kimi` refused (`not built for Rex jobs: start claude or codex`); a name already in `rex.json` refused; a blocked start says `BLOCKED build-api: clear the startup dialog in Rex, then stampede tell <job> build-api "Read <brief>"`.

## Task 7: tell, ask, gates, finish on Rex

**Files:** `owner.py`, `tui.py:wakes`; Test: `tests/test_rex.py::Owner`

- [ ] `tell` lead and Claude workers: inbox file, `DELIVERED`; `BLOCKED_ON_CARD` when its Rex screen shows `Enter to select`; Codex: `rex_.send`, exit 2 on FAILED.
- [ ] `ask` and `ask --gate` on a local Rex job refused: `a Rex job started locally has no phone: ask the owner in your own pane, or start the job with --front-door`; on a `--front-door` Rex job they go to the outbox.
- [ ] `pane_yes` true on Rex (Claude lead); `approve-gate` and `approve` refused with `REX_BLOCK` set, the line naming Rex; allowed run outside (`inside_herdr` mocked False), for that commit only.
- [ ] `finish` local: no relay event, `FINISHED`, and `the Rex session stays open: rex kill <session> closes it`; front door: outbox `done`.
- [ ] `wait` on a Rex front-door job: `BLOCKED_ON_CARD` from the Rex screen, `LEAD_GONE` when the lead's block is gone or has no record.
- [ ] `reopen`, `_reopen`, `next`, `tree`, `snapshot`, `close` refused on Rex.

## Task 8: the health check

**Files:** `skills/grokbot-herdr/scripts/herdr-doctor`, `doctor.py`, `cli.py` (doctor `--rex`); Test: `tests/test_doctor.py`

- [ ] Tests with a fake `rex`: usable → `ok rex 0.1.0-preview.25 (API 24)` and `ok backend ...,rex`; older version, older API, no server (exit 4) → `PROBLEM` with `--rex`, `warn` beside a usable backend; no `rex` and no `--rex` → no Rex line; `--rex` and no `rex` → `PROBLEM rex not found: ... set REX ...`.
- [ ] Implement `rex_checks`, `--rex`, `REX_MIN=0.1.0-preview.25 REX_API_MIN=24`; the "one usable is enough" rule counts every checked backend.

## Task 9: the cross-client suite

**Files:** `tests/test_clients.py`, `tests/clients_run.py`, `docs/CLIENTS.md`

- [ ] `WORKERS['rex'] = ('claude', 'codex')`; `REFUSED['rex']` for cursor, hermes, kimi; `LEADS['rex'] = ('claude',)`; lead refusal per backend; `rex-chat` (`a chat in Rex`, where `rex`, backends `('rex',)`); `claude-code` also takes `rex`.
- [ ] `clients_run`: a fake `rex` per job; where `rex` runs detached under a process named `rex` with `REX_BLOCK` set; Rex play steps (new `--rex --cwd`, workers with `--tab`, the phone refusals, tell, reopen refused, finish); `play_door` on Rex, `rex-chat` included.
- [ ] Outcome checks branch on `rex`; F19 (a chat in Rex cannot record a gate's yes) and F20 (a local Rex job has no phone) as expected failures.
- [ ] `docs/CLIENTS.md`: the backend, the row, What differs, Run it counts, the live runbook, F19 and F20.

## Task 10: docs and playbooks

- [ ] `docs/REX.md`; README Read more line; USING.md; GUIDE front door row; SETUP, CONFIGURE (`backend`, `REX`), CLI (`new --rex`, `start --tab/--cwd` on Rex, `doctor --rex`), CLI-JSON (`backend: rex`), SAFETY, TROUBLESHOOT, REFERENCE (rex.py, herdr-doctor flags), STATUS, CHANGELOG, config.example.
- [ ] `skills/herdr-fleet/references/rex.md` (the lead on Rex) linked from `skills/herdr-fleet/SKILL.md`; `skills/stampede/SKILL.md` start line for Rex.
- [ ] `python3 -m unittest discover tests` and `gh api markdown` renders of changed pages.

## Task 11: live run, review, PR

- [ ] Scratch repo under `~/code`, `herdr-trust` it; `new --rex` from outside (detached, env scrubbed) and from my Rex pane (`--front-door`); a Claude and a Codex worker; `tell` each; a gate refused from a Rex pane; `finish`; sessions killed, scratch repo removed; output into CLIENTS.md, cropped.
- [ ] Codex review in a pane of my own tab (`codex -m gpt-6-astra`), given the diff and the spec only; fix what is real.
- [ ] Commit, scan, push, draft PR.
