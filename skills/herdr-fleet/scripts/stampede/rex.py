"""A job on Rex (docs/REX.md): one Rex session per job, a tab (Rex: window) per workstream, a pane (Rex: block) per
agent. Every call goes through rex(), which never starts a server (--autostart=false), names the job's server (-S) and
always names the job's session (-s), so a job only ever touches its own session. <job>/rex.json records the server, the
session, the tabs and each agent's block."""
import collections, contextlib, fcntl, io, json, os, re, subprocess, sys, time
from pathlib import Path

from . import base as base_, hcapi as hcapi_, job as job_, leads as leads_, settings as settings_, tui as tui_

READY = ('idle', 'done')
START_WAIT = 60  # seconds new and start wait for an agent's first status
SEND_WAIT = 15  # seconds a typed line has to move the agent's status
STILL = 1.5  # seconds the screen of a lead that reports no status must stand still before a line is pasted
QUIET = 5  # seconds such a lead's screen must stand still at start, its program running, before it counts as started
SHOWN_WAIT = 5  # seconds a pasted line has to show on the screen before stampede gives up on it, with no Enter
# A typed lead (any lead but Claude) is its session's focused pane, so the deliverer types its inbox there past the focus
# rule, under every other rule of send. False: nothing is typed into it while its pane is focused, which on Rex is always.
TYPE_INTO_FOCUSED_LEAD = True
STATUS = 'com.superlogical.terminal.program_status'
PLATFORM = base_.SCRIPTS.parent.parent / 'grokbot-herdr/scripts/herdr-platform'
FIND = '. "$1" && if herdr_rex_cli; then printf "%s\\0%s\\0" "$herdr_rex" "$herdr_rex_from"; else printf "%s\\n" "$herdr_rex_fix"; exit 1; fi'  # NUL: no path holds one


Pane = collections.namedtuple('Pane', 'server session block')  # where an agent is: '' as server is this computer's own


class RexError(RuntimeError):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code  # the rex CLI's exit status: 3 not found, 4 no server


def cli():
    """(path, where it came from) of the Rex CLI, as herdr_rex_cli in herdr-platform finds it, the one lookup the shell
    scripts and install.sh share; it reads REX from the settings file too. RexError with its fix when there is none."""
    try:
        done = subprocess.run(['/bin/bash', '-c', FIND, 'herdr_rex_cli', str(PLATFORM)], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RexError(f'could not look for the Rex CLI ({base_.line(error)})') from None
    found = done.stdout.split('\0')
    if done.returncode or len(found) != 3:
        raise RexError(done.stdout.strip() or f'could not look for the Rex CLI ({base_.line(done.stderr) or "exit " + str(done.returncode)})')
    return found[0], found[1]


def rex(*args, server='', as_json=False, timeout=15):
    """One rex command's output (parsed when as_json); RexError when it fails, with Rex's own exit status. The server is
    the job's (-S); with none, this computer's own: REX_SERVER is read once, by new, and never again."""
    env = {k: v for k, v in os.environ.items() if k != 'REX_SERVER'}
    try:
        done = subprocess.run([cli()[0], '--autostart=false', *(['-S', server] if server else []), *args],
                              capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RexError(f'rex {args[0]} did not answer ({base_.line(error)})') from None
    said = base_.line(done.stderr or done.stdout).removeprefix('Error: ')
    if done.returncode == 4 and server:
        raise RexError(f'the Rex server at {server} does not answer ({said}); stampede never starts a server', 4)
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
        mine = rex('whoami', '--json', as_json=True).get('host_id')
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
    return Pane(data.get('server', ''), data['session'], entry['block'])


# what Rex shows
RANK = ('blocked', 'working')  # a pane's state from its status records: blocked wins, then working, then the newest


def records(pane):
    """Every status record in the block ([] when nothing there reports one); RexError code 3 when it is gone."""
    return [r for r in rex('do', STATUS, '-s', pane.session, '-b', pane.block, server=pane.server, as_json=True).get('records') or [] if isinstance(r, dict)]


def record_id(record, n):
    """A record's id as the watcher hears it: a program's own record has none (''); its others, their own or #n."""
    return str(record.get('id', '' if n == 0 else f'#{n}'))


def status(pane):
    """The block's status record that speaks for it (RANK; {} when none); RexError code 3 when it is gone."""
    found = records(pane)
    return next((r for state in RANK for r in found if r.get('state') == state), found[0] if found else {})


def pane_state(held):
    """A pane's one state from all its live status records ({id: [state, order]}): blocked if any is, else working if
    any is, else the one that changed last; '' with none."""
    states = [r[0] for r in held.values()]
    return next((state for state in RANK if state in states), max(held.values(), key=lambda r: r[1])[0] if held else '')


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
    the job's key, as on Core, since Rex runs it in the login shell's environment, not the caller's. STAMPEDE_JOB_DIR
    names the job, so the owner's relay hooks in the pane send its events only to the bot in its owner file, finished
    or not, and none when it names none."""
    return [*hcapi_.launch_env(job, key(job)), 'STAMPEDE_JOB_DIR=' + str(Path(job).absolute()), *argv]


def free(job, agent, data=None):
    """Refuse a name whose recorded pane is still there: a CLI at its startup dialog reports no status, and an ended one
    leaves its pane (--keep-open), so only a pane that is gone (exit 3) frees the name."""
    data = data or load(job)
    entry = data['agents'].get(agent)
    if not entry:
        return
    try:
        status(Pane(data.get('server', ''), data['session'], entry['block']))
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


LINES = {'columns': 'right', 'rows': 'below'}  # helpers.layout other than grid: each pane splits the tab's last agent this way


def rects(seen, window):
    """{block: [x, y, width, height]} of the window's panes in a `session inspect` answer, in fractions of the window
    (tests/fixtures/rex-session-inspect.json); {} when it holds none."""
    found, nodes = {}, [layer.get('layout') or {} for w in seen.get('windows') or [] if w.get('window_id') == window
                        for layer in w.get('layers') or []]
    while nodes:
        node = nodes.pop()
        if node.get('block_id') and len(node.get('rect') or ()) == 4:
            found[node['block_id']] = node['rect']
        split = node.get('split') or {}
        nodes += [split[side] for side in ('before', 'after') if isinstance(split.get(side), dict)]
    return found


def anchors(job, data, tab, beside):
    """(anchor, direction) for a new pane in the tab, in the order to try. helpers.layout grid: the tab's largest agent
    pane as Rex lays it out now (on a tie the newest), right when it is wide (2 * width > height: a window is about twice
    as wide as tall in cells), else below; so 2 goes right of 1, 3 below 2, 4 below 1. columns (rows): right of (below)
    the tab's last agent. Then, and when the layout cannot be read, right of each agent from the newest back, as before."""
    line = LINES.get(settings_.current(job).get('helpers.layout'))
    later = [(block, line or 'right') for block in reversed(beside)]
    if line or not beside:
        return later
    try:
        laid = rects(rex('session', 'inspect', data['session'], '--json', server=data.get('server', ''), as_json=True), data['tabs'].get(tab))
    except RexError:
        return later
    ours = [(round(laid[b][2] * laid[b][3], 6), n, b) for n, b in enumerate(beside) if b in laid]
    if not ours:
        return later
    block = max(ours)[2]
    width, height = laid[block][2:]
    return [(block, 'right' if 2 * width > height else 'below')] + [a for a in later if a[0] != block]


def open_pane(job, agent, tab, cwd, argv):
    """A pane for an agent, running its CLI (argv), focus left where it is: the first agent of a tab opens it (rex run),
    the next splits a pane of the tab's agents as anchors() places it. Returns its Pane."""
    with recording(job) as data:
        server, session = data.get('server', ''), data['session']
        free(job, agent, data)
        beside = [e['block'] for e in data['agents'].values() if e['tab'] == tab]
        place = ('--label', agent, '-c', str(cwd), '--focus=false', '--keep-open', '--json', '--', *launch(job, argv))
        made = None
        for anchor, how in anchors(job, data, tab, beside):
            # A closed pane (exit 3) lets us try the next. A timeout may have made the split.
            try:
                made = rex('split', '-s', session, '-b', anchor, '--split', how, *place, server=server, as_json=True)
                break
            except RexError as error:
                if error.code != 3:
                    raise
        new_tab = made is None
        if new_tab:
            made = rex('run', '-s', session, *place, server=server, as_json=True)
            data['tabs'][tab] = made['window_id']
        block = made['block_ids'][0]
        data['agents'].pop(agent, None)  # a restarted agent is now the newest split target
        data['agents'][agent] = {'block': block, 'tab': tab}
    if new_tab:  # named once the agent is on record, so a failed rename never loses it
        rex('window', 'rename', '-s', session, made['window_id'], tab, server=server)
    return Pane(server, session, block)


def wait_started(pane, kind, worker=False, timeout=None):
    """'started' once the agent reports idle, done or working; 'blocked' when Rex shows it at a dialog; else, by the
    timeout, the state it shows then, '' when it reported none: no status yet, which is no proof of a dialog (Codex reports
    none at its trust dialog, and a slow start none yet). A lead (not a worker) that reports no status is 'quiet' sooner: once its
    program runs, its screen stood still for QUIET seconds and, where its row has a prompt reader (leads.get), that prompt
    reads empty, it is as started as stampede can tell, and is typed into by the rules for a lead with no status (send).
    A reader that says not empty (a dialog, a draft, a screen it does not know) keeps the wait. A Claude agent's screen is read too until
    its pane works: on Claude's MCP prompt with the safe choice selected (base.claude_mcp_prompt) stampede presses Esc
    once, never twice; after that key blocked is the answer only at the timeout, since a blocked record may still be the
    prompt's own. No other kind ever gets that key, whatever its screen reads."""
    deadline = time.monotonic() + (START_WAIT if timeout is None else timeout)
    pressed, still, since = False, None, time.monotonic()
    while True:
        state = status(pane).get('state', '')
        if kind == 'claude' and not pressed and state != 'working' and mcp_prompt(pane):
            rex('send-key', '-s', pane.session, '-b', pane.block, base_.MCP_KEY, server=pane.server)
            print(base_.MCP_SKIPPED)
            pressed = True
            continue
        if state in READY + ('working',):
            return 'started'
        if (state == 'blocked' and not pressed) or time.monotonic() > deadline:
            return state
        if not state and not worker:  # a worker keeps the whole wait: its first record may come late
            shown, empty = quiet_screen(pane), leads_.get(kind).empty
            if shown != still:
                still, since = shown, time.monotonic()
            elif shown is not None and time.monotonic() - since >= QUIET and (not empty or empty(shown)):
                return 'quiet'
        time.sleep(0.5)


def unseen(agent, kind, started):
    """The one line new and start print for a lead stampede cannot fully see (wait_started said started or quiet), '' for
    one that reports its status and has a prompt reader."""
    if started == 'quiet' and leads_.get(kind).empty:
        return (f'{agent} reports no status to Rex, so stampede cannot see whether it works or waits at a dialog: it pastes a '
                f'line only while its program runs, its screen stands still and its prompt reads empty, and presses Enter only '
                f'once the paste shows')
    if started == 'quiet':
        return (f'{agent} reports no status to Rex, so stampede cannot see whether it works, waits at a dialog or holds a draft: '
                f'it pastes a line only while its program runs and its screen stands still, presses Enter only once the paste '
                f'shows, and a draft left in its prompt goes with that line')
    if not leads_.get(kind).empty:
        return (f'stampede cannot read {agent}\'s prompt: it pastes a line only while Rex shows {agent} idle or done, presses '
                f'Enter only once the paste shows, and a draft left in its prompt goes with that line')
    return ''


def quiet_screen(pane):
    """The block's screen while its program runs, None when it does not or Rex does not answer."""
    try:
        return screen(pane) if running(pane) else None
    except RexError:
        return None


def call(pane, method, args=None):
    """One method of a block (rex block call), its JSON answer."""
    return rex('block', 'call', '-s', pane.session, '-b', pane.block, method, *([json.dumps(args)] if args else []), server=pane.server, as_json=True)


def running(pane):
    """True while the program Rex started in the block runs: it has not exited, and a process is there."""
    seen = call(pane, 'process')
    return seen.get('last_exit') is None and bool(seen.get('child'))


def pastes(pane):
    """True when the block's program has turned on bracketed paste, so a paste arrives as one paste and never as keys."""
    return any(m.get('name') == 'bracketed_paste' and m.get('set') for m in call(pane, 'modes').get('modes') or [])


def flat(shown):
    """A screen or a line with its styles, spaces and box rules taken out, so a line a CLI wrapped reads as one."""
    return re.sub(r'[\s│┃║|]+', '', tui_.ESCAPE.sub('', shown))


def shows(before, after, line):
    """True when the screen after a paste holds the line's end once more than the screen before it did."""
    tail = flat(line)[-40:]
    return bool(tail) and flat(after).count(tail) > flat(before).count(tail)


def mcp_prompt(pane):
    """base.claude_mcp_prompt on the block's screen; a screen Rex does not give is no prompt."""
    try:
        return base_.claude_mcp_prompt(screen(pane))
    except RexError:
        return False


# telling an agent: herdr-send's rules on Rex
def send(job, name, text, kind, lead=False):
    """Type one line into an agent's pane and press Enter, under every rule of herdr-send: never into the pane the
    owner is focused on, a working agent, one held at a dialog or a pane with no agent; never over a draft (refused,
    never cleared: on Rex the draft may be the owner's); submitted only when the status moves. (ok, line).
    lead: the deliverer typing a lead's inbox or brief pointer, which alone may type into a focused pane
    (TYPE_INTO_FOCUSED_LEAD), and alone may type into a lead whose pane reports no status, by send_locked's rules for it."""
    pane = where(job, name)
    with (Path(job) / f'.rex-send.{name}.lock').open('a') as lock:  # one tell at a time per agent: checks, line, Enter
        fcntl.flock(lock, fcntl.LOCK_EX)
        return send_locked(name, pane, text, kind, lead and TYPE_INTO_FOCUSED_LEAD, lead,
                           Path(job) / f'.rex-send.{name}.held')


def send_locked(name, pane, text, kind, past_focus=False, lead=False, held=None):
    """send under its lock. The rule is chosen by what the pane reports now and what stampede can read of its prompt:
    - a status and a prompt reader (leads.get(kind).empty): typed only while idle or done into a prompt that reads
      empty, then Enter; it counts once the status moves (an Enter the CLI dropped is pressed once more);
    - a status and no reader: idle or done, then the line is pasted with no Enter, and Enter follows only once the paste
      shows on its screen; it counts once the status moves. A draft left in its prompt goes with the line;
    - a lead with no status: only while its program runs and its screen stood still for STILL seconds (and its prompt
      reads empty where it has a reader), the same paste, Enter once it shows; it counts once the screen moves after the
      Enter and, where it has a reader, its prompt reads empty again or is gone from its screen. A worker with no
      status is no live agent.
    A paste goes only into a program that turned on bracketed paste. After a paste that did not show, or a line that
    did not count, nothing more is typed into the pane until its screen changed (held)."""
    def failed(why):
        return False, f'FAILED {name} ({why})'
    try:
        before = status(pane)
        if held and held.is_file():
            now, kept = screen(pane), held.read_text()
            if not kept:  # held while its screen could not be read: the screen seen now is the one to change
                held.write_text(now)
            if not kept or now == kept:
                return failed('a line stampede pasted may still sit in its prompt: nothing more is typed there until its screen changes')
            held.unlink()
    except RexError as error:
        return failed('its pane is gone' if error.code == 3 else base_.line(error))
    state, empty = before.get('state', ''), leads_.get(kind).empty
    if not state and not lead:
        return failed('not a live agent: nothing in its pane reports a status')
    if not past_focus and focused(pane):
        return failed('the owner is focused on its pane')
    if state == 'working':
        return failed('working: tell it after its turn')
    if state == 'blocked':
        return failed('blocked at a dialog: the owner answers it in Rex')
    if state and state not in READY:
        return failed('status ' + state)
    line = ''.join(' ' if ord(c) < 32 or ord(c) == 127 else c for c in text).strip()
    if not state or not empty:
        try:
            return paste(name, pane, line, empty, before if state else None, held)
        except RexError as error:
            return failed(base_.line(error))
    shown = screen(pane)
    if not empty(shown):
        return failed('a draft is in its prompt, or a prompt stampede does not know: stampede never clears one')
    exiting = line in ('/exit', '/quit')
    rex('send', '-s', pane.session, '-b', pane.block, '--', line, server=pane.server)
    rex('send-key', '-s', pane.session, '-b', pane.block, 'enter', server=pane.server)
    moved, now = settle(pane, before, exiting, SEND_WAIT)
    if not moved and not exiting and now.get('state') in READY and (past_focus or not focused(pane)) and dropped(pane, line):
        rex('send-key', '-s', pane.session, '-b', pane.block, 'enter', server=pane.server)  # the CLI dropped the Enter: once more
        moved, now = settle(pane, before, exiting, 10)
    if moved == 'exited':
        return True, f'SUBMITTED {name} (the agent exited)'
    if moved:
        return True, 'SUBMITTED ' + name
    return failed(f'status before: {state}, now: {now.get("state") or "none"}')


def paste(name, pane, line, empty, before, held):
    """send for a pane stampede cannot fully read: before is its status record, None for a lead that reports none. From
    the moment the paste is sent until the line counts, the pane is held: an empty hold file first, which a failure
    fills with the screen it saw, and which stays empty when Rex stopped answering (send_locked fills it at its next
    look), so no way out of here lets a second paste follow."""
    if held:
        held.unlink(missing_ok=True)
    sent = paste_held(name, pane, line, empty, before, held)
    if sent[0] and held:
        held.unlink(missing_ok=True)
    return sent


def paste_held(name, pane, line, empty, before, held):
    def failed(why, hold=None):
        if hold is not None and held:
            held.write_text(hold)
        return False, f'FAILED {name} ({why})'
    if before is None:
        if not running(pane):
            return failed('its program is not running')
        shown = screen(pane)
        time.sleep(STILL)
        if screen(pane) != shown:
            return failed('it reports no status and its screen is moving: tell it once it stands still')
    else:
        shown = screen(pane)
    if empty and not empty(shown):
        return failed('a draft is in its prompt, or a prompt stampede does not know: stampede never clears one')
    if not pastes(pane):
        return failed('its program has not turned on bracketed paste, so a paste would arrive as keys: stampede types nothing')
    if held:
        held.write_text('')
    call(pane, 'input', {'parts': [{'paste': line}]})
    deadline, now = time.monotonic() + SHOWN_WAIT, shown
    while not shows(shown, now, line):
        if time.monotonic() > deadline:
            return failed('the paste did not show on its screen, so no Enter was pressed; it may sit in its prompt: '
                          'nothing more is typed there until its screen changes', now)
        time.sleep(0.25)
        now = screen(pane)
    rex('send-key', '-s', pane.session, '-b', pane.block, 'enter', server=pane.server)
    if before is not None:
        moved, after = settle(pane, before, False, SEND_WAIT)
        if moved:
            return True, 'SUBMITTED ' + name
        return failed(f'status before: {before.get("state")}, now: {after.get("state") or "none"}; the line may sit in its '
                      'prompt: nothing more is typed there until its screen changes', screen(pane))
    # With a reader the line counts once its prompt reads empty again, or once SEND_WAIT passed with no prompt on its
    # screen (None: a dialog the line opened), so only a prompt seen holding text says the line did not go. With no
    # reader it counts once the screen moved at all, which cannot tell a line sent from one still in a prompt while
    # something else on the screen moved (docs/REX.md).
    deadline, after = time.monotonic() + SEND_WAIT, now
    while after == now or (empty and not empty(after)):
        if time.monotonic() > deadline:
            if empty and after != now and empty(after) is None:
                break
            return failed(('its prompt still holds text after the Enter' if empty and after != now else
                           'its screen did not move after the Enter') + '; the line may sit in its prompt: nothing more is '
                          'typed there until its screen changes', after)
        time.sleep(0.25)
        after = screen(pane)
    return True, 'SUBMITTED ' + name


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
    """False only when the lead's pane is gone or the watcher heard its CLI end (Rex keeps the last status after an exit);
    True on any other doubt. A pane with no status record is not gone: it may wait at a dialog that reports none, so the
    front door's wait goes on to its card, or keeps waiting."""
    try:
        pane = where(job, job_.roster(job)[1])
        if pane_record(job, pane.block).get('ended'):
            return False
        status(pane)  # Rex answers for a pane that is there, records or not
        return True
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


# status heard from Rex: herdr-event-rex runs rex-watch.lua in each open job's session; it hands each event to heard()
WATCH = Path(__file__).with_name('rex-watch.lua')
POST = base_.SCRIPTS.parent.parent / 'grokbot-herdr/scripts/herdr-event-post'
HOOK_WAIT = 10  # seconds after Rex heard a turn end or an exit that an agent's own hook has to write its line
BEAT_FRESH = 60  # seconds a heartbeat counts for, as stampede doctor --rex reads it
WATCH_EVERY, RESTART_AFTER, STOP_WAIT = 5, 30, 5  # seconds between the watcher's looks at the open jobs; from a job's
# watch ending to its next start; that a watch being stopped has to exit before it is killed
LOOKS = 3  # reads of a pane's records before a snapshot that keeps losing to newer events gives up (look)
BUSY = ('working', 'blocked')  # a turn under way: blocked is a dialog within it


def open_jobs():
    """{key: (job, session)} for every open Rex job: its marker in jobs/ names a job whose rex.json has a session."""
    folder, found = job_.events_dir() / 'jobs', {}
    for marker in sorted(folder.glob('rex-*')) if folder.is_dir() else []:
        with contextlib.suppress(OSError, ValueError):
            job = Path(marker.read_text().strip())
            if base_.REX_KEY.fullmatch(marker.name) and key(job) == marker.name and load(job)['session']:
                found[marker.name] = job, load(job)['session']
    return found


def stop(child):
    """Stop one watch: STOP_WAIT seconds to exit, then killed, so one that hangs never holds up the others."""
    child.terminate()
    try:
        child.wait(timeout=STOP_WAIT)
    except subprocess.TimeoutExpired:
        child.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(timeout=STOP_WAIT)


def watch():
    """herdr-event-rex: one rex-watch.lua per open Rex job, each naming its job's session (rex do -s), started within
    WATCH_EVERY seconds of the job's start and stopped once it is finished. One that ends (its session closed, or rex do
    failed) starts again RESTART_AFTER seconds after it ended, while the job is open. Each look writes
    <HERDR_EVENTS_HOME>/rex/heartbeat, which stampede doctor --rex reads: the time, then one line per open job, its key,
    its watch and its session. A watch is watched once its listener acknowledged it (each gets its own token,
    STAMPEDE_REX_LISTENER, kept in listener/<key> before it starts; its attach, done, writes the token in ack/<key>:
    attach), attaching while it runs without that, and down once it ended. One at a time: a second one exits 0."""
    state = watch_dir()
    state.mkdir(parents=True, exist_ok=True)
    with (state / 'watch.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('herdr-event-rex is already running')
            return 0
        env = {**os.environ, 'STAMPEDE_REX_HANDLER': str(base_.SCRIPTS / 'fleet-job')}
        children, started = {}, 0  # key -> [session, process, its token, when it was seen ended]
        try:
            while True:
                jobs, now = open_jobs(), time.monotonic()
                for name, entry in list(children.items()):
                    session, child, _, ended = entry
                    if jobs.get(name, (None, None))[1] != session:
                        if child.poll() is None:
                            print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} stopped watching {session}: its job is finished', flush=True)
                            stop(child)
                        del children[name]
                        for gone in (state / 'ack' / name, state / 'listener' / name):
                            with contextlib.suppress(OSError):
                                gone.unlink()
                    elif ended is None and child.poll() is not None:
                        entry[3] = now
                        print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} the watch of {session} ended (exit {child.returncode}): '
                              f'again in {RESTART_AFTER}s', flush=True)
                    elif ended is not None and now - ended >= RESTART_AFTER:
                        del children[name]
                for name, (job, session) in jobs.items():
                    if name not in children:
                        print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} watching {session} for {job}', flush=True)
                        try:
                            program = cli()[0]
                        except RexError as error:
                            print(f'herdr-event-rex: {error}', file=sys.stderr, flush=True)
                            return 1
                        started += 1
                        token = f'{os.getpid()}.{started}.{time.time_ns()}'
                        keep(state / 'listener' / name, token)  # the one listener whose attach can make the job watched
                        try:
                            server = load(job).get('server')
                            child_env = {**env, 'STAMPEDE_REX_SESSION': session, 'STAMPEDE_REX_LISTENER': token}
                            if server is not None:
                                child_env.pop('REX_SERVER', None)
                            children[name] = [session, subprocess.Popen(
                                [program, '--autostart=false', *(['-S', server] if server else []), 'do', '-s', session, str(WATCH)],
                                env=child_env, stdin=subprocess.DEVNULL),
                                token, None]
                        except OSError as error:
                            print(f'herdr-event-rex: cannot run {program} ({error.strerror}): set REX in ~/.config/stampede/config '
                                  'to the Rex CLI', file=sys.stderr, flush=True)
                            return 1
                rows = [str(int(time.time()))] + [
                    f'{name} {"down" if child.poll() is not None else "watched" if acked(name) == token else "attaching"} {session}'
                    for name, (session, child, token, _) in sorted(children.items())]
                beat = state / f'.heartbeat.{os.getpid()}'
                beat.write_text('\n'.join(rows) + '\n')
                os.replace(beat, state / 'heartbeat')
                time.sleep(WATCH_EVERY)
        finally:
            for _, child, _, _ in children.values():
                if child.poll() is None:
                    stop(child)


def watch_dir():
    """<HERDR_EVENTS_HOME>/rex: the watcher's lock, heartbeat and acknowledgements."""
    return Path(os.environ.get('HERDR_EVENTS_HOME') or Path.home() / '.herdr-events').expanduser() / 'rex'


def acked(name):
    """The token of the listener whose attach last read every pane of the job keyed name, '' when none did."""
    with contextlib.suppress(OSError):
        return (watch_dir() / 'ack' / name).read_text().strip()
    return ''


def watched(job):
    """True while the watcher's heartbeat, under BEAT_FRESH seconds old, shows the job watched: Rex then numbers each of
    its panes' turns (heard)."""
    try:
        rows = (watch_dir() / 'heartbeat').read_text().splitlines()
        if time.time() - int(rows[0]) > BEAT_FRESH:
            return False
    except (OSError, ValueError, IndexError):
        return False
    return any(row.split()[:2] == [key(job), 'watched'] for row in rows[1:])


@contextlib.contextmanager
def panes(job):
    """<job>/rex-events.json under its lock, written back whole: {block: its pane's record}, the one record of each
    pane's turns and end, which the watcher and the agents' own hooks share (claim). state and before: its last status
    and the one before it, made from all its live status records (records: {id: [state, order]}, pane_state); seq:
    transitions heard, each its own episode; turn: turns begun; line: [turn, by, at], the
    last turn whose TURN line is written, by its hook or by Rex's watcher, and when; gone: who wrote its GONE line;
    ended: Rex heard it exit or close, so nothing later of it counts; noticed: the transition last made an alert;
    pending: {episode: alert} for a bot's job, each kept until the relay takes it (deliver)."""
    job = Path(job)
    with (job / 'rex-events.json.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = job / 'rex-events.json'
        seen = json.loads(path.read_text()) if path.is_file() else {}
        yield seen
        temporary = job / f'.rex-events.json.{os.getpid()}'
        temporary.write_text(json.dumps(seen) + '\n')
        os.replace(temporary, path)


def claim(job, block, word, by, write, turn=None, at=None):
    """Writes a pane's TURN (word TURN) or GONE line with write(), and True, unless it is written already, so each turn
    and each end gets one line whoever comes first: the agent's own hook (by hook), or the watcher (by rex) once no hook
    wrote it within HOOK_WAIT. The record of it is kept only once write() returned, under the lock, so a failed write
    stops no later one. A turn is the pane's turn as Rex numbers it (heard): a hook ends the current one, and the
    watcher turn, the one it heard end; a second claim of a turn, of either kind, writes nothing. While the job is not
    watched, Rex numbers no turn, so a hook's end of a turn already written is the next turn. A pane ends once."""
    with panes(job) as seen:
        pane = seen.setdefault(block, {'turn': 0, 'seq': 0})
        if word == 'GONE':
            if pane.get('gone'):
                return False
            write()
            pane['gone'] = by
            return True
        line = pane.get('line') or [-1, '', 0]
        if by == 'hook':
            if line[0] >= pane['turn']:
                if watched(job):
                    return False
                pane['turn'] += 1  # ponytail: with no watch, two hooks for one turn are two lines; the watch tells them apart
            turn = pane['turn']
        elif line[0] >= turn:
            return False
        write()
        pane['line'] = [turn, by, at or time.time()]
        return True


def written(job, block, word, turn):
    """True once a pane's TURN line for turn (word TURN), or its GONE line, is written (claim)."""
    pane = pane_record(job, block)
    return bool(pane.get('gone')) if word == 'GONE' else (pane.get('line') or [-1])[0] >= turn


@contextlib.contextmanager
def finishing(job, alone=False):
    """<job>/rex-finish.lock: each event the watcher hands over holds it shared (hear), a job's finish holds it alone, so
    an alert heard before finish goes before its done, and an event that waited for finish counts for nothing."""
    with (Path(job) / 'rex-finish.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if alone else fcntl.LOCK_SH)
        yield


def hear(event):
    """fleet-job _rex-event: one event of an open job's session heard (heard) under that job's finish lock, shared."""
    session = str(event.get('session', ''))
    job = next((j for j, s in open_jobs().values() if s == session), None)
    if not job:
        return 0
    with finishing(job):
        return 0 if (Path(job) / 'finished').is_file() else heard(event)


def heard(event):
    """One event rex-watch.lua heard in a job's session: status (one status record's state, kind and app, every change at
    once), removed (the records one callback removed, records: one change, so a blocked pane emptied as it exits stays
    blocked), notice (a record's done, blocked or idle that held for its debounce), exited
    (exit_code), closed, or attach (its watch just began); and from attach, snapshot (every record Rex shows now). Each
    names its record (record). The pane's state is made from all its live records (pane_state), so a separate
    permission record that is blocked keeps the pane blocked. Only a pane stampede opened in an open job's own session
    counts; prints what it did.
    - A worker's turn end (done, or idle right after working or blocked) or end (its CLI exited, or its pane closed):
      its TURN or GONE line, when its own hook wrote none within HOOK_WAIT seconds (claim).
    - The lead's turn end with inbox lines it was not given: a deliverer, which makes a Claude lead's file hook fire
      again and types them into a Codex lead's pane.
    - In a bot's job, as Herdr's plugin and watchdog post them on the TUI: the notice of a done, a blocked or an idle
      right after a turn, and dead (it ended while busy, unless it exited 0 by itself), to that bot only: kept in the
      pane's record by episode until the relay takes it, and sent then, and at each later event of the job or attach
      (deliver), even once the pane is gone. A job started locally or by a front door keeps them on this machine."""
    from . import owner as owner_
    session = str(event.get('session', ''))
    job = next((j for j, s in open_jobs().values() if s == session), None)
    if job and event.get('event') == 'attach':
        return attach(job, str(event.get('listener', '')))
    block, what, state = str(event.get('block', '')), event.get('event'), str(event.get('state', ''))
    name = next((n for n, e in load(job)['agents'].items() if e['block'] == block), None) if job else None
    if name is None:
        if job:
            write_due(job)
            deliver(job)
        return 0
    lead, at = name == job_.roster(job)[1], float(event.get('at') or time.time())
    check = post = None
    with panes(job) as seen:
        pane = seen.setdefault(block, {'turn': 0, 'seq': 0})
        if pane.get('ended'):
            what = None  # nothing later of an ended pane counts: only its alerts still waiting go
        now, before = pane.get('state', ''), pane.get('before', '')
        held = pane.setdefault('records', {})
        if what == 'status' and state:
            pane['order'] = pane.get('order', 0) + 1
            held[str(event.get('record', ''))] = [state, pane['order']]
        elif what == 'removed':  # every record one removal callback names, as one change
            for gone in event.get('records') or [event.get('record', '')]:
                held.pop(str(gone), None)
        elif what == 'snapshot' and event.get('version', pane.get('version', 0)) != pane.get('version', 0):
            what = None  # read before a newer event of this pane was heard: it never overwrites that (look reads again)
        elif what == 'snapshot':  # at attach, the records Rex shows now are every live one
            held.clear()
            for n, record in enumerate(event.get('records') or []):
                if record.get('state'):
                    pane['order'] = pane.get('order', 0) + 1
                    held[record_id(record, n)] = [str(record['state']), pane['order']]
            pane['snapshot'] = event.get('snapshot')
        if what in ('status', 'removed', 'snapshot'):
            pane['version'] = pane.get('version', 0) + 1
            state = pane_state(held) or now  # no record left: the last state stands until it ends
        if what in ('status', 'removed', 'snapshot') and state != now:  # the same state again is no news
            pane.update(state=state, before=now, seq=pane['seq'] + 1)
            if state in BUSY and now not in BUSY:  # working, or a dialog (blocked), after a turn end: a turn begins
                pane['turn'] += 1
            elif state == 'done' or (state == 'idle' and now in BUSY):
                if now not in BUSY and not event.get('attach'):
                    pane['turn'] += 1  # a turn whose start Rex never reported is a turn of its own; at an attach, the
                    # state on record is old, and a turn the watch missed was its hook's to tell
                check = 'TURN'
        elif what == 'notice' and state == now and pane.get('noticed') != pane['seq']:
            pane['noticed'] = pane['seq']
            if state in ('done', 'blocked') or (state == 'idle' and before in BUSY):
                post = state
        elif what in ('exited', 'closed'):
            pane['ended'], check, before = True, 'GONE', now
            if now in BUSY and not (what == 'exited' and event.get('exit_code') == 0):
                post = 'dead'
        turn, seq = pane['turn'], pane['seq']
        if check and not lead:  # due until it is written, by its hook or here (write_due), even when a write fails
            code = event.get('exit_code')
            why = 'pane closed' if what == 'closed' else f'exited exit {code if code not in (None, -1) else "-"}'
            line = f'TURN {name} (heard from Rex: {state})' if check == 'TURN' else f'GONE {name} (heard from Rex: {why})'
            pane.setdefault('due', []).append([check, turn, line, at])
        if post and job_.job_owner(job):
            pane.setdefault('pending', {})[f'{block}:{"gone" if check == "GONE" else seq}'] = {
                'state': post, 'before': before, 'agent': name, 'tab': load(job)['agents'][name]['tab'], 'event': what, 'at': at,
                **{k: str(event[k]) for k in ('kind', 'app') if event.get(k)}}
    if check and not lead:
        while time.time() < at + HOOK_WAIT and not written(job, block, check, turn):
            time.sleep(0.5)
    if check == 'TURN' and lead and tui_.unread(job, name):
        tui_.deliver_soon(job)
        print('DELIVER ' + name)
    write_due(job)
    deliver(job)
    return 0


def write_due(job):
    """The job's TURN and GONE lines due (heard), oldest first: each written once its hook had HOOK_WAIT seconds to write
    it, unless one was written already (claim). One whose write fails (inbox.log cannot be written) stays due, with the
    rest of its pane's, for the job's next event or attach, so the handler never fails on it."""
    from . import owner as owner_
    with panes(job) as seen:
        due = [(block, item) for block, pane in seen.items() for item in pane.get('due') or []]
    failed = set()
    for block, item in due:
        word, turn, line, at = item
        if block in failed or time.time() < at + HOOK_WAIT:
            continue  # behind a line not written yet, or its own handler still gives the hook its time
        try:
            if claim(job, block, word, 'rex', lambda: owner_.notify_lead(job, line), turn, at):
                print(line)
        except OSError as error:
            failed.add(block)
            print(f'NOT WRITTEN {line}: {error.strerror or error}')
            continue
        with panes(job) as seen:
            left = seen.get(block, {}).get('due') or []
            if item in left:
                left.remove(item)


def attach(job, listener=''):
    """A job's watch just began, at the watcher's start or again after a gap: each pane's records as Rex shows them now
    are heard as its records (snapshot) and a notice each, so a lead already at a dialog is reported, and a pane gone
    meanwhile as closed. A state already on record is no news, and a transition is relayed once (noticed). The ack:
    only the listener the watcher expects (listener/<key>) acknowledges, so an older one never replaces it. Once every
    pane was read, its token goes in ack/<key> (watch), and the job is watched: ATTACH ok. ATTACH retry when a pane could
    not be read (rex-watch.lua attaches again, later), ATTACH stale for another listener."""
    read = [look(job, entry['block']) for entry in load(job)['agents'].values()]
    write_due(job)
    expected = (watch_dir() / 'listener' / key(job))
    current = bool(listener) and expected.is_file() and expected.read_text().strip() == listener
    if current and all(read):
        keep(watch_dir() / 'ack' / key(job), listener)
        print('ATTACH ok')
    elif current:
        print(f'ATTACH retry: {read.count(False)} pane(s) could not be read')
    elif listener:
        print('ATTACH stale: not the listener this job is watched by')
    deliver(job)
    return 0


def keep(path, text):
    """path holds text, written whole (a temporary file, then a rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f'.{path.name}.{os.getpid()}'
    temporary.write_text(text + '\n')
    os.replace(temporary, path)


def look(job, block):
    """One pane's records as Rex shows them now, heard as its records (snapshot) and a notice each; a pane gone, as
    closed: at an attach, and once a pane is on record (registered). Rex is read outside the panes lock, so a snapshot
    names the pane's version it was read at, and one read before a newer event of the pane counts for nothing: read
    again, up to LOOKS times. A pane whose program ended is read already: nothing later of it counts (heard), though
    Rex keeps its pane open. False when Rex did not answer, or every read lost that race."""
    data = load(job)
    event = {'session': data['session'], 'block': block, 'attach': True}
    for _ in range(LOOKS):
        if pane_record(job, block).get('ended'):
            return True
        version = pane_record(job, block).get('version', 0)
        try:
            found = records(Pane(data.get('server'), data['session'], block))
        except RexError as error:
            if error.code == 3:  # its pane is gone
                heard({**event, 'at': time.time(), 'event': 'closed'})
            return error.code == 3
        token = os.urandom(8).hex()
        heard({**event, 'at': time.time(), 'event': 'snapshot', 'records': found, 'version': version, 'snapshot': token})
        if pane_record(job, block).get('snapshot') == token or pane_record(job, block).get('ended'):
            break
    else:
        return False
    event['at'] = time.time()
    for n, record in enumerate(found):
        if record.get('state'):
            heard({**event, 'event': 'notice', 'record': record_id(record, n), 'state': record['state'],
                   'kind': record.get('kind'), 'app': record.get('effective_app') or record.get('app')})
    return True


def registered(job, block, tries=1):
    """A pane just put on record in an open job: what it reported before, which the watcher heard of a pane it did not
    know yet and so let go, is heard now as at an attach. Quiet: its lines are the watcher's own. False when that read
    failed (tries reads, a second apart): new and start read it again, up to LOOKS times, once Rex answered for the pane
    (wait_started), or a dialog it showed before it was on record, which never changes, would never be heard. Under the job's finish lock, shared, as the watcher's own
    events: a pane registered as finish runs is heard before its done, and not at all once the job is finished."""
    with finishing(job), contextlib.redirect_stdout(io.StringIO()):
        for n in range(tries):
            if (Path(job) / 'finished').is_file() or look(job, block):
                return True
            if n + 1 < tries:
                time.sleep(1)
        return False


def pane_record(job, block):
    """A pane's record in <job>/rex-events.json as it is now: replaced whole, so read with no lock."""
    path = Path(job) / 'rex-events.json'
    return (json.loads(path.read_text()) if path.is_file() else {}).get(block, {})


def deliver(job, flush=True):
    """The job's alerts the relay has not taken yet, oldest first, each dropped from its pane's record once it takes it;
    stops at the first it does not take, which waits for the job's next event or attach, or its finish. Two at once are
    one event: herdr-event-post keeps one per episode (event_id). Returns how many still wait. flush False: queued only
    (finish flushes once its lock is free)."""
    with panes(job) as seen:
        waiting = sorted(((alert.get('at', 0), block, episode, alert) for block, pane in seen.items()
                          for episode, alert in (pane.get('pending') or {}).items()), key=lambda w: w[0])
    for n, (_, block, episode, alert) in enumerate(waiting):
        if not relay(job, block, episode, alert, flush):
            return len(waiting) - n
        with panes(job) as seen:
            (seen.get(block, {}).get('pending') or {}).pop(episode, None)
    return 0


def relay(job, block, episode, alert, flush=True):
    """The bot's event for one alert of a pane of its job (deliver), with the fields Herdr's plugin sends that Rex can
    give (agent is the agent's name), for the owner recorded at new and no other route (--owned: held here when it has
    none); episode names the transition, so a repeat is one event and the next is new. Prints what herdr-event-post did
    with it: queued, kept on this machine, held or failed; True once it took it (exit 0), False when it did not."""
    owner, data, state, name = job_.job_owner(job), load(job), alert['state'], alert['agent']
    payload = {'source': 'rex', 'state': state, 'previous_state': alert.get('before', ''), 'pane': block,
               'session': data['session'], 'workspace': key(job), 'workspace_label': data.get('label', ''), 'tab': alert.get('tab', ''),
               'agent': name, 'job': str(Path(job).absolute()), 'owner': owner, 'event_id': episode,
               **{k: alert[k] for k in ('kind', 'app') if alert.get(k)}}
    if alert.get('event') != 'closed':
        with contextlib.suppress(RexError):
            payload['output_tail'] = '\n'.join(rex('capture', '-s', data['session'], '-b', block, '--trim', server=data.get('server')).splitlines()[-40:])
    try:
        done = subprocess.run([str(POST), '--owned', '--echo', *([] if flush else ['--queue-only']), json.dumps(payload)], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=30)
        said, took = (done.stdout.strip().splitlines() or [f'exit {done.returncode}'])[-1], done.returncode == 0
    except subprocess.TimeoutExpired as error:  # queued first: a slow send is the flusher's
        out = error.stdout.decode() if isinstance(error.stdout, bytes) else error.stdout or ''
        said = (out.strip().splitlines() or ['no answer in 30 s'])[-1]
        took = said.startswith('queued ')
    except OSError as error:
        said, took = f'not posted ({error.strerror})', False
    print(f'RELAY {state} {name}: {said}')
    return took
