"""A job on Rex (docs/REX.md): one Rex session per job, a tab (Rex: window) per workstream, a pane (Rex: block) per
agent. Every call goes through rex(), which never starts a server (--autostart=false), names the job's server (-S) and
always names the job's session (-s), so a job only ever touches its own session. <job>/rex.json records the server, the
session, the tabs and each agent's block."""
import collections, contextlib, fcntl, json, os, re, subprocess, time
from pathlib import Path

from . import base as base_, hcapi as hcapi_, job as job_, tui as tui_

READY = ('idle', 'done')
START_WAIT = 60  # seconds new and start wait for an agent's first status
SEND_WAIT = 15  # seconds a typed line has to move the agent's status
STATUS = 'com.superlogical.terminal.program_status'


Pane = collections.namedtuple('Pane', 'server session block')  # where an agent is; its server as rex() takes it


class RexError(RuntimeError):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code  # the rex CLI's exit status: 3 not found, 4 no server


def rex(*args, server=None, as_json=False, timeout=15):
    """One rex command's output (parsed when as_json); RexError when it fails, with Rex's own exit status. server: the
    job's (-S); '' for this computer's own, so REX_SERVER, read once by new, is not read again; None, for a job recorded
    before rex.json named its server, Rex's own choice as then (REX_SERVER, else this computer's own)."""
    env = {k: v for k, v in os.environ.items() if k != 'REX_SERVER' or server is None}
    try:
        done = subprocess.run([os.environ.get('REX', 'rex'), '--autostart=false', *(['-S', server] if server else []), *args],
                              capture_output=True, text=True, timeout=timeout, env=env)
    except FileNotFoundError:
        raise RexError('the Rex CLI was not found (REX, default rex on PATH): inside a Rex pane it is $REX_BIN_DIR/rex; '
                       'set REX to it') from None
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RexError(f'rex {args[0]} did not answer ({base_.line(error)})') from None
    said = base_.line(done.stderr or done.stdout).removeprefix('Error: ')
    named = env.get('REX_SERVER', '') if server is None else server
    if done.returncode == 4 and named:
        raise RexError(f'the Rex server at {named} does not answer ({said}); stampede never starts a server', 4)
    if done.returncode == 4:
        raise RexError('Rex is not running: open the Rex app (stampede never starts its server)', 4)
    if done.returncode:
        raise RexError(f'rex {" ".join(args[:2])}: {said or "exit " + str(done.returncode)}', done.returncode)
    if not as_json:
        return done.stdout
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise RexError(f'rex {" ".join(args[:2])} answered no JSON') from None


# the job's record
def load(job):
    path = Path(job) / 'rex.json'
    return json.loads(path.read_text()) if path.is_file() else {'server': '', 'session': '', 'tabs': {}, 'agents': {}}


def here(server):
    """Before a job is made: its server answers, and runs on this computer. A pane runs on its server's computer, and
    the job's agents read and write the job folder, so a server whose host id is not this computer's own is refused."""
    there = rex('whoami', '--json', server=server, as_json=True).get('host_id')
    if not server:
        return
    try:
        mine = rex('whoami', '--json', server='', as_json=True).get('host_id')
    except RexError as error:
        if error.code != 4:
            raise
        raise ValueError(f'the Rex server at {server} may run on another computer: this computer\'s own Rex server does not '
                         'answer, so stampede cannot compare them. Open Rex here, or run stampede on that computer '
                         '(docs/REX.md#a-job-on-another-computer)') from None
    if not there or there != mine:
        raise ValueError(f'the Rex server at {server} runs on another computer: its panes would start there, without this '
                         "job's folder. Run stampede on that computer (docs/REX.md#a-job-on-another-computer)")


@contextlib.contextmanager
def recording(job):
    """The record, to change under rex.json.lock; written back by a temporary file and os.replace."""
    job = Path(job)
    with (job / 'rex.json.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load(job)
        yield data
        temporary = job / ('.rex.json.' + str(os.getpid()))
        temporary.write_text(json.dumps(data, indent=1) + '\n')
        os.replace(temporary, job / 'rex.json')


def where(job, name):
    """The Pane of an agent of the job; ValueError when it has no pane on record."""
    data = load(job)
    entry = data['agents'].get(name)
    if not entry or not data['session']:
        raise ValueError(f'{name} has no Rex pane on record in {Path(job) / "rex.json"}')
    return Pane(data.get('server'), data['session'], entry['block'])


# what Rex shows
def status(pane):
    """The agent's status record in its pane ({} when nothing there reports one); RexError code 3 when it is gone."""
    records = rex('do', STATUS, '-s', pane.session, '-b', pane.block, server=pane.server, as_json=True).get('records') or []
    return records[0] if records and isinstance(records[0], dict) else {}


def focused(pane):
    """True when the block is the focused block of its session's active window: the owner may be typing there. The
    server cannot say which session the owner looks at, so this counts every session as looked at; and when Rex does not
    answer, it cannot tell, so True."""
    try:
        seen = rex('session', 'inspect', pane.session, '--json', server=pane.server, as_json=True)
    except RexError:
        return True
    return any(w.get('window_id') == seen.get('active_window_id') and w.get('focused_block_id') == pane.block
               for w in seen.get('windows') or [])


def screen(pane, lines=30):
    """The block's last lines with their styles (the TUI's prompt checks read the dim placeholder). Rex writes a run of
    spaces as ESC[<n>C: turned back into spaces."""
    vt = rex('capture', '-s', pane.session, '-b', pane.block, '--format=vt', '--trim', server=pane.server)
    vt = re.sub(r'\x1b\[(\d*)C', lambda m: ' ' * int(m.group(1) or 1), vt)
    return '\n'.join(vt.splitlines()[-lines:])


# making panes
def key(job):
    """The job's key, rex- and 12 hex: new marks the job open under it, and every agent runs with it as STAMPEDE_JOB_KEY,
    so the push hook knows a job's agent on Rex as it does on Core."""
    return 'rex-' + job_.job_key(job)[3:]


def launch(job, argv):
    """argv as a pane's command: with the caller's PATH, settings and HERDR_EVENTS_DIR (where the job's marker is) and
    the job's key, as on Core, since Rex runs it in the login shell's environment, not the caller's."""
    return [*hcapi_.launch_env(job, key(job)), *argv]


def free(job, agent, data=None):
    """Refuse a name whose recorded pane is still there: a CLI at its startup dialog reports no status, and an ended one
    leaves its pane (--keep-open), so only a pane that is gone (exit 3) frees the name."""
    data = data or load(job)
    entry = data['agents'].get(agent)
    if not entry:
        return
    try:
        status(Pane(data.get('server'), data['session'], entry['block']))
    except RexError as error:
        if error.code == 3:
            return
        raise
    raise ValueError(f'{agent} has a Rex pane already ({entry["block"]}): tell it; if its CLI ended, the owner closes that '
                     'pane in Rex first, or start it under another name')


def open_session(job, server, label, cwd, lead, argv):
    """A new session for the job on its server, its first tab `lead` running the lead's CLI (argv); the lead's Pane."""
    made = rex('new', label, '-c', str(cwd), '--window', 'lead', '--keep-open', '--json', '--', *launch(job, argv),
               server=server, as_json=True)
    session, window = made['session_id'], made['initial_windows'][0]['window_id']
    block = made['initial_windows'][0]['block_ids'][0]
    with recording(job) as data:  # recorded before the rename, so a failed rename never loses the live lead
        data.update(server=server, session=session, label=label, tabs={'lead': window},
                    agents={lead: {'block': block, 'tab': 'lead'}})
    rex('block', 'rename', '-s', session, block, lead, server=server)
    return Pane(server, session, block)


def open_pane(job, agent, tab, cwd, argv):
    """A pane for an agent, running its CLI (argv), focus left where it is: the first agent of a tab opens it (rex run),
    the next splits beside the tab's last agent. Returns its Pane."""
    with recording(job) as data:
        server, session = data.get('server'), data['session']
        free(job, agent, data)
        beside = [e['block'] for e in data['agents'].values() if e['tab'] == tab]
        place = ('--label', agent, '-c', str(cwd), '--focus=false', '--keep-open', '--json', '--', *launch(job, argv))
        made = None
        if tab in data['tabs'] and beside:
            # ponytail: the tab's last agent anchors the split; only a pane the owner closed (exit 3) falls back to a new
            # tab, since a timeout says nothing of whether the split was made
            try:
                made = rex('split', '-s', session, '-b', beside[-1], '--split', 'right', *place, server=server, as_json=True)
            except RexError as error:
                if error.code != 3:
                    raise
        new_tab = made is None
        if new_tab:
            made = rex('run', '-s', session, *place, server=server, as_json=True)
            data['tabs'][tab] = made['window_id']
        block = made['block_ids'][0]
        data['agents'][agent] = {'block': block, 'tab': tab}
    if new_tab:  # named once the agent is on record, so a failed rename never loses it
        rex('window', 'rename', '-s', session, made['window_id'], tab, server=server)
    return Pane(server, session, block)


def wait_started(pane, timeout=None):
    """'started' once the agent reports idle, done or working; 'blocked' when it waits at a dialog, or reports nothing
    by the timeout (Codex reports nothing at its trust dialog)."""
    deadline = time.monotonic() + (START_WAIT if timeout is None else timeout)
    while True:
        state = status(pane).get('state', '')
        if state in READY + ('working',):
            return 'started'
        if state == 'blocked' or time.monotonic() > deadline:
            return 'blocked'
        time.sleep(0.5)


# telling an agent: herdr-send's rules on Rex
def send(job, name, text, kind):
    """Type one line into an agent's pane and press Enter, under every rule of herdr-send: never into the pane the
    owner is focused on, a working agent, one held at a dialog or a pane with no agent; never over a draft (refused,
    never cleared: on Rex the draft may be the owner's); submitted only when the status moves. (ok, line)."""
    pane = where(job, name)
    with (Path(job) / f'.rex-send.{name}.lock').open('a') as lock:  # one tell at a time per agent: checks, line, Enter
        fcntl.flock(lock, fcntl.LOCK_EX)
        return send_locked(name, pane, text, kind)


def send_locked(name, pane, text, kind):
    def failed(why):
        return False, f'FAILED {name} ({why})'
    try:
        before = status(pane)
    except RexError as error:
        return failed('its pane is gone' if error.code == 3 else base_.line(error))
    state = before.get('state', '')
    if not state:
        return failed('not a live agent: nothing in its pane reports a status')
    if focused(pane):
        return failed('the owner is focused on its pane')
    if state == 'working':
        return failed('working: tell it after its turn')
    if state == 'blocked':
        return failed('blocked at a dialog: the owner answers it in Rex')
    if state not in READY:
        return failed('status ' + state)
    shown = screen(pane)
    if not (tui_.claude_prompt_empty(shown) if kind == 'claude' else tui_.composer_empty(shown)):
        return failed('a draft is in its prompt, or a prompt stampede does not know: stampede never clears one')
    line = ''.join(' ' if ord(c) < 32 or ord(c) == 127 else c for c in text).strip()
    exiting = line in ('/exit', '/quit')
    rex('send', '-s', pane.session, '-b', pane.block, '--', line, server=pane.server)
    rex('send-key', '-s', pane.session, '-b', pane.block, 'enter', server=pane.server)
    moved, now = settle(pane, before, exiting, SEND_WAIT)
    if not moved and not exiting and now.get('state') in READY and not focused(pane) and dropped(pane, line):
        rex('send-key', '-s', pane.session, '-b', pane.block, 'enter', server=pane.server)  # the CLI dropped the Enter: once more
        moved, now = settle(pane, before, exiting, 10)
    if moved == 'exited':
        return True, f'SUBMITTED {name} (the agent exited)'
    if moved:
        return True, 'SUBMITTED ' + name
    return failed(f'status before: {state}, now: {now.get("state") or "none"}')


def settle(pane, before, exiting, seconds):
    """('moved' | 'exited' | '', the last record) within seconds: working or blocked, or a new done, is a submit."""
    deadline, now = time.monotonic() + seconds, {}
    while True:
        try:
            now = status(pane)
        except RexError as error:
            if error.code == 3 and exiting:
                return 'exited', {}
            raise
        state = now.get('state', '')
        if exiting and not state:
            return 'exited', now
        if state in ('working', 'blocked') or (state == 'done' and now.get('updated_at') != before.get('updated_at')):
            return 'moved', now
        if time.monotonic() > deadline:
            return '', now
        time.sleep(0.25)


def dropped(pane, line):
    """The line still sits in the prompt as typed: the last prompt row holds its start and nothing else."""
    if line.startswith('/'):
        return False
    rows = [tui_.ESCAPE.sub('', row) for row in screen(pane).splitlines()]
    prompts = [re.sub(r'^\s*[»›❯>][\s\xa0]', '', row).rstrip() for row in rows if re.match(r'\s*[»›❯>][\s\xa0]', row)]
    return bool(prompts) and len(prompts[-1]) >= min(len(line), 30) and line.startswith(prompts[-1])


# the lead, for wait and tell
def lead_alive(job):
    """False when the lead's pane is gone or nothing in it reports a status (its CLI ended); True on any other doubt."""
    try:
        return bool(status(where(job, job_.roster(job)[1])).get('state'))
    except RexError as error:
        return error.code != 3
    except ValueError:
        return True


def card(job, name):
    """The agent's screen when it waits at a question card (Claude's 'Enter to select'), else ''."""
    try:
        shown = tui_.ESCAPE.sub('', screen(where(job, name), lines=40))
    except (RexError, ValueError):
        return ''
    return shown if 'Enter to select' in shown else ''
