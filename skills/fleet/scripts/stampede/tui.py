"""The Herdr TUI path: typing into panes, the deliverer and launching agents in panes."""
import fcntl, json, os, re, signal, subprocess, sys, time
from datetime import datetime
from pathlib import Path

from . import base as base_, job as job_, hcapi as hcapi_, herdrapi as herdrapi_, out as out_, send as send_, settings as settings_

HERDR_SEND = base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-send'


def herdr_send(job, name, text):
    """Type one prompt into the lead's pane with herdr-send: (submitted, its one line). The lead's own inbox and brief
    pointer alone go into a pane the owner looks at (HERDR_SEND_PAST_FOCUS, as on Rex):
    herdr-send then fails on a draft it can read there and never clears it. A send that has not finished in
    DELIVER_SEND seconds is stopped with its children and counts as not submitted."""
    with subprocess.Popen([str(HERDR_SEND), name, text],
                          env={**os.environ, 'FLEET_JOB_DIR': str(Path(job).absolute()), 'HERDR_SEND_PAST_FOCUS': '1'},
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, start_new_session=True) as sent:
        try:
            said = sent.communicate(timeout=DELIVER_SEND)[0]
        except subprocess.TimeoutExpired:
            os.killpg(sent.pid, signal.SIGKILL)
            sent.communicate()
            return False, f'FAILED {name}: herdr-send did not finish in {DELIVER_SEND} s'
    return sent.returncode == 0, said.strip()


def kinds():
    """The agents the Herdr TUI starts, read from `herdr agent start --help` ([possible values: ...]); None when that
    cannot be read, so Herdr's own refusal shows instead."""
    try:
        done = subprocess.run([os.environ.get('HERDR', 'herdr'), 'agent', 'start', '--help'], capture_output=True, text=True,
                              timeout=DELIVER_CALL, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r'--kind\b.*?\[possible values: ([^\]]*)\]', done.stdout, re.S)
    return [kind.strip() for kind in found.group(1).split(',') if kind.strip()] if found else None


def check_kind(kind):
    """Refuse a lead Herdr does not start, before anything is made."""
    known = kinds()
    if known is not None and kind not in known:
        raise ValueError(f'Herdr does not start {kind}, so it cannot lead a job on the Herdr TUI; Herdr starts '
                         f'{", ".join(known)} (herdr agent start --help)')


def type_pointer(job, agent, who, brief, pointer, kind):
    """A typed lead's brief pointer, typed now rather than left in its inbox for the deliverer, so a failure shows here.
    It waits up to POINTER_WAIT seconds for the lead to be ready (see ready: idle or done, and its prompt empty where
    its row has a reader, else a still screen), then types: herdr-send's SUBMITTED line. Not seen ready by then, Herdr not
    answering, or a send that fails: 1 and a BLOCKED line with the tell that hands the brief over, nothing typed."""
    deadline = time.monotonic() + POINTER_WAIT
    try:
        while True:
            found = ready(agent, kind)
            if time.monotonic() >= deadline:  # a look that ends after the wait does not count, ready or not
                raise ValueError(f'not ready in {POINTER_WAIT} s: busy, at a dialog or with a draft in its prompt')
            if found:
                break
            time.sleep(1)
        submitted, said = herdr_send(job, agent, pointer)
    except ValueError as error:
        submitted, said = False, str(error)
    if submitted:
        return out_.said(said)
    out_.emit('BLOCKED', f'BLOCKED {agent}: its brief pointer did not go in ({base_.line(said)}); fix that, then stampede tell {job} {who} "Read {brief}"',
              agent=agent, reason=base_.line(said), retry=f'stampede tell {job} {who} "Read {brief}"')
    return 1


def deliver_soon(job):
    """Wake the lead: a detached deliverer types its unread inbox lines into its pane once it is idle, then exits. For a
    Claude lead on the Herdr TUI it is the backstop to its file hook (see deliver)."""
    job = Path(job).absolute()
    (job / 'hooks').mkdir(exist_ok=True)
    base_.detach([sys.executable, '-I', base_.SCRIPTS / 'fleet_job.py', '_deliver', job], job / 'hooks' / 'deliver.log')


DELIVER_EVERY, DELIVER_FOR, DELIVER_MAX = 5, 4 * 3600, 500  # seconds between looks, seconds one deliverer waits, characters per prompt
# Claude Code 2.1.332 shows a typed prompt of about 800 characters or more as '[Pasted text #1]' (live, 25 Nov 2026): a
# prompt of the deliverer's stays in its own words in the box, so a lone placeholder there is never its own, and its
# box stays short enough (about 11 rows in a 50-column pane) for its prompt line to show.
DELIVER_CALL, DELIVER_SEND = 15, 120  # seconds a Herdr look and a herdr-send may take before the deliverer stops waiting
POINTER_WAIT = 30  # seconds a typed lead's brief pointer waits for it to be ready, as on Herdr Core
SETTLE = 1.5  # seconds the screen of a lead with no draft check must stay the same before a line is typed
HOOK_GRACE = 30  # seconds a Claude lead's own file hook has to take a line before the deliverer types it


def wakes(job):
    """True when a deliverer serves this job's lead: a typed lead (any but Claude: it has no file hook), and a Claude lead
    on the Herdr TUI or Rex, whose file hook can miss a change (Claude Code's file watcher dropped two in one live job on
    24 Nov 2026)."""
    kind = job_.lead_kind(job)
    return job_.typed(kind) or job_.backend(job) in ('tui', 'rex')


def wake_lead(job):
    """After a line for the lead is written: start a deliverer when one serves it."""
    if wakes(job):
        deliver_soon(job)


def deliver(job):
    """Type a typed lead's unread inbox lines (inbox/<lead>.md and inbox.log) into its pane while it is idle or done,
    the owner looking at it or not, until none is unread (a Herdr Core job: deliver_core, after typing_unsafe says it may
    type at all).
    A typed lead on Rex: the same loop through rex.send, which types into the lead's pane past the focus rule
    (rex.TYPE_INTO_FOCUSED_LEAD) and under every other rule of send. A Claude lead on Rex: deliver_rex, which types nothing.
    A Claude lead on the Herdr TUI: its file hook reads the lines and moves the same offsets, so the deliverer first
    gives it HOOK_GRACE seconds and then types only what the hook did not take, once the lead is idle with an empty prompt;
    it exits at once when Herdr shows no Claude agent in the lead's name. A prompt that holds only the deliverer's own
    earlier text (pending) counts as empty: herdr-send clears it and types the unread lines again.
    One deliverer at a time: another one exits at once, and the one running looks
    again after letting go of its lock, so a line written meanwhile is never stranded. A read offset moves only after
    herdr-send says SUBMITTED. Exit 3 when the lead stayed busy, drafting or gone for DELIVER_FOR seconds; exit 4
    at once when Herdr does not answer (a deliverer started inside a sandbox without network), so it never holds the lock.
    ponytail: polls Herdr every DELIVER_EVERY seconds while it waits; a Herdr event stream would replace the polling."""
    from . import relay as relay_, rex as rex_
    job = Path(job).absolute()
    lead = job_.roster(job)[1]
    kind = job_.lead_kind(job)
    if not wakes(job):
        return 0
    if job_.backend(job) == 'core':
        hcapi_.target(job)
        return relay_.deliver_core(job, lead)
    rex = job_.backend(job) == 'rex'
    if rex and kind == 'claude':
        return deliver_rex(job, lead)
    if kind == 'claude':  # only a live Claude agent in the lead's name: anything else is not this deliverer's to type into
        try:
            if herdrapi_.herdr('agent', 'get', lead, timeout=DELIVER_CALL).get('agent', {}).get('agent') != 'claude':
                return 0
        except herdrapi_.HerdrError:
            return 0
        except ValueError as error:
            print(f'{datetime.now():%Y-%m-%d %H:%M} CANNOT REACH HERDR ({base_.line(error)}): left for the next deliverer')
            return 4
        time.sleep(HOOK_GRACE)  # the hook usually takes the line within a second; the deliverer is for one it missed
    deadline = time.monotonic() + DELIVER_FOR
    while True:
        with (job / 'hooks' / '.deliver.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0  # the deliverer running sees this line once it lets go
            while unread(job, lead):
                if time.monotonic() > deadline:
                    print(f'{datetime.now():%Y-%m-%d %H:%M} GAVE UP after {DELIVER_FOR}s: {lead} stayed busy, drafting or gone')
                    gave_up(job, lead)
                    return 3
                try:  # on Rex, rex.send checks the status, the prompt and a draft itself
                    if (rex or ready(lead, kind, ours=pending(job, lead))) and type_unread(job, lead):
                        continue
                except (ValueError, rex_.RexError) as error:  # the next kick from outside the sandbox delivers the line
                    print(f'{datetime.now():%Y-%m-%d %H:%M} CANNOT REACH {"REX" if rex else "HERDR"} ({base_.line(error)}): left for the next deliverer')
                    return 4
                time.sleep(DELIVER_EVERY)
        if not unread(job, lead):
            return 0


def deliver_rex(job, lead):
    """A Claude lead on Rex, HOOK_GRACE seconds after a line or once the watcher heard it end a turn: each watched file
    whose lines its file hook still has not taken (a bot's reply in inbox/<lead>.md, inbox.log) gets one more line,
    UNREAD, which changes that file again, so its hook fires and takes every line since its read offset, once. Under the
    hook's own lock, so none is taken in between. Nothing is typed: the lead is its session's focused pane, where
    herdr-send's rules type nothing, and a yes typed there stays the owner's."""
    time.sleep(HOOK_GRACE)  # the hook usually takes the line within a second; the deliverer is for one it missed
    with (job / 'hooks' / '.deliver.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        with (job / 'hooks/.wake.lock').open('a') as wake:
            fcntl.flock(wake, fcntl.LOCK_EX)
            for path in watched(job, lead, True):
                lines = new_lines(job, lead, path.resolve())[0]
                if lines:  # straight into the file, never through notify_lead, which would start another deliverer
                    base_.append(path, f'UNREAD {lead}: your file hook did not take the {len(lines)} line(s) before this one '
                                       f'in {path.name}; they come with it')
                    print(f'{datetime.now():%Y-%m-%d %H:%M} UNREAD {lead} {path.name} {len(lines)}')
    return 0


def gave_up(job, lead):
    """Tell whoever started the job, once, that the lead's lines stayed unread: a blocked event through the relay (a job
    marker never holds it back), so the bot or the owner can look. A relay that fails is only logged here."""
    workspace = (Path(job) / 'workspace').read_text().strip() if (Path(job) / 'workspace').is_file() else ''
    event = {'source': 'stampede', 'state': 'blocked', 'kind': 'undelivered', 'job': str(Path(job).absolute()), 'agent': lead,
             'msg': f'{lead} has unread inbox lines that could not be typed for {DELIVER_FOR // 60} minutes: it stayed busy, '
                    f'drafting or gone. Read its pane, then stampede tell {Path(job).absolute()} lead "<text>".',
             **({'workspace': workspace} if base_.WS_ID.fullmatch(workspace) else {})}
    try:
        subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-event-post'), json.dumps(event)],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=DELIVER_CALL)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f'{datetime.now():%Y-%m-%d %H:%M} NOT POSTED: {base_.line(error)}')


def screen_of(agent):
    """The agent's visible screen with its text styles (ANSI), or as plain text from a Herdr that cannot give styles;
    a ValueError when Herdr does not answer in DELIVER_CALL seconds."""
    read = [os.environ.get('HERDR', 'herdr'), 'agent', 'read', agent, '--source', 'visible', '--lines', '30']
    try:
        styled = subprocess.run(read + ['--format', 'ansi'], capture_output=True, text=True, timeout=DELIVER_CALL)
        if styled.returncode == 0:
            return styled.stdout
        return subprocess.run(read, capture_output=True, text=True, timeout=DELIVER_CALL).stdout
    except subprocess.TimeoutExpired:
        raise ValueError(f'herdr agent read did not answer in {DELIVER_CALL} s') from None


ESCAPE = base_.ESCAPE
# Codex's footer of hints, whole or cut to fit a narrow pane, with or without its warnings count: the row it hides
# behind a draft, keeping only the count.
CODEX_RULE = re.compile('─+')  # the row under the prompt line of Codex 0.177's composer
CODEX_FOOTER = re.compile(r' *(← for agents( ·( \?( for( [a-z]*)?)?)?)?|\? for shortcuts)( +⚠ .*)?')
SPARKLE = re.compile('[' + chr(0x2800) + '-' + chr(0x28ff) + ']')  # Codex's startup sparkles, braille dots: not text


def composer_empty(screen):
    """True when a Codex screen's prompt holds no draft. An empty Codex composer is its prompt line (», ›, ❯ or > in
    column 0) holding a dim placeholder, one blank row, its status rows, and a footer of hints as the last row. While anything is
    typed Codex hides the hints and keeps only a warnings count ('⚠ 2 warnings · f2 to view') on that row, and a
    composer taller than the pane scrolls, with ↑ and ↓ at its right edge. The footer began with '? for shortcuts'
    on 3 Nov 2026 and reads '← for agents · ? for shortcuts' on Codex 0.167.1 (11 Nov 2026). Codex 0.170.0, checked
    live on Linux in Herdr 0.9.5 panes 24 to 131 columns wide on 20 Nov 2026, cuts it to fit a narrow pane:
    '← for agents · ? for short', '← for agents   ⚠ 2 warnings · f2 to view', '← for agents ⚠ 2 · f2', or
    '← for agents' alone. So the last row must be such a footer and nothing else, the row under the prompt line must
    be blank (a draft's next line sits there), and the prompt line must hold no scroll arrow. In a screen read with
    its styles (screen_of), the prompt line must also hold Codex's dim placeholder: typed text is never dim, so a
    draft that quotes the footer in a pane too short for the status rows is still a draft. Any other screen is a
    draft. Live tests: tests/fixtures/codex-0.170. Codex 0.177.3 (read live in tmux and in a Rex pane on 17 Dec 2026,
    tests/fixtures/codex-0.177) draws a rule above and below its composer, so the row under the prompt line is that rule,
    not a blank row; a draft's second line still sits between the two, and its footer reads 'tab to queue message'."""
    lines = [[(SPARKLE.sub(' ', char), dim) for char, dim in send_.cells(row)] for row in screen.splitlines()]
    rows = [''.join(char for char, _ in line).rstrip() for line in lines]
    while rows and not rows[-1]:
        rows.pop()
    prompts = [i for i, row in enumerate(rows) if re.match(r'[»›❯>]( |$)', row)]  # column 0: a draft's lines are indented
    if not prompts or prompts[-1] >= len(rows) - 2 or len([row for row in rows[prompts[-1]:] if row]) > 8:
        return False
    prompt = rows[prompts[-1]]
    under = rows[prompts[-1] + 1]
    if (under and not CODEX_RULE.fullmatch(under)) or '↑' in prompt or '↓' in prompt or not CODEX_FOOTER.fullmatch(rows[-1]):
        return False
    if '\x1b[' not in screen:  # plain text: a placeholder and a draft look alike
        return True
    shown = [(char, dim) for char, dim in lines[prompts[-1]][len(prompt) - len(prompt.lstrip()) + 1:] if char.strip()]
    return bool(shown) and all(dim for _, dim in shown) and any(char.isalpha() for char, _ in shown)


def claude_prompt_empty(screen):
    """True when a Claude screen's prompt holds no draft: its last prompt line (❯ in column 0) shows nothing after the
    marker but Claude's dim placeholder, if anything, and the next row is the box's lower border. Any other screen is a
    draft. Read live from Claude Code 2.1.331 in a Herdr 0.9.5 pane on 24 Nov 2026: '❯' and a no-break space, or that
    and a dim 'Try "..."'."""
    lines = [send_.cells(row) for row in screen.splitlines()]
    rows = [''.join(char for char, _ in line).rstrip() for line in lines]
    prompts = [i for i, row in enumerate(rows) if row.startswith('❯')]
    if not prompts or prompts[-1] + 1 >= len(rows) or not rows[prompts[-1] + 1].lstrip().startswith('─'):
        return False
    shown = [(char, dim) for char, dim in lines[prompts[-1]][1:] if char.strip()]
    return not shown or ('\x1b[' in screen and all(dim for _, dim in shown))


def ready(agent, kind='codex', ours=((), None)):
    """An idle or done lead may receive its own inbox even while focused. Use its prompt reader when available.
    Only an unfocused Claude or Codex prompt can have our earlier text cleared. With no reader, wait for
    a steady screen. A draft left there may go with the line."""
    try:
        shown = herdrapi_.herdr('agent', 'get', agent, timeout=DELIVER_CALL).get('agent', {})
    except herdrapi_.HerdrError:
        return False
    if shown.get('agent_status') not in ('idle', 'done'):
        return False
    from . import leads as leads_
    empty = leads_.get(kind).empty
    screen = screen_of(agent)
    if not empty:
        time.sleep(SETTLE)
        return screen_of(agent) == screen
    if shown.get('focused') or kind not in ('claude', 'codex'):
        return empty(screen)
    texts, marker = ours
    shown, cut = send_.shape(screen)
    return (empty(screen) or send_.holds(screen, texts, lone=False, clipped=False)
            or bool(marker) and not cut and re.sub(r'\s+', '', shown).startswith(re.sub(r'\s+', '', marker)))


def pending(job, lead):
    """(texts, marker) for ready: the deliverer's own text that may still sit in the lead's prompt. texts: the last
    texts it typed there (typed-<lead>.json) and the text it would type now. Clearing one loses nothing: its lines are
    unread and typed again, or were delivered, and a copy Claude left in the prompt after a slow submit would be a
    second one. marker: before any record (a prompt left by stampede 0.2.5), a prompt that starts with our mark,
    [fleet-job inbox for <lead>, not typed by the owner], is ours. An owner's draft, our text with a word of theirs
    added, a paste placeholder alone (DELIVER_MAX keeps ours in their own words), or a box whose prompt line is off
    the screen (its hidden start may be the owner's) is never ours."""
    typed = typed_record(job, lead)
    found = unread(job, lead)
    texts = (typed or {}).get('texts', []) + ([inbox_text(lead, found)] if found else [])
    return texts, None if typed else mark(lead)


def remember(job, lead, text):
    """Note a text the deliverer types into the lead's prompt: its last 5."""
    texts = [t for t in (typed_record(job, lead) or {}).get('texts', []) if t != text] + [text]
    (Path(job) / 'hooks' / ('typed-' + lead + '.json')).write_text(json.dumps({'texts': texts[-5:]}) + '\n')


def typed_record(job, lead):
    """typed-<lead>.json, or None when there is none or it does not parse (then only our mark tells our text)."""
    try:
        typed = json.loads((Path(job) / 'hooks' / ('typed-' + lead + '.json')).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(typed, dict) or not isinstance(typed.get('texts'), list):
        return None
    return {'texts': [t for t in typed['texts'] if isinstance(t, str)]}


def mark(lead):
    return f'[fleet-job inbox for {lead}, not typed by the owner]'


def unread(job, agent):
    """[(path, lines, offset after them)] for each watched file of the lead with complete lines it has not been given."""
    job = Path(job).absolute()
    with (job / 'hooks/.wake.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return [(path, *found) for path in watched(job, agent, True) for found in [new_lines(job, agent, path.resolve())]
                if found[0]]


def type_unread(job, lead, limit=None):
    """One prompt with every unread line, marked as from fleet-job; the offsets move only once herdr-send submitted it.
    On Herdr Core a send can end with no answer (None): the lines may have been typed or not, so they are never typed
    again. Their offsets move, with no acknowledgement of a reopen's line among them, and the lead is owed a pointer to
    them (point_owed), which says where to read them."""
    from . import relay as relay_, rex as rex_
    found = unread(job, lead)
    text = inbox_text(lead, found)
    if job_.backend(job) == 'core':
        submitted, said = relay_.send_core(job, lead, text, limit)
    elif job_.backend(job) == 'rex':
        submitted, said = rex_.send(job, lead, text, job_.lead_kind(job), lead=True)
    else:
        remember(job, lead, text)
        submitted, said = herdr_send(job, lead, text)
    print(f'{datetime.now():%Y-%m-%d %H:%M} {said}')
    if submitted is not False:
        with (Path(job) / 'hooks/.wake.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if submitted is None:
                relay_.owe(job, lead, found)
            for path, lines, end in found:
                mark_read(job, lead, path.resolve(), end, lines, ack=submitted is True)
    return submitted


def inbox_text(lead, found):
    """The one prompt that carries unread lines ([(path, lines, end)]), marked as from fleet-job, never over DELIVER_MAX
    characters: cut, with where to read the rest (the files' full paths, or their names in the job folder when the
    paths are too long to fit)."""
    text = mark(lead) + ' ' + ' '.join(f'{path.name}: ' + ' | '.join(lines) for path, lines, _ in found)
    if len(text) > DELIVER_MAX:
        names = [[str(path) for path, _, _ in found],
                 ['/'.join(path.parts[-2:]) if path.parent.name == 'inbox' else path.name for path, _, _ in found]]
        rests = [' ... (cut: read the rest at the end of ' + ' and '.join(files) + ')' for files in names]
        rest = next((r for r in rests if len(mark(lead)) + 60 + len(r) <= DELIVER_MAX), rests[-1])
        text = (text[:max(0, DELIVER_MAX - len(rest))].rstrip() + rest)[:DELIVER_MAX]
    return re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', text)  # typed into a prompt: no control characters


def watched(job, agent, lead):
    job = Path(job).absolute()
    return [job / 'inbox' / (agent + '.md')] + ([job / 'inbox.log'] if lead else [])


def new_lines(job, agent, path):
    """The complete lines written to a watched file since the agent's read offset, and the offset after them.
    The caller holds the wake lock."""
    state_path = Path(job) / 'hooks' / ('wake-' + agent + '.json')
    state = json.loads(state_path.read_text()) if state_path.is_file() else {}
    content = path.read_bytes() if path.is_file() else b''
    offset = state.get(str(path), 0)
    offset = 0 if offset > len(content) else offset
    addition = content[offset:]
    complete = addition.rfind(b'\n') + 1
    return [base_.line(row.decode('utf-8', 'replace')) for row in addition[:complete].split(b'\n')[:-1] if row.strip()], offset + complete


def mark_read(job, agent, path, end, lines, ack=True):
    """Move the agent's read offset of a watched file to end; the caller holds the wake lock. ack: the lines were
    delivered, so a reopen's line among them is acknowledged; without it only the offset moves."""
    job = Path(job)
    state_path = job / 'hooks' / ('wake-' + agent + '.json')
    state = json.loads(state_path.read_text()) if state_path.is_file() else {}
    state[str(path)] = end
    state_path.write_text(json.dumps(state) + '\n')
    attempts = [found.group(1) for found in (re.fullmatch('REOPENED ' + re.escape(agent) + ' ([0-9a-f]{12})', row)
                                              for row in lines) if found] if ack else []
    if attempts:  # this file's hook delivered a reopen's line: that reopen's proof the restarted agent reads this file
        ack_path = job / 'hooks' / ('ack-' + agent + '.json')
        acks = json.loads(ack_path.read_text()) if ack_path.is_file() else {}
        acks[str(path)] = (acks.get(str(path), []) + attempts)[-10:]
        temporary = ack_path.with_name('.' + ack_path.name + '.' + str(os.getpid()))
        temporary.write_text(json.dumps(acks) + '\n')
        os.replace(temporary, ack_path)  # reopen reads it without the wake lock


def mcp_skipped(agent):
    """Esc for a Claude agent whose screen shows its MCP prompt with the safe choice selected (base.claude_mcp_prompt);
    True when it was pressed. A screen Herdr does not give is no prompt."""
    try:
        if not base_.claude_mcp_prompt(screen_of(agent)):
            return False
    except ValueError:
        return False
    herdrapi_.herdr('agent', 'send-keys', agent, base_.MCP_KEY)
    print(base_.MCP_SKIPPED)
    return True


STARTED_NOTHING = ('pane_not_at_prompt', 'agent_name_taken', 'pane_not_found')  # Herdr's answers to an agent start that started no agent


def shell_env(job):
    """A profiled TUI lead needs the same owner record when it starts its own helpers."""
    env = job_.profile_env(job)
    if env:
        env['HERDR_EVENTS_DIR'] = str(job_.events_dir().absolute())
    return env


def fraction(cells, span):
    """An equal split of an odd number of cells gives one pane the extra cell."""
    return 0.5 if abs(2 * cells - span) == 1 and span > 1 else cells / span


def worker_split(job, pane) -> tuple[str, str]:
    """Use only the job's live agents in this tab. Measure their area apart from any other shells."""
    layout = settings_.current(job).get('helpers.layout')
    if layout != 'grid':
        return pane, 'down' if layout == 'rows' else 'right'
    try:
        view = herdrapi_.herdr('pane', 'layout', '--pane', pane, timeout=5)['layout']
        rects = {p['pane_id']: p['rect'] for p in view['panes']}
        listed = herdrapi_.herdr('pane', 'list', '--workspace', pane.partition(':')[0], timeout=5)['panes']
        live = {p['label']: p['pane_id'] for p in listed if isinstance(p, dict) and p.get('agent') and p.get('label') and p['pane_id'] in rects}
        ours = {live[name]: rects[live[name]] for name in job_.roster(job)[0] if name in live}
        if pane not in ours or any(r['width'] <= 0 or r['height'] <= 0 for r in ours.values()):
            return pane, 'right'
        width = max(r['x'] + r['width'] for r in ours.values()) - min(r['x'] for r in ours.values())
        height = max(r['y'] + r['height'] for r in ours.values()) - min(r['y'] for r in ours.values())
        sizes = {p: (fraction(r['width'], width), fraction(r['height'], height)) for p, r in ours.items()}
    except (herdrapi_.HerdrError, ValueError, KeyError, TypeError):
        return pane, 'right'
    return base_.grid_split(sizes, 'down')


def start_pane(job, pane, cwd=None, *, worker=False):
    """A job agent is a split target. A prepared shell is the destination unless a new shell must carry --env."""
    profile = shell_env(job)
    if not profile and (not worker or cwd is not None):
        return pane
    if not cwd:
        anchor = herdrapi_.herdr('pane', 'get', pane)['pane']
        if not profile:
            if not anchor.get('agent'):
                return pane
            if anchor.get('label') not in job_.roster(job)[0]:
                raise ValueError(f'pane {pane} holds an agent outside this job: pass a job agent or an empty shell')
        cwd = anchor.get('foreground_cwd') or anchor['cwd']
    pane, direction = worker_split(job, pane) if worker else (pane, 'right')
    return herdrapi_.herdr('pane', 'split', '--pane', pane, '--direction', direction, '--cwd', str(cwd), '--no-focus',
                            *env_flags(profile))['pane']['pane_id']


def env_flags(profile):
    return [part for name, value in profile.items() for part in ('--env', name + '=' + value)]


def launch(agent, kind, pane, args):
    """Start an agent in its pane; True when it is held at a startup dialog. Herdr answers agent_not_ready
    when a dialog is up during start (the name stays usable), or reports blocked once it is up. Herdr may call
    Claude's MCP prompt any of these, idle too, so a Claude agent's screen is read as well: on that prompt stampede
    presses Esc once (mcp_skipped) and waits again. A second press is never blind: one more prompt stays held."""
    try:
        herdrapi_.herdr('agent', 'start', agent, '--kind', kind, '--pane', pane, '--timeout', '90000', '--', *args)
        held = False
    except herdrapi_.HerdrError as error:
        if error.code != 'agent_not_ready':
            error.started_nothing = error.code in STARTED_NOTHING  # this start's own refusal; a later call's error is not
            raise
        held = True
    pressed = False
    while True:
        if not held:
            ready = herdrapi_.herdr('agent', 'wait', agent, '--until', 'idle', '--until', 'done', '--until', 'blocked',
                                    '--timeout', '30000')
            held = ready.get('agent', {}).get('agent_status') == 'blocked'
        if kind != 'claude' or pressed or not mcp_skipped(agent):
            return held
        pressed, held = True, False


def pane_yolo(pane, yolo_in, lead):
    """The worktree a yolo worker runs in: the pane shell's live folder, which must be yolo_in (the stored cwd never
    qualifies). None without yolo."""
    if yolo_in is None:
        return None
    if lead:
        raise PermissionError('yolo is never for the lead')
    live = shell_in(pane)
    if live != Path(yolo_in).expanduser().resolve():
        raise PermissionError(f'pane {pane}\'s shell is in {live or "an unknown folder"}, not {yolo_in}: '
                              'yolo only runs in a pane whose shell sits in the worker\'s own worktree')
    return live


def pane_room(pane, room):
    """A clean room on the TUI: the pane was opened in the room, and its shell still sits there. The opened folder is the
    one the reopen record keeps, so a pane cd'd into the room would come back in the repo."""
    got, room = herdrapi_.herdr('pane', 'get', pane)['pane'], Path(room).expanduser().resolve()
    opened, live = (Path(got[k]).resolve() if got.get(k) else None for k in ('cwd', 'foreground_cwd'))
    same = lambda f: f == room or (f is not None and f.exists() and room.exists() and os.path.samefile(f, room))
    if not (same(opened) and same(live)):
        unknown = 'an unknown folder'
        raise ValueError(f'pane {pane} was opened in {opened or unknown} and its shell is in {live or unknown}, not {room}: '
                         'open a pane in the room (herdr pane split --cwd <room>), then start again')


def shell_in(pane):
    """The folder the pane's shell sits in now, resolved, or None when Herdr does not say."""
    live = herdrapi_.herdr('pane', 'get', pane)['pane'].get('foreground_cwd')
    return Path(live).resolve() if live else None
