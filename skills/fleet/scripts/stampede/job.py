"""The job folder and its record: roster, backend, keys, markers, owner and core.json."""
import contextlib, fcntl, functools, hashlib, json, os, re, subprocess
from datetime import datetime
from pathlib import Path

from . import base as base_, screen as screen_, settings as settings_


def roster(job):
    """name -> kind from agents.tsv, and the lead's name from the `lead` file."""
    job = Path(job)
    people = {}
    tsv = job / 'agents.tsv'
    if tsv.is_file():
        for row in tsv.read_text().splitlines():
            if row and not row.startswith('#'):
                name, kind = row.split('\t')[:2]
                people[name] = kind
    lead = (job / 'lead').read_text().strip() if (job / 'lead').is_file() else ''
    return people, lead


def lead_kind(job):
    """The lead's CLI, from agents.tsv: claude, codex or any other agent: one Herdr starts on the TUI, one on PATH on Rex and Herdr Core."""
    people, lead = roster(job)
    return people.get(lead, 'claude')


def typed(kind):
    """True for a lead with no file hook, which is every kind but claude: its brief pointer and each new line of its inbox
    are typed into its pane or terminal once it is idle, so a yes typed there never counts and only the recorded yes does."""
    return kind != 'claude'


def job_owner(job):
    """The bot that started the job (fleet-job new wrote it), or '' for a job started locally."""
    path = Path(job) / 'owner'
    owner = path.read_text().strip() if path.is_file() else ''
    if owner and not base_.OWNER.fullmatch(owner):
        raise ValueError('the owner file of this job holds no bot slug: ' + base_.line(owner))
    return owner


def front_door(job):
    """True when a chat outside Herdr started the job and stays the owner's only contact (fleet-job new --front-door)."""
    return (Path(job) / 'front-door').is_file()


def events_dir():
    """Owner tags, job markers and the default routes folder: HERDR_EVENTS_DIR, else ~/.config/herdr-events."""
    return Path(os.environ.get('HERDR_EVENTS_DIR') or Path.home() / '.config/herdr-events').expanduser()


def starter(workspace):
    """At fleet-job new: HERDR_EVENTS_OWNER, else the workspace's owner tag (herdr-events-owner); '' when local.
    A slug that is set but malformed is refused: it must never turn a bot's job into a local one."""
    owner, source = os.environ.get('HERDR_EVENTS_OWNER', '').strip(), 'HERDR_EVENTS_OWNER'
    tag = events_dir() / 'owners' / str(workspace)
    if not owner and workspace and tag.is_file():
        owner = next((row[len('owner='):].strip() for row in tag.read_text().splitlines() if row.startswith('owner=')), '')
        source = 'the owner tag of ' + str(workspace)
    if owner and not base_.OWNER.fullmatch(owner):
        raise ValueError(f'{source} holds no bot slug ({base_.line(owner)}): fix it with herdr-events-owner, then start again')
    return owner


def job_marker(workspace):
    """File whose presence means this workspace (or Core or Rex job key) has an open job. None for any other id."""
    if not workspace or not any(r.fullmatch(str(workspace)) for r in (base_.WS_ID, base_.KEY, base_.REX_KEY)):
        return None
    return events_dir() / 'jobs' / str(workspace)


def mark_job(workspace, job):
    path = job_marker(workspace)
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(Path(job).absolute()) + '\n')
    (Path(job) / 'workspace').write_text(str(workspace) + '\n')


def clear_job_marker(workspace, job):
    path = job_marker(workspace)
    if path is None or not path.is_file():
        return
    if path.read_text().strip() == str(Path(job).absolute()):
        path.unlink()


def backend(job):
    """'native' for a job stampede new --core made, 'core' for one new --core --relay made, 'rex' for one new --rex made;
    'tui' for every other job, those made before Core included."""
    path = Path(job) / 'backend'
    found = path.read_text().strip() if path.is_file() else ''
    return found if found in ('native', 'core', 'rex') else 'tui'


def job_key(job):
    """A new Core job's key: hc- and the first 12 hex of the SHA-256 of the job folder's absolute path."""
    return 'hc-' + hashlib.sha256(str(Path(job).absolute()).encode()).hexdigest()[:12]


def record_path(job):
    """Outside the job folder and the repo, which the job's agents write: <HERDR_EVENTS_DIR>/gates/<the job's key>.json."""
    return events_dir() / 'gates' / (job_key(job) + '.json')


def owner_record(job):
    """The job's record as new wrote it, or {} (none, or one naming another folder)."""
    try:
        found = json.loads(record_path(job).read_text())
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) and found.get('job') == str(Path(job).absolute()) else {}


def profile_env(job) -> dict[str, str]:
    """The agent home folders fixed at new, from this job's owner-side record."""
    profile = owner_record(job).get('profile', {})
    if not isinstance(profile, dict) or any(name not in settings_.PROFILE or not settings_.account_path(path)
                                            for name, path in profile.items()):
        raise ValueError(f'{job}: invalid saved account folders')
    if not profile and (Path(job) / 'profile').exists():
        raise ValueError(f'{job}: the saved account folders are missing. Check HERDR_EVENTS_DIR before starting an agent')
    return profile


def core_key(job):
    """The key a Core job recorded at new, in its workspace file."""
    path = Path(job) / 'workspace'
    key = path.read_text().strip() if path.is_file() else ''
    if not base_.KEY.fullmatch(key):
        raise ValueError(f'{job} is no Herdr Core job: its workspace file holds no hc- key')
    return key


def endpoint(job):
    """The Herdr Core a job was made on: HC_SESSION and HC_SOCKET as they were at new; '' is Core's default."""
    path = Path(job) / 'endpoint'
    return json.loads(path.read_text()) if path.is_file() else {'session': '', 'socket': ''}


def core_entries(job):
    path = Path(job) / 'core.json'
    return json.loads(path.read_text()) if path.is_file() else {}


def bind(job, agent, fields, fresh=False):
    """Update one agent's entry in core.json ({state, address, name, role, session, socket, reason}): under core.json.lock
    only for this write, by a temporary file and os.replace, so no writer clobbers another's. fresh: a new launch's entry."""
    job = Path(job)
    with (job / 'core.json.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = core_entries(job)
        entries[agent] = dict(fields) if fresh else {**entries.get(agent, {}), **fields}
        temporary = job / ('.core.json.' + str(os.getpid()))
        temporary.write_text(json.dumps(entries, indent=1) + '\n')
        os.replace(temporary, job / 'core.json')
    return entries[agent]


@contextlib.contextmanager
def launching(job, agent):
    """Own this agent's launch: an exclusive lock on <job>/locks/<agent>.lock, held until its entry is live or failed.
    The kernel drops it when the caller dies, so a lock nobody holds means no launch is in flight, whatever core.json says."""
    path = Path(job) / 'locks' / (agent + '.lock')
    path.parent.mkdir(exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            holder = os.read(fd, 32).decode(errors='replace').strip() or 'unknown'
            raise ValueError(f'{agent} is being started by another caller (pid {holder})') from None
        os.ftruncate(fd, 0)
        os.pwrite(fd, str(os.getpid()).encode(), 0)
        yield
    finally:
        os.close(fd)


def record(job, agent, kind, brief, args, session=''):
    """How an agent was started, for reopen (agents.tsv); a Claude agent's session id is chosen by stampede on Core."""
    subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-reopen-snapshot'), 'record', str(job), agent, kind,
                    str(brief), *(['--session', session] if session else []), '--', *args], check=True, capture_output=True)


def snapshot(job):
    """Refresh a Core job's reopen record (REOPEN.md and reopen.sh, from agents.tsv and core.json)."""
    subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-reopen-snapshot'), core_key(job), str(job)],
                   check=True, capture_output=True)


def agent_rows(job):
    """agents.tsv: name -> {kind, session, brief, args}."""
    path, rows = Path(job) / 'agents.tsv', {}
    for row in (path.read_text().splitlines() if path.is_file() else []):
        if row and not row.startswith('#'):
            cells = (row.split('\t') + [''] * 5)[:5]
            rows[cells[0]] = dict(zip(('kind', 'session', 'brief', 'args'), cells[1:]))
    return rows


FILLER = {'a', 'an', 'the', 'on', 'in', 'of', 'to', 'for', 'and', 'please', 'can', 'you', 'we', 'i', 'my', 'our', 'it', 'this', 'that'}


def slug(ask):
    words = [w for w in re.findall(r'[a-z0-9]+', ask.lower().split('\n')[0]) if w not in FILLER]
    out = ''
    for word in words:
        if len(out) + bool(out) + len(word) > 24:
            break
        out += '-' * bool(out) + word
    return out or 'job'


def jobs_root():
    """Every job folder lives under <root>/jobs, never in the repo it works on (owner, 25 Oct 2026)."""
    return Path(settings_.current().get('jobs_root')).expanduser().absolute()


def new_folder(base, owner):
    """A new job's folder, on every backend: <jobs root>/jobs/<date>-<owner or local>-<name>, and its name. The same name
    again that day, from another repo or ask, takes -2, -3, ..., and lead-<name> stays a valid 32-character NAME."""
    for n in range(1, 100):
        name = base if n == 1 else f'{base[:26 - len(str(n))].rstrip("-")}-{n}'
        job = jobs_root() / 'jobs' / f'{datetime.now():%Y-%m-%d}-{owner or "local"}-{name}'
        if not job.exists():
            return job, name
    raise ValueError(f'99 jobs named {base} today: pass --name')


def workdir(job):
    """The repo a job works on: its workdir file; a Core job made before the one folder rule sits in the repo itself."""
    path = Path(job) / 'workdir'
    return Path(path.read_text().strip()) if path.is_file() else Path(job).absolute().parent


def make_job(repo, job, ask, owner, review, name, front=False, *, dashboard=False):
    """Create the job folder and return the lead's name. Only --dashboard requests a board."""
    brief = screen_.decode(ask)
    job.mkdir(parents=True, exist_ok=False)
    if brief.pictures:
        evidence = job / 'screen'
        evidence.mkdir(mode=0o700)
        for number, png in enumerate(brief.pictures, 1):
            with (evidence / screen_.filename(number)).open('xb') as picture:
                picture.write(png)
    (job / 'workdir').write_text(str(repo) + '\n')
    (job / 'ask.md').write_text(brief.ask)
    if owner:
        (job / 'owner').write_text(owner + '\n')
    if review:
        (job / 'review').write_text('The owner asked to see the plan before any pane opens.\n')
    if front:
        (job / 'front-door').write_text('The chat that started this job is the owner\'s only contact: it relays <job>/outbox.\n')
    lead = 'lead-' + name
    (job / 'lead').write_text(lead + '\n')
    if dashboard:
        with contextlib.suppress(OSError, ValueError):
            write_board(job)
    return lead


JOB_BOARD = base_.SCRIPTS.parents[2] / 'dashboards/job.toml'
LAUNCHER = base_.SCRIPTS.parents[2] / 'scripts/stampede'


def write_board(folder):
    """<job>/dashboard.toml from dashboards/job.toml, with the job's name as its title and full paths in its source. Never
    replaces a board that is there: the lead may have added panels. Returns its path."""
    folder = Path(folder).expanduser().absolute()
    path = folder / 'dashboard.toml'
    if path.exists():
        return path
    board = JOB_BOARD.read_text(encoding='utf-8')
    toml = functools.partial(json.dumps, ensure_ascii=False)  # a TOML basic string: JSON's escapes, any other character as it is
    for old, new in (('title = "stampede job"', f'title = {toml(folder.name)}'),
                     ('exec = ["stampede", "dashboard", ".", "--json"]',
                      f'exec = [{toml(str(LAUNCHER))}, "dashboard", {toml(str(folder))}, "--json"]')):
        if old not in board:
            raise ValueError(f'{JOB_BOARD} has no line {old}')
        board = board.replace(old, new, 1)
    data = board.encode()  # before the file exists: a name that is not UTF-8 leaves no empty board behind
    with path.open('xb') as out:  # never over one written in the meantime
        out.write(data)
    return path


def core_repo(cwd):
    """A Core job's repo: --cwd, else the git root of the current folder; under FLEET_TRUST_ROOT, as herdr-trust requires."""
    if cwd is None:
        top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
        if top.returncode:
            raise ValueError('new needs --cwd <repo> on Herdr Core or Rex, or run it inside a git repo')
        cwd = top.stdout.strip()
    repo = Path(cwd).expanduser().resolve()
    root = Path(settings_.current().get('trust_root')).expanduser().resolve()
    if not repo.is_dir() or (repo != root and root not in repo.parents):
        raise ValueError(f'{repo} is not a folder under FLEET_TRUST_ROOT ({root}): run herdr-trust on a repo there first')
    return repo


def tag_owner(job, key, owner):
    """A Core or Rex job's owner tag: its bot, and on Core the core it runs on (when not the default), which the
    watchdog asks."""
    point = endpoint(job)
    (events_dir() / 'owners').mkdir(parents=True, exist_ok=True)
    (events_dir() / 'owners' / key).write_text(f'owner={owner}\n' + ''.join(f'{k}={point[k]}\n' for k in ('session', 'socket') if point.get(k)))
