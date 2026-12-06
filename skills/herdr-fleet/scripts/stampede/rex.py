"""A job on Rex (docs/REX.md): one Rex session per job, a tab (Rex: window) per workstream, a pane (Rex: block) per
agent. Every call goes through rex(), which never starts a server (--autostart=false) and always names the job's
session (-s), so a job only ever touches its own session. <job>/rex.json records the session, the tabs and each
agent's block."""
import contextlib, fcntl, json, os, re, subprocess, sys, time
from pathlib import Path

from . import base as base_, hcapi as hcapi_, job as job_, tui as tui_

READY = ('idle', 'done')
START_WAIT = 60  # seconds new and start wait for an agent's first status
SEND_WAIT = 15  # seconds a typed line has to move the agent's status
STATUS = 'com.superlogical.terminal.program_status'


class RexError(RuntimeError):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code  # the rex CLI's exit status: 3 not found, 4 no server


def rex(*args, as_json=False, timeout=15):
    """One rex command's output (parsed when as_json); RexError when it fails, with Rex's own exit status."""
    try:
        done = subprocess.run([os.environ.get('REX', 'rex'), '--autostart=false', *args], capture_output=True, text=True,
                              timeout=timeout)
    except FileNotFoundError:
        raise RexError('the Rex CLI was not found (REX, default rex on PATH): inside a Rex pane it is $REX_BIN_DIR/rex; '
                       'set REX to it') from None
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RexError(f'rex {args[0]} did not answer ({base_.line(error)})') from None
    if done.returncode == 4:
        raise RexError('Rex is not running: open the Rex app (stampede never starts its server)', 4)
    if done.returncode:
        said = base_.line(done.stderr or done.stdout).removeprefix('Error: ')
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
    return json.loads(path.read_text()) if path.is_file() else {'session': '', 'tabs': {}, 'agents': {}}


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
    """(session, block) of an agent of the job; ValueError when it has no pane on record."""
    data = load(job)
    entry = data['agents'].get(name)
    if not entry or not data['session']:
        raise ValueError(f'{name} has no Rex pane on record in {Path(job) / "rex.json"}')
    return data['session'], entry['block']


# what Rex shows
def status(session, block):
    """The agent's status record in the block ({} when nothing there reports one); RexError code 3 when it is gone."""
    records = rex('do', STATUS, '-s', session, '-b', block, as_json=True).get('records') or []
    return records[0] if records and isinstance(records[0], dict) else {}


def focused(session, block):
    """True when the block is the focused block of its session's active window: the owner may be typing there. The
    server cannot say which session the owner looks at, so this counts every session as looked at; and when Rex does not
    answer, it cannot tell, so True."""
    try:
        seen = rex('session', 'inspect', session, '--json', as_json=True)
    except RexError:
        return True
    return any(w.get('window_id') == seen.get('active_window_id') and w.get('focused_block_id') == block
               for w in seen.get('windows') or [])


def screen(session, block, lines=30):
    """The block's last lines with their styles (the TUI's prompt checks read the dim placeholder). Rex writes a run of
    spaces as ESC[<n>C: turned back into spaces."""
    vt = rex('capture', '-s', session, '-b', block, '--format=vt', '--trim')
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
        status(data['session'], entry['block'])
    except RexError as error:
        if error.code == 3:
            return
        raise
    raise ValueError(f'{agent} has a Rex pane already ({entry["block"]}): tell it; if its CLI ended, the owner closes that '
                     'pane in Rex first, or start it under another name')


def open_session(job, label, cwd, lead, argv):
    """A new session for the job, its first tab `lead` running the lead's CLI (argv); returns the lead's block."""
    made = rex('new', label, '-c', str(cwd), '--window', 'lead', '--keep-open', '--json', '--', *launch(job, argv), as_json=True)
    session, window = made['session_id'], made['initial_windows'][0]['window_id']
    block = made['initial_windows'][0]['block_ids'][0]
    with recording(job) as data:  # recorded before the rename, so a failed rename never loses the live lead
        data.update(session=session, label=label, tabs={'lead': window}, agents={lead: {'block': block, 'tab': 'lead'}})
    rex('block', 'rename', '-s', session, block, lead)
    return session, block


def open_pane(job, agent, tab, cwd, argv):
    """A pane for an agent, running its CLI (argv), focus left where it is: the first agent of a tab opens it (rex run),
    the next splits beside the tab's last agent. Returns (session, block)."""
    with recording(job) as data:
        session = data['session']
        free(job, agent, data)
        beside = [e['block'] for e in data['agents'].values() if e['tab'] == tab]
        place = ('--label', agent, '-c', str(cwd), '--focus=false', '--keep-open', '--json', '--', *launch(job, argv))
        made = None
        if tab in data['tabs'] and beside:
            # ponytail: the tab's last agent anchors the split; only a pane the owner closed (exit 3) falls back to a new
            # tab, since a timeout says nothing of whether the split was made
            try:
                made = rex('split', '-s', session, '-b', beside[-1], '--split', 'right', *place, as_json=True)
            except RexError as error:
                if error.code != 3:
                    raise
        new_tab = made is None
        if new_tab:
            made = rex('run', '-s', session, *place, as_json=True)
            data['tabs'][tab] = made['window_id']
        block = made['block_ids'][0]
        data['agents'][agent] = {'block': block, 'tab': tab}
    if new_tab:  # named once the agent is on record, so a failed rename never loses it
        rex('window', 'rename', '-s', session, made['window_id'], tab)
    return session, block


def wait_started(session, block, timeout=None):
    """'started' once the agent reports idle, done or working; 'blocked' when it waits at a dialog, or reports nothing
    by the timeout (Codex reports nothing at its trust dialog)."""
    deadline = time.monotonic() + (START_WAIT if timeout is None else timeout)
    while True:
        state = status(session, block).get('state', '')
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
    session, block = where(job, name)
    with (Path(job) / f'.rex-send.{name}.lock').open('a') as lock:  # one tell at a time per agent: checks, line, Enter
        fcntl.flock(lock, fcntl.LOCK_EX)
        return send_locked(name, session, block, text, kind)


def send_locked(name, session, block, text, kind):
    def failed(why):
        return False, f'FAILED {name} ({why})'
    try:
        before = status(session, block)
    except RexError as error:
        return failed('its pane is gone' if error.code == 3 else base_.line(error))
    state = before.get('state', '')
    if not state:
        return failed('not a live agent: nothing in its pane reports a status')
    if focused(session, block):
        return failed('the owner is focused on its pane')
    if state == 'working':
        return failed('working: tell it after its turn')
    if state == 'blocked':
        return failed('blocked at a dialog: the owner answers it in Rex')
    if state not in READY:
        return failed('status ' + state)
    shown = screen(session, block)
    if not (tui_.claude_prompt_empty(shown) if kind == 'claude' else tui_.composer_empty(shown)):
        return failed('a draft is in its prompt, or a prompt stampede does not know: stampede never clears one')
    line = ''.join(' ' if ord(c) < 32 or ord(c) == 127 else c for c in text).strip()
    exiting = line in ('/exit', '/quit')
    rex('send', '-s', session, '-b', block, '--', line)
    rex('send-key', '-s', session, '-b', block, 'enter')
    moved, now = settle(session, block, before, exiting, SEND_WAIT)
    if not moved and not exiting and now.get('state') in READY and not focused(session, block) and dropped(session, block, line):
        rex('send-key', '-s', session, '-b', block, 'enter')  # the CLI dropped the Enter: once more
        moved, now = settle(session, block, before, exiting, 10)
    if moved == 'exited':
        return True, f'SUBMITTED {name} (the agent exited)'
    if moved:
        return True, 'SUBMITTED ' + name
    return failed(f'status before: {state}, now: {now.get("state") or "none"}')


def settle(session, block, before, exiting, seconds):
    """('moved' | 'exited' | '', the last record) within seconds: working or blocked, or a new done, is a submit."""
    deadline, now = time.monotonic() + seconds, {}
    while True:
        try:
            now = status(session, block)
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


def dropped(session, block, line):
    """The line still sits in the prompt as typed: the last prompt row holds its start and nothing else."""
    if line.startswith('/'):
        return False
    rows = [tui_.ESCAPE.sub('', row) for row in screen(session, block).splitlines()]
    prompts = [re.sub(r'^\s*[»›❯>][\s\xa0]', '', row).rstrip() for row in rows if re.match(r'\s*[»›❯>][\s\xa0]', row)]
    return bool(prompts) and len(prompts[-1]) >= min(len(line), 30) and line.startswith(prompts[-1])


# the lead, for wait and tell
def lead_alive(job):
    """False when the lead's pane is gone, the watcher heard its CLI end (Rex keeps the last status after an exit), or
    nothing in it reports a status; True on any other doubt."""
    try:
        session, block = where(job, job_.roster(job)[1])
        path = Path(job) / 'rex-events.json'
        if path.is_file() and json.loads(path.read_text()).get(block, {}).get('gone'):
            return False
        return bool(status(session, block).get('state'))
    except RexError as error:
        return error.code != 3
    except ValueError:
        return True


def card(job, name):
    """The agent's screen when it waits at a question card (Claude's 'Enter to select'), else ''."""
    try:
        shown = tui_.ESCAPE.sub('', screen(*where(job, name), lines=40))
    except (RexError, ValueError):
        return ''
    return shown if 'Enter to select' in shown else ''


# status heard from Rex: herdr-event-rex runs rex-watch.lua in each open job's session; it hands each event to heard()
WATCH = Path(__file__).with_name('rex-watch.lua')
POST = base_.SCRIPTS.parent.parent / 'grokbot-herdr/scripts/herdr-event-post'
HOOK_WAIT = 10  # seconds after Rex heard a turn end or an exit that an agent's own hook has to write its line
WATCH_EVERY, RESTART_AFTER = 5, 30  # seconds between the watcher's looks at the open jobs; between starts for one job


def open_jobs():
    """{key: (job, session)} for every open Rex job: its marker in jobs/ names a job whose rex.json has a session."""
    folder, found = job_.events_dir() / 'jobs', {}
    for marker in sorted(folder.glob('rex-*')) if folder.is_dir() else []:
        with contextlib.suppress(OSError, ValueError):
            job = Path(marker.read_text().strip())
            if base_.REX_KEY.fullmatch(marker.name) and key(job) == marker.name and load(job)['session']:
                found[marker.name] = job, load(job)['session']
    return found


def watch():
    """herdr-event-rex: one rex-watch.lua per open Rex job, each naming its job's session (rex do -s), started within
    WATCH_EVERY seconds of the job's start and stopped once it is finished; one that ends (its session closed) is started
    again after RESTART_AFTER seconds while the job is open. Writes <HERDR_EVENTS_HOME>/rex/heartbeat each look, which
    stampede doctor --rex reads. One at a time: a second one exits 0."""
    state = Path(os.environ.get('HERDR_EVENTS_HOME') or Path.home() / '.herdr-events').expanduser() / 'rex'
    state.mkdir(parents=True, exist_ok=True)
    with (state / 'watch.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('herdr-event-rex is already running')
            return 0
        env = {**os.environ, 'STAMPEDE_REX_HANDLER': str(base_.SCRIPTS / 'fleet-job')}
        children = {}  # key -> (session, process, when started)
        try:
            while True:
                jobs = open_jobs()
                for name, (session, child, started) in list(children.items()):
                    wanted = jobs.get(name, (None, None))[1] == session
                    if not wanted and child.poll() is None:
                        print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} stopped watching {session}: its job is finished', flush=True)
                        child.terminate()
                        child.wait()
                    if not wanted or (child.poll() is not None and time.monotonic() - started > RESTART_AFTER):
                        del children[name]
                for name, (job, session) in jobs.items():
                    if name not in children:
                        print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} watching {session} for {job}', flush=True)
                        cli = os.environ.get('REX', 'rex')
                        try:
                            children[name] = session, subprocess.Popen(
                                [cli, '--autostart=false', 'do', '-s', session, str(WATCH)], env=env,
                                stdin=subprocess.DEVNULL), time.monotonic()
                        except OSError as error:
                            print(f'herdr-event-rex: cannot run {cli} ({error.strerror}): set REX in ~/.config/stampede/config '
                                  'to the Rex CLI', file=sys.stderr, flush=True)
                            return 1
                beat = state / f'.heartbeat.{os.getpid()}'
                beat.write_text(f'{int(time.time())} {len(children)}\n')
                os.replace(beat, state / 'heartbeat')
                time.sleep(WATCH_EVERY)
        finally:
            for _, child, _ in children.values():
                if child.poll() is None:
                    child.terminate()


def told(job, agent, since, since_at, word):
    """True when the agent's own hook spoke after byte since of inbox.log (time since_at): for a turn (word TURN) a TURN,
    QUESTION or REPORT line, or its report record rewritten (a Stop hook with nothing new to say); for an end, GONE."""
    job = Path(job)
    path = job / 'inbox.log'
    rows = path.read_bytes()[since:].decode('utf-8', 'replace').splitlines() if path.is_file() else []
    if word == 'GONE':
        return any(row.startswith('GONE ' + agent + ' ') or row == 'GONE ' + agent for row in rows)
    record = job / 'hooks' / (agent + '.json')
    reports = json.loads(record.read_text()).get('reports', []) if record.is_file() else []
    marks = ('TURN ' + agent, *('REPORT ' + r for r in reports))
    seen = job / 'hooks' / ('reported-' + agent + '.json')
    return (any(row == m or row.startswith(m + ' ') for row in rows for m in marks)
            or any(row.startswith('QUESTION ' + agent + ':') for row in rows)
            or seen.is_file() and seen.stat().st_mtime >= since_at)


def heard(event):
    """One event rex-watch.lua heard in a job's session: {event: status (state, kind, app) | exited (exit_code) | closed,
    session, block, at}. Only a pane stampede opened in an open job's own session counts; prints what it did.
    - A worker's turn end (done, or idle right after working) or end (its CLI exited, or its pane closed): the TURN or
      GONE line its own hook writes, when that hook wrote none within HOOK_WAIT seconds.
    - The lead's turn end with inbox lines its file hook did not take: a deliverer, which makes the hook fire again.
    - Every agent, as Herdr's plugin and watchdog post them on the TUI: done, blocked, idle right after working, and dead
      (it ended while working or blocked, unless it exited 0 by itself), through herdr-event-post, which routes them by
      the job's owner tag and keeps a plain turn end on the machine while the job is open."""
    from . import owner as owner_
    session = str(event.get('session', ''))
    job = next((j for j, s in open_jobs().values() if s == session), None)
    block, what, state = str(event.get('block', '')), event.get('event'), str(event.get('state', ''))
    name = next((n for n, e in load(job)['agents'].items() if e['block'] == block), None) if job else None
    if name is None:
        return 0
    lead, inbox = name == job_.roster(job)[1], job / 'inbox.log'
    size, at = inbox.stat().st_size if inbox.is_file() else 0, float(event.get('at') or time.time())
    check = post = None
    with (job / 'rex-events.json.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = job / 'rex-events.json'
        seen = json.loads(path.read_text()) if path.is_file() else {}
        pane = seen.setdefault(block, {'since': 0, 'since_at': 0})  # first heard: any line of its own counts
        before = pane.get('state', '')
        if pane.get('gone'):
            return 0
        if what == 'status':
            pane['state'] = state
            if state == 'working' and before != 'working':
                pane.update(since=size, since_at=at)
            turn = state == 'done' or (state == 'idle' and before == 'working')
            post = state if turn or state == 'blocked' else None
            check = 'TURN' if turn else None
        elif what in ('exited', 'closed'):
            pane['gone'] = True
            check = 'GONE'
            code = event.get('exit_code')
            post = 'dead' if before in ('working', 'blocked') and not (what == 'exited' and code == 0) else None
        since, since_at = pane['since'], pane['since_at']
        temporary = job / f'.rex-events.json.{os.getpid()}'
        temporary.write_text(json.dumps(seen) + '\n')
        os.replace(temporary, path)
    if check and not lead:
        while not told(job, name, since, since_at, check) and time.time() < at + HOOK_WAIT:
            time.sleep(0.5)
        if not told(job, name, since, since_at, check):
            code = event.get('exit_code')
            why = 'pane closed' if what == 'closed' else f'exited exit {code if code not in (None, -1) else "-"}'
            line = f'TURN {name} (heard from Rex: {state})' if check == 'TURN' else f'GONE {name} (heard from Rex: {why})'
            owner_.notify_lead(job, line)
            print(line)
    if check == 'TURN' and lead and tui_.unread(job, name):
        tui_.deliver_soon(job)
        print('DELIVER ' + name)
    if post:
        relay(job, name, block, post, before, event)
    return 0


def relay(job, name, block, state, before, event):
    """The bot's event for one pane, with the fields Herdr's plugin sends that Rex can give: agent is the agent's name."""
    data = load(job)
    payload = {'source': 'rex', 'state': state, 'previous_state': before, 'pane': block, 'session': data['session'],
               'workspace': key(job), 'workspace_label': data.get('label', ''), 'tab': data['agents'][name]['tab'],
               'agent': name, 'job': str(Path(job).absolute()),
               **{k: str(event[k]) for k in ('kind', 'app') if event.get(k)}}
    if event.get('event') != 'closed':
        with contextlib.suppress(RexError):
            payload['output_tail'] = '\n'.join(rex('capture', '-s', data['session'], '-b', block, '--trim').splitlines()[-40:])
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):  # queued before it sends: a slow send is the flusher's
        subprocess.run([str(POST), json.dumps(payload)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=30)
    print(f'RELAY {state} {name}')  # herdr-event-post sends it, or keeps an open job's plain turn end home
