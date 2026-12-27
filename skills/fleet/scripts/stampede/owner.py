"""Reaching the owner and the lead: questions, gates, plan approval, posts, tell, wait and finish."""
import contextlib, fcntl, hashlib, io, json, os, shlex, shutil, signal, stat, subprocess, sys, time, uuid
from datetime import datetime
from pathlib import Path

from . import autoclose as autoclose_, base as base_, job as job_, herdrapi as herdrapi_, tui as tui_, settings as settings_, out as out_, \
    rex as rex_

ASK_CMD = None  # a test's stand-in for the setting ask.command
NO_PHONE = 'a Rex job started locally has no phone yet: '  # the phone is for later on Rex (docs/REX.md)


def ask_command(job):
    return ASK_CMD or settings_.current(job).get('ask.command')


def require_ask_command(command):
    """A local job's question or gate is answered only through ask.command: refuse it when that program is not installed,
    so a gate never looks asked when no one can ever answer it. A command that runs and fails later stays an ASK FAILED."""
    argv = shlex.split(command or '')
    if not argv or not shutil.which(argv[0]):
        raise ValueError(f'the ask command is not installed ({base_.line(argv[0] if argv else "empty")} is not on PATH), so the owner '
                         'could never answer: install it, or set ask.command in your config (stampede config show names '
                         'the file; env FLEET_ASK_CMD) to a command that asks the owner and prints their answer')


def tell(job, name, text):
    from . import handed as handed_, native as native_, relay as relay_
    if job_.backend(job) == 'native':
        return native_.tell(job, name, text)
    people, lead = job_.roster(job)
    name = lead if name == 'lead' else name
    if not base_.NAME.fullmatch(name or '') or name not in people:
        raise ValueError(f'agent {name} is not in this job (it has: {", ".join(["lead"] + sorted(set(people) - {lead}))})')
    if people[name] == 'claude' or name == lead:  # the lead always gets its inbox file, so no answer or yes is ever lost
        base_.append(Path(job) / 'inbox' / (name + '.md'), base_.line(text))
        if people[name] != 'claude':  # a Codex lead has no file hook: the line is typed into its pane once it is idle
            tui_.deliver_soon(job)
            where = 'terminal' if job_.backend(job) == 'core' else 'pane'
            return out_.emit('DELIVERED', f'DELIVERED {name} (inbox file; typed into its {where} once it is idle)', agent=name)
        if name == lead:  # the backstop to a Claude lead's file hook, as for its inbox.log
            tui_.wake_lead(job)
        # a pending card holds the turn: the inbox is read only once the card is answered (a Core agent has no pane to read)
        rex = job_.backend(job) == 'rex'
        if job_.backend(job) != 'core' and (rex_.card(job, name) if rex else agent_card(name)):
            look = 'in its Rex pane' if rex else f'with: herdr agent read {name} --source visible --lines 40'
            out_.emit('BLOCKED_ON_CARD', f'BLOCKED_ON_CARD {name}: queued in its inbox, but it waits at a question card and reads '
                      f'nothing until that is answered; read it {look}', agent=name)
            return 3
        return out_.emit('DELIVERED', 'DELIVERED ' + name + ' (inbox file)', agent=name)
    if job_.backend(job) == 'rex':  # herdr-send's rules, on Rex
        ok, line = rex_.send(job, name, text, people[name])
        out_.said(line)
        if not ok:
            raise SystemExit(2)
        return
    if job_.backend(job) == 'core':
        return (handed_.tell_handed if job_.core_entries(job).get(name, {}).get('backend') == 'tui' else relay_.tell_core)(job, name, text)
    sent = subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-send'), name, text], stdout=subprocess.PIPE,
                          text=True, env={**os.environ, 'FLEET_JOB_DIR': str(Path(job).absolute())})
    out_.said(sent.stdout, end='')
    if sent.returncode:
        raise SystemExit(2)  # herdr-send printed its one FAILED line (focused, blocked or gone); never a traceback


def notify_lead(job, text, kept=None):
    """One line for the lead in inbox.log, where a Claude lead's file hook sees it; a Codex lead gets it typed, and so
    does a Claude lead on the Herdr TUI whose hook missed it (tui.deliver). On a native job Core types it: 0, or 2 when
    it was not typed (kept names the file that holds it, in the FAILED line)."""
    from . import native as native_
    if job_.backend(job) == 'native':
        return native_.notify_lead(job, text, kept)
    base_.append(Path(job) / 'inbox.log', text)
    tui_.wake_lead(job)


def ask_now(job, question, options, command=None, gate=None, ident=None):
    """Ask the owner and wait; the answer, or why it failed, goes to the lead's inbox. On a native job Core types it in,
    and a line hc send refuses (the lead is blocked or gone) stays in asks/<ident>.answer, mode 0600, and the ask fails.
    A gate always asks FLEET_ASK_CMD itself, with the question made from its own record, and its yes (exit 0, a yes or
    nothing on stdout) is recorded for gate-ok, only while the record is still the one asked about."""
    if ident is not None and not base_.GATE.fullmatch(ident):
        raise ValueError(f'--ident takes a question id as ask makes it (12 hex), not {base_.line(ident)!r}')
    asked = load_gate(job, gate) if gate else None
    if asked:
        if asked['route'] != 'local':
            raise PermissionError(f'gate {gate} goes to {asked["route"]}, not to the phone')
        question, options = gate_question(asked), []
        if asked.get('kind') in BUILD_KINDS:
            question += ' ' + BUILD_QUESTION
            options = list(BUILD_OPTIONS.values())
    pin = pin_asks(job) if job_.backend(job) == 'native' else None  # before the question: keeping never gets in the way
    try:
        argv = shlex.split(ask_command(job) if gate else command or ask_command(job))
        for option in options:
            argv += ['--option', option]
        yes, feedback, changes = False, None, None
        try:
            result = subprocess.run([*argv, '--', question], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            choice = result.stdout.strip()
            if gate and result.returncode == 0:
                if options:
                    yes = choice.lower() in ('yes', BUILD_OPTIONS['ship'].lower())
                    if not yes and choice and choice.lower() != 'no':
                        feedback = choice
                        changes = next((key for key, label in BUILD_OPTIONS.items() if choice == label), None)
                else:
                    yes = choice.lower() in ('', 'yes')
            if result.returncode == 0 and result.stdout.strip():
                status, answer = 'ANSWER', base_.line(result.stdout)
            elif result.returncode == 1:
                status, answer = 'ANSWER', 'no (denied or cancelled)'
            else:
                status, answer = 'ASK FAILED', 'exit ' + str(result.returncode) + ': ' + base_.line(result.stderr or result.stdout)
        except OSError as error:
            status, answer = 'ASK FAILED', 'exit 127: ' + base_.line(error)
        if yes or feedback:
            try:
                record_reply(job, gate, asked['sha'], 'owner, through ' + Path(argv[0]).name, asked, feedback, changes)
                return 0
            except PermissionError as error:
                status, answer = 'GATE NOT RECORDED', base_.line(error)
        line = status + ' ' + base_.line(question) + ': ' + answer
        if job_.backend(job) != 'native':
            tell(job, 'lead', line)
            return 0 if status == 'ANSWER' else 1
        name = (ident or uuid.uuid4().hex[:12]) + '.answer'
        kept = Path(job).absolute() / 'asks' / name if pin is not None and keep(pin, name, line + '\n') else None
        if notify_lead(job, line, kept):  # kept first, so the answer outlives a send that fails or never returns
            return 1
        if kept:
            with contextlib.suppress(OSError):
                os.unlink(name, dir_fd=pin)
        return 0 if status == 'ANSWER' else 1
    finally:
        if pin is not None:
            os.close(pin)


def pin_asks(job):
    """<job>/asks, made 0700 when missing, as a descriptor: the job's own folder, made private (0700), or None when it is a
    link, not a folder, or not ours. Every kept answer is written through it, so a swap while the owner thinks changes
    nothing."""
    path = Path(job).absolute() / 'asks'
    with contextlib.suppress(OSError):
        os.mkdir(path, 0o700)
    try:
        pin = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        os.fchmod(pin, 0o700)
    except OSError:
        os.close(pin)
        return None
    return pin


def keep(pin, name, text):
    """Write text whole and private as name in the pinned folder: a new 0600 file of its own, then os.replace onto name,
    so a reader of the old file sees only the old text and a crash leaves one of the two whole. False when it could not."""
    temporary = f'.{name}.{uuid.uuid4().hex}'
    try:
        fd, data = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=pin), text.encode()
        try:  # the descriptor is ours from open to close, so nothing in between can lose it
            while data:
                data = data[os.write(fd, data):]
        finally:
            os.close(fd)
        os.replace(temporary, name, src_dir_fd=pin, dst_dir_fd=pin)
        return True
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(temporary, dir_fd=pin)
        return False


def publish(path, text):
    """Write text as path whole: a temporary file beside it, then os.replace, so a reader sees no file or all of it. The
    temporary (.<name>.<hex>) matches no reader's glob and is removed if the write fails. A file written again keeps its
    permission bits, as write_text kept them, and its copy is 0600 until then; a new one takes the umask's. Writers take
    turns on the lock file .<name>.lock beside it (left in place; readers take none), so none samples the mode another
    is about to change. When that lock cannot be opened or taken (an unwritable folder, a lock file this user cannot
    read, a file system without flock), the write goes ahead without it; an unwritable folder then fails at the temporary."""
    temporary, lock = path.with_name(f'.{path.name}.{uuid.uuid4().hex}'), None
    try:
        with contextlib.suppress(OSError):  # read-only, so a lock file any umask made opens again; 0600 from then on
            lock = os.open(path.with_name(f'.{path.name}.lock'), os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            os.fchmod(lock, 0o600)
        try:
            old = os.lstat(path).st_mode
        except FileNotFoundError:
            old = 0
        again = stat.S_ISREG(old)
        with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600 if again else 0o666), 'w') as out:
            out.write(text)
        if again:
            os.chmod(temporary, stat.S_IMODE(old))
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise
    finally:
        if lock is not None:
            os.close(lock)  # closing drops the lock


def ask_background(job, question, options, command=None, gate=None):
    """Detach the question in its own process group, so cancel stops it and its child card together."""
    job = Path(job).absolute()
    command = command or ask_command(job)
    require_ask_command(command)
    folder = job / 'asks'
    folder.mkdir(parents=True, exist_ok=True)
    pin = pin_asks(job)  # private through a descriptor; a link or a file is left as it is
    if pin is not None:
        os.close(pin)
    ident = uuid.uuid4().hex[:12]
    argv = [sys.executable, '-I', str(base_.SCRIPTS / 'fleet_job.py'), '_ask', str(job), '--ident', ident, '--command', command,
            *(['--gate', gate] if gate else []), *['--option=' + option for option in options], '--', question]
    with (folder / (ident + '.log')).open('a') as output:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=output, stderr=output, start_new_session=True)
    (folder / (ident + '.pid')).write_text(str(process.pid) + '\n')
    (folder / (ident + '.txt')).write_text(base_.line(question) + '\n')
    where = 'Core types the answer into the lead\'s terminal' if job_.backend(job) == 'native' else 'the answer goes to the lead inbox'
    out_.emit('ASKED', 'ASKED ' + ident + ' (' + where + '; cancel with: stampede cancel ' + str(job) + ' ' + ident + ')', id=ident)
    return ident


def own_waiter(job, pid, ident):
    """True when pid still runs this very question's _ask: its argv names this job and this question's id, word for word
    (a pid file can outlive its waiter, and its pid be reused, by another job's waiter too)."""
    try:
        args = subprocess.run(['ps', '-o', 'args=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
    except OSError:
        return False
    return 'fleet_job.py _ask ' in args and f' _ask {Path(job).absolute()} --ident {ident} ' in args + ' '


def cancel(job, ident, waiting_only=False):
    """Stop an answered or unwanted question: its waiter and its card, as one process group. A record whose pid no
    longer runs this job's waiter (it answered, or the pid was reused) is dropped without a signal, and with
    waiting_only (finish) without a line."""
    path = Path(job) / 'asks' / (str(ident) + '.pid')
    if not base_.GATE.fullmatch(str(ident)) or not path.is_file():
        raise ValueError('no phone card ' + base_.line(ident) + ' waiting in this job (a question sent to a bot is answered in its chat)')
    text = path.read_text().strip()
    if text.isdigit() and own_waiter(job, int(text), ident):
        try:
            os.killpg(int(text), signal.SIGTERM)
        except ProcessLookupError:
            pass
        out_.emit('CANCELLED', 'CANCELLED ' + ident, id=ident)
    elif not waiting_only:
        out_.emit('CANCELLED', 'CANCELLED ' + ident + ' (its waiter had already gone)', id=ident)
    path.unlink()


def outbox_post(job, kind, text, files=(), answer=None):
    """One item for the front door to relay: <job>/outbox/<n>.md, its files copied into outbox/<n>/, a line in outbox.log."""
    job = Path(job).absolute()
    box = job / 'outbox'
    box.mkdir(exist_ok=True)
    with (box / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        n = f'{len(list(box.glob("[0-9]*.md"))) + 1:03d}'
        body = [f'# {n} {kind}', '', str(text).strip()]
        if files:
            sources = {}
            for f in files:
                source = Path(f).expanduser().absolute()
                if not source.is_file():
                    raise ValueError(f'no file {source} to post')
                sources.pop(source.name, None)  # one copy per name, copied in the order last given: the last wins, as on main
                sources[source.name] = source
            (box / n).mkdir()
            try:
                for name, source in sources.items():
                    (box / n / name).unlink(missing_ok=True)  # DATA.md after a read-only data.md, on a disk that ignores case
                    shutil.copy2(source, box / n / name)
            except OSError:
                shutil.rmtree(box / n, ignore_errors=True)  # no half-made item: the next post takes this number
                raise
            for copy in (box / n).iterdir():  # what the owner is shown: an ordinary edit after the post fails
                copy.chmod(stat.S_IMODE(copy.stat().st_mode) & ~0o222)
            body += ['', 'Files:'] + [f'- {box / n / Path(f).name}' for f in files]
        if answer:
            body += ['', 'Answer with: ' + answer]
        # the plan as posted, before anyone can see the item: what a receipt says reached the owner (receipt)
        base_.append(box / '.staged', f'{n} {plan_digest(job, box / n) or "-"}')
        (box / (n + '.md')).write_text('\n'.join(body) + '\n')
        base_.append(job / 'outbox.log', f'{n} {kind} {base_.line(text)[:200]}')
    return n


def post(job, text, files=()):
    """One item for the owner. outbox/<n>.md is always the record; a job a bot started (and no front door) also sends that
    bot one post event on the strict route, since only a front door's wait reads the outbox."""
    owner = '' if job_.front_door(job) else job_.job_owner(job)
    n = outbox_post(job, 'post', text, files)
    item = Path(job).absolute() / 'outbox' / (n + '.md')
    if not owner and job_.front_door(job):
        return out_.emit('POSTED', f'POSTED {n} for the front door to relay ({item})', outbox=n, path=str(item), to='front door')
    if not owner:  # a local job: the outbox is the only copy, and nothing reads it
        return out_.emit('POSTED', f'POSTED {n} to the outbox only ({item}): no bot or front door hears it. To have the owner told, a '
                         'job a bot starts sets HERDR_EVENTS_OWNER=<bot> at new, and a chat outside Herdr starts it with --front-door',
                         outbox=n, path=str(item), to=None)
    copies = [str(item.parent / n / Path(f).name) for f in files]
    post_event(job, owner, {'state': 'post', 'text': str(text).strip(), 'outbox': n, 'item': str(item), 'files': copies},
               refused=lambda why: f'outbox {n} is written but {owner} never heard it: the relay refused it ({why}). '
                                   'Fix the route (herdr-doctor --relay), then post again')
    receipt(job, n)  # queued for the bot: only now can the owner's yes be to this item, and to the plan it carried
    out_.emit('POSTED', f'POSTED {n} to {owner} (and {item})', outbox=n, path=str(item), to=owner)


def lead_card(job):
    """The lead's screen when it is held at a question card (Claude's 'Enter to select'), else ''."""
    if job_.backend(job) == 'rex':
        return rex_.card(job, job_.roster(job)[1])
    return agent_card(job_.roster(job)[1])


def agent_card(name):
    try:
        screen = subprocess.run([os.environ.get('HERDR', 'herdr'), 'agent', 'read', name, '--source', 'visible', '--lines', '40'],
                                capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ''
    return screen if 'Enter to select' in screen else ''


def lead_alive(job):
    """False only when Herdr says the lead's agent is gone (agent_not_found); any other failure counts as alive."""
    from . import native as native_
    if job_.backend(job) == 'native':
        return native_.lead_alive(job)
    if job_.backend(job) == 'rex':
        return rex_.lead_alive(job)
    lead = job_.roster(job)[1]
    try:
        out = subprocess.run([os.environ.get('HERDR', 'herdr'), 'agent', 'get', lead], capture_output=True, text=True, timeout=10)
        return 'agent_not_found' not in out.stdout + out.stderr
    except (OSError, subprocess.SubprocessError):
        return True


def wait(job, timeout=None, every=5):
    """The front door's wait, run in the background: returns with every outbox item it has not shown yet, or when the
    lead sits at a question card (on a native job: when Core says the lead is blocked). Exit 0 with output, 3 on timeout.
    Marks what it printed as seen."""
    from . import native as native_
    job = Path(job).absolute()
    native = job_.backend(job) == 'native'
    seen_path, log = job / 'outbox' / '.seen', job / 'outbox.log'
    timeout = settings_.current(job).get('timeouts.wait') if timeout is None else timeout
    deadline, checks = time.monotonic() + timeout, 0
    while True:
        seen = int(seen_path.read_text() or 0) if seen_path.is_file() else 0
        rows = [r for r in (log.read_text().splitlines() if log.is_file() else []) if r[:3].isdigit() and int(r[:3]) > seen]
        if rows:
            for row in rows:
                item = job / 'outbox' / (row[:3] + '.md')
                out_.emit('ITEM', item.read_text().rstrip() + '\n', outbox=row[:3], path=str(item), kind=row[4:].split(' ')[0],
                          text=item.read_text().rstrip())
            for row in rows:
                receipt(job, row[:3])  # handed on: only now can the owner's yes be to this item, and to the plan it carried
            seen_path.write_text(rows[-1][:3] + '\n')
            return 0
        if checks % 6 == 0:
            if not lead_alive(job):
                out_.emit('LEAD_GONE', f'LEAD_GONE {job_.roster(job)[1]}: ' + (
                    f'Herdr Core holds no live lead of this job (crash, close or restart). Look with stampede tree {job}, '
                    f'then reopen it (stampede reopen {job}) or tell the owner.' if native else
                    'its Rex pane is gone or its CLI ended. Look at the Rex session, then restart it or tell the owner.'
                    if job_.backend(job) == 'rex' else
                    'its agent no longer exists in Herdr (crash, closed pane or restart). Look at the workspace, then restart '
                    'it or tell the owner.'), lead=job_.roster(job)[1])
                return 0
            blocked = native_.lead_blocked(job) if native else None
            if blocked:
                kind, address, screen = blocked
                shown = '\n'.join(r for r in screen.splitlines() if r.strip())[-1500:]
                out_.emit('BLOCKED', f'BLOCKED {job_.roster(job)[1]}: {kind}. Core says it waits at a dialog in its terminal {address} '
                          f'(hc read {address}). Its screen:\n' + shown,
                          lead=job_.roster(job)[1], reason=kind, address=address, screen=shown)
                return 0
            card = '' if native else lead_card(job)
            if card:
                shown = '\n'.join(r for r in card.splitlines() if r.strip())[-1500:]
                out_.emit('BLOCKED_ON_CARD', f'BLOCKED_ON_CARD {job_.roster(job)[1]}: it is waiting at a question card in its pane. Its '
                          'screen:\n' + shown, lead=job_.roster(job)[1], screen=shown)
                return 0
        if time.monotonic() > deadline:
            out_.emit('TIMEOUT', f'TIMEOUT nothing new in {job / "outbox"} after {timeout}s; run fleet-job wait again',
                      path=str(job / 'outbox'),
                      retry=f'fleet-job wait {job}')
            return 3
        checks += 1
        time.sleep(every)


def post_local(job, fields):
    """Ordinary relay, not strict: a local job's finish. Logged when no route has a URL."""
    event = {'source': 'stampede', 'job': str(Path(job).absolute()), 'agent': job_.roster(job)[1], **fields, **caller_ids(job)}
    script = base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-event-post'
    result = subprocess.run([str(script), json.dumps(event)], capture_output=True, text=True)
    if result.returncode:
        raise ValueError('the relay did not accept the finish event ('
                         + (base_.line(result.stderr) or 'exit ' + str(result.returncode)) + ')')


def finish(job, summary):
    """One done event, then drop the workspace marker. A second call does not post again.
    A job a bot started uses the strict route; a local job uses the ordinary relay. Every question still waiting on the
    phone is cancelled: its waiter runs in a session of its own, which outlives the lead's pane on the Herdr TUI and,
    since Herdr Core 0.1.19, a Core terminal too, so nothing else ends it."""
    from . import handed as handed_, native as native_, gates as gates_
    job = Path(job).absolute()
    summary = base_.line(summary)
    gone = gates_.off(job)
    if not summary:
        raise ValueError('finish needs one line on where the job ended')
    stamp = job / 'finished'
    closing = ''
    # a Rex job's watcher hands over no event while finish runs, and one already handed over is heard first (rex.finishing)
    with rex_.finishing(job, alone=True) if job_.backend(job) == 'rex' else contextlib.nullcontext():
        if not stamp.is_file():
            closing = autoclose_.enabled(job)  # the setting finish.auto_close: only on the first finish, so one closer runs
            fields = {'state': 'done', 'summary': summary, **({'gates_off': gone} if gone else {}),
                      **({'auto_close': 'pending'} if closing else {})}
            workspace = (job / 'workspace').read_text().strip() if (job / 'workspace').is_file() else ''
            if workspace:
                fields['workspace'] = workspace
            owner = job_.job_owner(job)
            if owner and job_.backend(job) == 'rex':  # its panes' alerts first, then the summary, both held here if need be
                with contextlib.redirect_stdout(io.StringIO()):
                    left = rex_.deliver(job, flush=False)
                if left:
                    raise ValueError(f'{left} alert{"s" if left > 1 else ""} of its panes {"are" if left > 1 else "is"} not queued '
                                     f'for {owner} yet (herdr-event-post failed): fix the queue (herdr-doctor --relay), then finish '
                                     'again; the summary goes after them')
                post_event(job, owner, {**fields, 'event_id': 'finish:' + rex_.key(job)}, owned=True, flush=False)
            elif owner:
                post_event(job, owner, fields)
            elif job_.front_door(job):  # no bot hears a front-door job's end: the front door's wait does, from the outbox
                outbox_post(job, 'done', summary + (f'\ngates off: {", ".join(gone)}' if gone else ''))
            elif job_.backend(job) != 'rex':  # a local Rex job's end stays on this machine: no bot or front door hears it
                post_local(job, fields)
            stamp.write_text(summary + '\n')
        for waiter in sorted((job / 'asks').glob('*.pid')) if (job / 'asks').is_dir() else []:
            try:
                cancel(job, waiter.stem, waiting_only=True)
            except (ValueError, OSError) as error:  # one bad record never keeps the next waiter alive
                out_.emit('NOT CANCELLED', 'NOT CANCELLED ' + waiter.stem + ': ' + base_.line(error), id=waiter.stem, reason=base_.line(error))
        if (job / 'workspace').is_file():
            job_.clear_job_marker((job / 'workspace').read_text().strip(), job)
    flusher = Path.home() / '.local/bin/herdr-event-flush'  # as herdr-event-post's own fast path
    if job_.backend(job) == 'rex' and job_.job_owner(job) and flusher.is_file():  # queued in order under the lock; sent now
        subprocess.run([str(flusher)], stdin=subprocess.DEVNULL, capture_output=True)
    handed_.unmark_handed(job)
    if gone:
        print('gates off: ' + ', '.join(gone))
    if job_.backend(job) == 'rex' and rex_.load(job)['session']:
        record = rex_.load(job)
        server = record.get('server')  # '' is this computer's own: the line must not read another REX_SERVER
        close = shlex.join([*(['env', '-u', 'REX_SERVER'] if server == '' else []), 'rex', *(['-S', server] if server else []),
                            'kill', record['session']])
        print(f'the Rex session {record.get("label", "")} stays open for reading: {close} closes it')
    if closing:
        autoclose_.start(job)
        print(f'AUTO-CLOSE {closing}: closes once every agent is idle and nothing is left to lose or answer; see {job / "close.log"}')
    out_.emit('FINISHED', 'FINISHED ' + str(job), gates_off=gone)
    if job_.backend(job) == 'native':
        with contextlib.suppress(Exception):  # the record is a copy: a refresh that fails never fails finish
            native_.refresh(job)


def post_event(job, owner, fields, refused=None, owned=False, flush=True):
    """One event to the bot that started the job, queued by the relay in strict mode: only the bot's own route with a
    URL (never the default route, perhaps another bot's), or a refusal. No `pane`: the flusher keeps only a pane's
    newest event after an outage, and a question, a gate or a post must never be dropped for a later turn end.
    refused: the error for a refusal, given the relay's reason; by default the one for a question, a gate or finish.
    owned (a Rex job's finish, with an event_id): never refused for the route; with no route or URL for the bot, now or
    once queued, it is held here as a dead letter; only a queue write that fails is an error. flush False: queued only."""
    event = {'source': 'stampede', 'owner': owner, 'job': str(Path(job).absolute()), 'agent': job_.roster(job)[1], **fields,
             **caller_ids(job)}
    result = subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-event-post'),
                             '--owned' if owned else '--strict', *([] if flush else ['--queue-only']), json.dumps(event)],
                            capture_output=True, text=True)
    if result.returncode and refused:
        raise ValueError(refused(base_.line(result.stderr) or 'exit ' + str(result.returncode)))
    if result.returncode:
        raise ValueError(f'the relay did not queue this for {owner} ({base_.line(result.stderr) or "exit " + str(result.returncode)}), '
                         'so the bot would never hear it: fix its route (herdr-doctor --relay)'
                         + (', or ask the owner in your own pane' if pane_yes(job) else ', then ask again'))


def ask(job, question, options):
    """A question for the owner: to the bot that started the job, as a question event it answers with tell;
    else FLEET_ASK_CMD in the background."""
    owner = job_.job_owner(job)
    if not owner and job_.front_door(job):
        ident = uuid.uuid4().hex[:12]
        n = outbox_post(job, 'question', base_.line(question) + ''.join('\n- ' + o for o in options),
                        answer=shlex.join(['fleet-job', 'tell', str(Path(job).absolute()), 'lead',
                                           f'ANSWER {ident} {base_.line(question)}: <their words>']))
        where = 'Core types the answer into your terminal' if job_.backend(job) == 'native' else 'it comes to your inbox'
        out_.emit('ASKED', f'ASKED {ident} posted to the front door as outbox {n}; the owner answers there and {where}', id=ident, outbox=n)
        return ident
    if not owner and job_.backend(job) == 'rex':
        raise ValueError(NO_PHONE + 'ask the owner with your own question card, or start the job with --front-door')
    if not owner:
        return ask_background(job, question, options)
    ident = uuid.uuid4().hex[:12]
    post_event(job, owner, {'state': 'question', 'ask': ident, 'question': base_.line(question), 'options': options,
                            'answer': shlex.join(['fleet-job', 'tell', str(Path(job).absolute()), 'lead',
                                                  f"ANSWER {ident} {base_.line(question)}: <the owner's words>"])})
    where = 'Core types the answer into your terminal' if job_.backend(job) == 'native' else 'the answer comes to your inbox'
    out_.emit('ASKED', f'ASKED {ident} sent to {owner}, which asks the owner in chat; {where}', id=ident, to=owner)
    return ident


HELD = ('merge', 'push_default_branch')
BUILD_KINDS = (*HELD, 'review', 'push', 'publish')
BUILD_QUESTION = 'How does it look?'
BUILD_OPTIONS = {'ship': 'Looks good, ship it', 'quick': 'A few quick fixes (light testing)', 'full': 'Bigger changes (full testing)'}
WORK = {
    'quick': 'Start a fresh worker with start --clean-room DIR --targeted-fix FILE. Repeat --targeted-fix for more files. '
             'Use light targeted testing only. Review the copies and apply only the requested edits.',
    'full': 'Lead the changes normally and run the full test suite.',
    'auto': 'Choose quick or full from the feedback without asking. Quick for small isolated edits, full for broader changes.',
}


def record_feedback(job, gate, by, feedback, changes, after_checks):
    ident = gate['gate']
    if gate.get('kind') not in BUILD_KINDS:
        raise PermissionError('only a build gate takes feedback or conditional approval')
    if changes is None and not base_.line(feedback or ''):
        raise ValueError('supply --feedback or --changes quick or full')
    if after_checks and not base_.line(feedback or ''):
        raise ValueError('--after-checks needs --feedback quoting the explicit go-ahead for this action')
    if after_checks and gate.get('kind') == 'push_default_branch' and not gate.get('target'):
        raise PermissionError('a conditional default push needs a destination on the gate')
    path = Path(job) / 'gates' / (ident + '.feedback')
    if path.with_suffix('.approved').exists():
        raise PermissionError(f'gate {ident} already has a recorded yes')
    mode = changes or 'auto'
    reply = {'gate': ident, 'digest': gate_digest(gate), 'sha': gate['sha'], 'by': base_.line(by),
             'at': datetime.now().isoformat(timespec='seconds'), 'feedback': feedback or BUILD_OPTIONS[mode],
             'changes': mode, 'after_checks': after_checks}
    publish(path, json.dumps({**reply, 'receipt': gate_digest(reply)}) + '\n')
    next_step = (f'After the fixes use fleet-job gate-ok {job} {ident} --sha <result> --check "<test command>" for the required checks. '
                 'On failure stop and tell the owner. On APPROVED carry out only this action at the tested commit without asking again.'
                 if after_checks else 'No approval. Keep the action on hold.')
    delivery = tell(job, 'lead', f'GATE {ident} FEEDBACK ({mode}) for {gate["action"]}. Read the owner feedback in {path}. '
                                 f'{WORK[mode]} {next_step}')
    if delivery == 2:
        raise PermissionError(f'feedback saved in {path} but the lead missed it. Tell the lead to read that file.')
    out_.emit('FEEDBACK', f'FEEDBACK {ident} {mode}: {next_step}', id=ident, changes=mode, after_checks=after_checks, path=str(path))


def conditional_reply(path, gate):
    if not path.is_file() or gate.get('kind') not in BUILD_KINDS:
        raise PermissionError('no conditional go-ahead for this gate')
    reply = json.loads(path.read_text())
    receipt = reply.pop('receipt', None) if isinstance(reply, dict) else None
    if not receipt or receipt != gate_digest(reply) or reply.get('digest') != gate_digest(gate):
        raise PermissionError('gate or feedback changed since the owner replied')
    if reply.get('after_checks') is not True:
        raise PermissionError('feedback alone gives no conditional go-ahead')
    return reply


class CheckFailed(PermissionError):
    """The test run consumed this conditional reply and the action must stop."""


def check_feedback(job, gate, sha, check):
    ident = gate['gate']
    path = Path(job) / 'gates' / (ident + '.feedback')
    reply = conditional_reply(path, gate)
    commands = [shlex.split(command) for command in check]
    if not all(cmd and cmd[0] for cmd in commands) or not base_.SHA.fullmatch(sha):
        raise ValueError('use a full commit id and a nonempty command per --check')
    repo = job_.workdir(job)

    def git(*args):
        return subprocess.run(['git', *args], cwd=repo, text=True, capture_output=True)

    def verify_head():
        head, status = git('rev-parse', 'HEAD'), git('status', '--porcelain')
        if head.returncode or head.stdout.strip() != sha or status.returncode or status.stdout:
            raise PermissionError(f'checks require a clean worktree at {sha}')
        if git('merge-base', '--is-ancestor', gate['sha'], sha).returncode:
            raise PermissionError('the checked commit must descend from the commit the owner saw')

    verify_head()
    attempt = path.with_suffix('.check')
    try:
        with attempt.open('x') as log:
            log.write(json.dumps({'sha': sha, 'commands': commands, 'reply': gate_digest(reply)}) + '\n')
    except FileExistsError:
        raise PermissionError('this conditional approval already had its check attempt') from None
    try:
        for argv in commands:
            result = subprocess.run(argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=sys.stderr)
            if result.returncode:
                raise PermissionError(f'{argv[0]} exited {result.returncode}')
            verify_head()
        if load_gate(job, ident) != gate or conditional_reply(path, gate) != reply:
            raise PermissionError('the gate or reply changed during checks')
    except (OSError, ValueError) as error:
        base_.append(attempt, 'FAILED ' + base_.line(error))
        raise CheckFailed(f'checks failed for gate {ident}: {error}. Stop and tell the owner. No approval.') from None
    base_.append(attempt, 'PASS')
    record = {'gate': ident, 'digest': gate_digest(gate), 'sha': sha, 'by': reply['by'], 'at': reply['at'],
              'checked': gate_digest({'sha': sha, 'reply': reply, 'check': attempt.read_text()})}
    publish(path.with_suffix('.approved'), json.dumps(record) + '\n')


def ask_gate(job, action, sha, pr=None, kind=None, target=None):
    """A gate names one exact action at one commit. A bot-started job sends it to that bot as a gate
    event, and the bot records the owner's yes with approve-gate; a local job asks FLEET_ASK_CMD in the background.
    kind is covered by the digest; stampede merge and the pre-push hook take only their own kind."""
    job = Path(job).absolute()
    if not base_.SHA.fullmatch(sha):
        raise ValueError('--sha takes the full commit id the gate is about (git rev-parse HEAD)')
    owner = job_.job_owner(job)
    ident = uuid.uuid4().hex[:12]
    route = owner or ('front-door' if job_.front_door(job) else 'local')
    if route == 'local' and job_.backend(job) == 'rex':
        raise ValueError(NO_PHONE + 'ask the owner in your own pane: their yes typed there counts, but a merge or a push to the '
                         'default branch takes a recorded yes, which only a job started with --front-door gets')
    gate = {'gate': ident, 'action': base_.line(action), 'pr': pr, 'sha': sha, 'route': route,
            'asked': datetime.now().strftime('%Y-%m-%d %H:%M'), **({'kind': kind} if kind else {})}
    if kind == 'push_default_branch':
        branch = (job_.owner_record(job).get('default_branch') or {}).get('origin')
        if target is None and branch:
            target = f'origin/{branch}'
        if target is not None:
            remote, _, branch = target.partition('/')
            if not remote or not branch or len(target.split()) != 1 or target != target.strip():
                raise ValueError('--target takes remote/branch')
            gate['target'] = target
    build = kind in BUILD_KINDS
    (job / 'gates').mkdir(exist_ok=True)
    (job / 'gates' / (ident + '.json')).write_text(json.dumps(gate) + '\n')
    check = f'stampede gate-ok {job} {ident} --sha <the commit you act on>'
    typed = ', or on the owner\'s yes typed in your pane' if pane_yes(job) and kind not in HELD else ''
    if route == 'front-door':
        prompt = gate_question(gate)
        if build:
            prompt += '\n' + BUILD_QUESTION + ''.join('\n- ' + choice for choice in BUILD_OPTIONS.values())
            prompt += ('\nFor changes append --changes quick or --changes full to the answer command. '
                       'Pass notes or screenshot paths as --feedback TEXT. Omit --changes for the lead to choose. '
                       'Only for an explicit go-ahead after the work, quote it in --feedback and add --after-checks.')
        else:
            prompt += '\nOne exact action, yes or no. Show the owner this action as written.'
        n = outbox_post(job, 'gate', prompt,
                        answer=shlex.join(['fleet-job', 'approve-gate', str(job), ident, '--sha', sha, '--digest', gate_digest(gate)])
                        + ' --by "owner in <chat>: <their exact words>"   (a no: '
                        + shlex.join(['fleet-job', 'tell', str(job), 'lead', f'GATE {ident} NO: <their words>']) + ')')
        return out_.emit('GATE', f'GATE {ident} posted to the front door as outbox {n}; act after {check} prints APPROVED{typed}', id=ident,
                         sha=sha, pr=pr, kind=kind, outbox=n)
    if not owner:
        try:
            ask_background(job, gate_question(gate), [], gate=ident)
        except ValueError:
            (job / 'gates' / (ident + '.json')).unlink()  # a gate no one can answer is no gate
            raise
        return out_.emit('GATE', f'GATE {ident} on the phone; act after {check} prints APPROVED{typed}', id=ident, sha=sha, pr=pr, kind=kind)
    try:
        post_event(job, owner, {'state': 'gate', **gate,
                                **({'question': BUILD_QUESTION, 'options': list(BUILD_OPTIONS.values())}
                                   if build else {'options': ['yes', 'no']}),
                                'approve': shlex.join(['fleet-job', 'approve-gate', str(job), ident, '--sha', sha, '--digest',
                                                       gate_digest(gate), '--by', 'owner in ' + owner + ' chat']),
                                'deny': shlex.join(['fleet-job', 'tell', str(job), 'lead', f"GATE {ident} NO: <the owner's words>"])})
    except ValueError:
        (job / 'gates' / (ident + '.json')).unlink()  # a gate its bot never hears is no gate
        raise
    out_.emit('GATE', f'GATE {ident} queued for {owner}, which asks the owner in chat; act after {check} prints APPROVED{typed}', id=ident,
              sha=sha, pr=pr, kind=kind, to=owner)


def gate_digest(gate):
    """One fingerprint of a gate as asked: the yes recorded for it covers exactly this action, PR, commit and route."""
    return hashlib.sha256(json.dumps(gate, sort_keys=True).encode()).hexdigest()[:16]


def gate_question(gate):
    destination = f' ({gate["target"]})' if gate.get('target') else ''
    return f'Gate {gate["gate"]}' + (f' ({gate["kind"]})' if gate.get('kind') else '') + f': {gate["action"]}' + (f' (PR #{gate["pr"]})' if gate['pr'] else '') + f'{destination} at {gate["sha"][:12]}?'


def load_gate(job, ident):
    path = Path(job) / 'gates' / (str(ident) + '.json')
    if not base_.GATE.fullmatch(str(ident)) or not path.is_file():
        raise ValueError('no gate ' + base_.line(ident) + ' in this job')
    gate = json.loads(path.read_text())
    if not isinstance(gate, dict) or gate.get('gate') != ident or not base_.SHA.fullmatch(str(gate.get('sha', ''))) or 'route' not in gate:
        raise ValueError(f'gate {ident} is malformed: ask again')
    return gate


def record_reply(job, ident, sha, by, asked, feedback=None, changes=None, after_checks=False):
    """The phone supplies the original gate. A chat supplies its digest. Record one decision before waking the lead."""
    gate = load_gate(job, ident)
    if (gate_digest(gate) if isinstance(asked, str) else gate) != asked:
        raise PermissionError(f'gate {ident} changed while the owner was asked: ask again')
    if sha != gate['sha']:
        raise PermissionError(f'gate {ident} asked about {gate["sha"]}, not {sha}: a stale yes; ask again')
    path = Path(job) / 'gates' / (ident + '.json')
    with path.open() as lock:
        if gate.get('kind') in BUILD_KINDS:
            fcntl.flock(lock, fcntl.LOCK_EX)
        if path.with_suffix('.feedback').exists():
            raise PermissionError(f'gate {ident} already has feedback')
        if feedback is not None or changes or after_checks:
            return record_feedback(job, gate, by, feedback, changes, after_checks)
        record_yes(job, ident, sha, by, gate)


def record_yes(job, ident, sha, by, gate=None):
    gate = gate or load_gate(job, ident)
    when = datetime.now().strftime('%Y-%m-%d %H:%M')
    record = {'gate': ident, 'sha': sha, 'by': base_.line(by), 'at': when, 'digest': gate_digest(gate)}
    publish(Path(job) / 'gates' / (ident + '.approved'), json.dumps(record) + '\n')
    tell(job, 'lead', f'GATE {ident} APPROVED by {base_.line(by)} at {when}: {gate["action"]} at {sha}. '
                      f'Run fleet-job gate-ok {Path(job).absolute()} {ident} --sha <the commit you act on>, then act.')


def pane_yes(job):
    """True when a yes typed in the lead's pane can only be the owner's: a Claude lead on the Herdr TUI or Rex (stampede
    never types into a Claude lead on Rex: its inbox is a file and it is its session's focused pane). fleet-job types inbox lines
    into a Codex lead's pane, and on Herdr Core anything can type, so there only gate-ok's recorded yes counts."""
    return job_.backend(job) in ('tui', 'rex') and job_.lead_kind(job) == 'claude'


def approve_gate(job, ident, sha, by, digest=None, feedback=None, changes=None, after_checks=False):
    """The starting chat records the reply to the gate at its original commit, outside Herdr.
    digest: the gate as the bot was handed it (its approve command carries it); a gate changed since then takes no yes."""
    core = job_.backend(job) not in ('tui', 'rex')
    if load_gate(job, ident)['route'] == 'local':  # what is wrong with the gate first, then where this runs
        raise PermissionError(f'gate {ident} belongs to a job started locally: the owner answers on the phone'
                              + (' or in Herdr' if pane_yes(job) else ''))
    if herdrapi_.inside_herdr():
        if job_.backend(job) == 'rex':
            raise PermissionError('approve-gate runs only outside Rex and Herdr (a plain terminal, or over ssh), from the front '
                                  'door that started the job: an agent\'s own say-so never counts. The owner answers the front '
                                  'door in chat, or types yes in the lead\'s pane')
        if core:
            raise PermissionError('approve-gate runs only outside Herdr and Herdr Core (over plain ssh, never hc exec), from '
                                  'the bot that started the job: an agent\'s own say-so never counts. The owner answers the bot in chat')
        raise PermissionError('approve-gate runs only outside Herdr, from the bot that started the job: an agent\'s own '
                              'say-so never counts. The owner answers the bot in chat'
                              + (', or types yes in the lead\'s pane' if pane_yes(job) else ''))
    if not base_.line(by):
        raise ValueError('--by says who said yes and where, e.g. "owner in Grok Bot chat"')
    if not digest:
        raise PermissionError(f'approve-gate needs --digest, the gate {ident} as it was asked: run the approve command the gate '
                              'event or the front-door post gave you, as written')
    record_reply(job, ident, sha, by, digest, feedback, changes, after_checks)
    if feedback is not None or changes or after_checks:
        return
    out_.emit('APPROVED', f'APPROVED {ident} at {sha}', id=ident, sha=sha)


def gate_ok(job, ident, sha, check=None):
    """The lead's check before it acts: the owner's recorded yes for this gate, at this very commit."""
    gate = load_gate(job, ident)
    path = Path(job) / 'gates' / (ident + '.approved')
    if check:
        check_feedback(job, gate, sha, check)
    if not path.is_file():
        if path.with_suffix('.feedback').exists():
            raise PermissionError(f'gate {ident} has no recorded yes: read its feedback before acting')
        raise PermissionError(f'gate {ident} has no recorded yes: wait for it'
                              + (', or the owner\'s yes typed in your pane' if pane_yes(job) and gate.get('kind') not in HELD else ''))
    try:
        record = json.loads(path.read_text())
    except ValueError:
        record = None
    if not isinstance(record, dict) or not all(base_.line(record.get(k, '')) for k in ('gate', 'sha', 'by', 'at')):
        raise PermissionError(f'the yes recorded for gate {ident} is malformed: ask again')
    if record.get('gate') != ident:
        raise PermissionError(f'the yes recorded under gate {ident} is for gate {record.get("gate")}: ask again')
    if 'checked' in record:
        reply = conditional_reply(path.with_suffix('.feedback'), gate)
        attempt = path.with_suffix('.check').read_text()
        if not attempt.endswith('\nPASS\n') or record['checked'] != gate_digest({'sha': sha, 'reply': reply, 'check': attempt}):
            raise PermissionError('conditional approval covers only the checked commit and unchanged reply')
    elif path.with_suffix('.feedback').exists():
        raise PermissionError('feedback is not approval without a successful check')
    if record.get('sha') != sha or ('checked' not in record and gate['sha'] != sha):
        raise PermissionError(f'gate {ident} was approved for {record.get("sha")}, not {sha}: a push after the yes '
                              'withdraws it; ask again')
    if record.get('digest') != gate_digest(gate):
        raise PermissionError(f'gate {ident} changed after the yes (its action, PR or route), or the yes predates that check: '
                              'the yes covers only what was asked; ask again')
    out_.emit('APPROVED', f'APPROVED {ident} by {record["by"]} at {record["at"]}: {gate["action"]} at {sha}', id=ident, sha=sha,
              by=record['by'], at=record['at'], action=gate['action'], kind=gate.get('kind'))


def plan_digest(job, folder=None):
    """One fingerprint over the plan the owner saw: plan.md, or fleet-plan.md for a detailed plan, or both; in the job,
    or in an outbox item's folder (the copies that item sent)."""
    digest = hashlib.sha256()
    found = False
    for name in ('plan.md', 'fleet-plan.md'):
        path = Path(folder or job) / name
        if path.is_file():
            digest.update(name.encode() + b'\0' + path.read_bytes())
            found = True
    return digest.hexdigest() if found else ''


def receipt(job, n):
    """Outbox item n just reached the owner's side (the bot's post event was queued, or the front door's wait handed it
    on): a line in outbox/.delivered with the digest of the plan its copies carried when it was posted (outbox/.staged),
    '-' for none. Never read again here: a copy edited once it was handed on is not what was sent."""
    base_.append(Path(job) / 'outbox' / '.delivered', f'{n} {delivered(job, n, ".staged") or "-"}')


def delivered(job, n, name='.delivered'):
    """The digest of the plan outbox item n carried when it reached the owner's side ('-' for none), or None when it never
    did: a post the relay refused leaves its local copy, which counts for nothing. name '.staged': as it was posted."""
    path = Path(job) / 'outbox' / name
    rows = [row.split() for row in (path.read_text().splitlines() if path.is_file() else [])]
    return next((row[1] for row in rows if len(row) == 2 and row[0] == n), None)


def approve(job, by, item=None):
    """Record the owner's yes to one plan, then wake the lead. In a job a bot or a front door relays: only from outside
    Herdr and Rex, and only for the outbox item the owner said yes to (item), delivered to them, whose plan as delivered
    (its receipt) is still its copy and the plan now; the record stamps that plan. Otherwise the lead could approve its
    own, a yes to one plan could approve another, or a plan edited after delivery could pass for the one shown."""
    current = plan_digest(job)
    if not current:
        raise ValueError('no plan.md or fleet-plan.md to approve')
    front, owner = job_.front_door(job), job_.job_owner(job)
    relay = 'the front door' if front else 'the bot ' + owner
    if front or owner:
        if herdrapi_.inside_herdr():
            raise PermissionError(f'in a job {"a front door" if front else "the bot " + owner} relays, approve runs only from '
                                  f'{"the chat" if front else "the bot"} outside Herdr and Rex (a plain terminal, or over ssh), after '
                                  'the owner said yes to the plan: an agent\'s own say-so never counts')
        if item is None:
            raise PermissionError(f'in a job {relay} relays, approve names the outbox item whose plan the owner said yes to: '
                                  'add --item <its number>, the outbox of the post that sent the plan')
    digest, n = current, None
    if item is not None:
        if not str(item).isdigit():
            raise ValueError(f'--item {base_.line(item)}: an outbox number, such as 2 or 002')
        n = f'{int(item):03d}'
        shown = plan_digest(job, Path(job) / 'outbox' / n)
        if not shown:
            raise PermissionError(f'outbox {n} sent no plan.md or fleet-plan.md: the lead posts it (fleet-job post <job> '
                                  '"PLAN READY" --file plan.md), and only the owner\'s yes to that item is approved')
        sent = delivered(job, n) if front or owner else shown
        if sent is None:
            raise PermissionError(f'outbox {n} never reached {relay}: ' + (
                'run fleet-job wait <job>, send the owner the file it names, and approve only their yes to that item'
                if front else 'its post was not queued, so the owner never saw it. Fix the route, and the lead posts it again'))
        if sent == '-' and delivered(job, n, '.staged') is None and (front or owner):
            raise PermissionError(f'outbox {n} was posted by an older stampede, which kept no fingerprint of the plan it sent: '
                                  'the lead posts it again, and only a yes to the new item is approved')
        if sent != shown:
            raise PermissionError(f'outbox {n} changed since it reached {relay}: the owner saw the plan it carried then, not '
                                  'this. The lead posts it again, and only a yes to the new item is approved')
        if shown != current:
            raise PermissionError(f'the plan changed since outbox {n}: the owner said yes to that one, not this. The lead posts '
                                  'it again, and only a yes to the new item is approved')
        digest = sent
    when = datetime.now().strftime('%Y-%m-%d %H:%M')
    publish(Path(job) / 'approved', f'Approved: {when} by {base_.line(by)}' + (f', outbox {n}' if n else '') + f', plan {digest}\n')
    started = 'helpers' if job_.backend(job) == 'native' else 'panes'
    tell(job, 'lead', f'Approved by {base_.line(by)} at {when}. Start the {started} the plan names.')


def require_approval(job):
    """A review job may open panes only once the owner approved the plan as it stands."""
    job = Path(job)
    if not (job / 'review').is_file():
        return
    record = (job / 'approved').read_text() if (job / 'approved').is_file() else ''
    if not record.rstrip().endswith('plan ' + plan_digest(job)):
        raise PermissionError('the owner asked to see this plan: run fleet-job approve after their yes, '
                              'and again after any change to the plan')


def caller_ids(job):
    """Where a job's event comes from: on the TUI, the caller's Herdr workspace and pane; on Core, the job's key and its
    lead's terminal; on Rex, the job's key, its session and its lead's pane. Never the caller's environment on Core or
    Rex (a TUI pane may run such a job's command)."""
    from . import native as native_
    if job_.backend(job) == 'native':
        return native_.caller_ids(job)
    if job_.backend(job) == 'rex':
        data = rex_.load(job)
        lead = data['agents'].get(job_.roster(job)[1], {}).get('block')
        return {'workspace': rex_.key(job), **({'session': data['session']} if data['session'] else {}),
                **({'lead_pane': lead} if lead else {})}
    if job_.backend(job) != 'core':
        return {key: os.environ[name] for key, name in (('workspace', 'HERDR_WORKSPACE_ID'), ('lead_pane', 'HERDR_PANE_ID'))
                if os.environ.get(name)}
    key = job_.core_key(job)
    address = job_.core_entries(job).get(job_.roster(job)[1], {}).get('address')
    return {'workspace': key, **({'lead_pane': f'hc:{key}/{address}'} if address else {})}
