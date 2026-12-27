"""A clean room: a worker started in an empty folder outside every repo, with its brief and any targeted fix files.
The folder rules, the brief copy and the job's record of which agent is in which room. Imports base and job only."""
import fcntl, json, os, re
from pathlib import Path

from . import job as job_

INSTRUCTIONS = ('CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md', 'AGENTS.override.md')  # what a CLI reads from a folder above
KINDS = ('claude', 'codex')
BRIEF, REPORT, QUESTIONS = 'BRIEF.md', 'REPORT.md', 'QUESTIONS.md'  # a room's own files: nothing it is told names the job folder
DECLINED = Path('.claude/settings.local.json')  # where a Claude room declines the project MCP servers above it, as Esc at the prompt would


def check_start(backend, lead, kind, pane, cwd, yolo_in, program):
    """start --clean-room is for a claude or codex worker on the Herdr TUI, Rex or native Core: else one line on what to do."""
    if lead:
        raise ValueError('a clean room is for a worker, never the lead: start the lead without --clean-room')
    if program:
        raise ValueError('a clean room starts claude or codex with its brief, not a program: drop --clean-room or the program after --')
    if kind not in KINDS:
        raise ValueError(f'a clean room starts claude or codex, not {kind}: start it with --kind claude or --kind codex')
    if cwd or yolo_in is not None:
        raise ValueError('--clean-room is the folder the agent starts in: drop --cwd and --yolo-in')
    if backend == 'core':
        raise ValueError('a --core --relay job takes no clean room, and neither does an agent handed to a pane: start the room '
                         'on a Herdr TUI, Rex or native Core job (new --core)')
    if pane and backend != 'tui':
        raise ValueError('--pane is for the Herdr TUI: on this job stampede opens the room\'s agent itself, so drop --pane')


def refusal(job, folder, brief_text):
    """Why folder cannot be a clean room for this brief, as one line; None when it can.
    Refused: inside a git work tree; inside the job folder or the job's repo; one of INSTRUCTIONS in it or in any folder
    above it; not empty, unless its BRIEF.md is this brief (the same room, started again); a brief that names a path
    inside the job's repo or the job folder, absolute or from ~, by its spelling or, for a path that exists, its identity."""
    folder = Path(folder).expanduser().resolve()
    project = {what: (root.absolute(), root.resolve()) for what, root in  # as the job records it, and resolved
               (('the job folder', Path(job).expanduser()), ("the job's repo", job_.workdir(job).expanduser()))}
    up = [folder, *folder.parents]
    git = next((f for f in up if (f / '.git').exists()), None)
    if git:
        return f'{folder} is inside the git work tree {git}: a clean room sits outside every repo; pick a folder outside it'
    for what, (_, root) in project.items():
        if inside(folder, root):
            return f'{folder} is inside {what} ({root}): a clean room sits outside the project; pick a folder outside it'
    found = next((f / name for f in up for name in INSTRUCTIONS if (f / name).is_file()), None)
    if found:
        return (f'{found} would load into the agent from a folder at or above {folder}: pick a folder with no '
                f'{", ".join(INSTRUCTIONS)} in it or above it')
    if folder.exists() and not folder.is_dir():
        return f'{folder} is a file, not a folder: give a new or empty folder'
    brief = folder / BRIEF
    if folder.is_dir() and not (brief.is_file() and brief.read_text() == brief_text) and any(not own(p) for p in folder.iterdir()):
        return f'{folder} is not empty: a clean room starts empty (or holds this same brief as {BRIEF}); give a new or empty folder'
    for what, roots in project.items():
        root = next((r for r in roots if named(brief_text, r)), None) or (roots[1] if points(brief_text, roots[1]) else None)
        if root:
            return (f'the brief names a path inside {what} ({root}): a clean room gets the facts, never a path into the project; '
                    'take the path out of the brief')
    return None


def inside(folder, root):
    """folder is root or under it: by its path, or by file identity for the folders that exist (a case-insensitive volume)."""
    if folder == root or root in folder.parents:
        return True
    return root.exists() and any(f.exists() and os.path.samefile(f, root) for f in (folder, *folder.parents))


def own(path):
    """A room's own setup, which an empty room may already hold: its BRIEF.md, and a .claude folder with only DECLINED."""
    if path.name == BRIEF:
        return True
    return path.name == DECLINED.parent.name and path.is_dir() and {c.name for c in path.iterdir()} <= {DECLINED.name}


def named(text, root):
    """True when text names root or a path inside it, absolute (as given or resolved) or from ~."""
    forms = {str(root), str(Path(root).absolute())}
    home = Path.home().resolve()
    forms |= {'~/' + str(Path(f).relative_to(home)) for f in forms if Path(f) != home and home in Path(f).parents}
    return any(re.search(re.escape(f) + r'(?![\w-]|\.\w)', text) for f in forms)


QUOTED = r'(?<!\w)`(~?/[^`\n]+)`|(?<!\w)\'(~?/[^\'\n]+)\'|(?<!\w)"(~?/[^"\n]+)"|\]\(<(~?/[^>\n]+)>\)|\]\((~?/[^)\n]+)\)'


def points(text, root):
    """True when an absolute or ~/ path in text exists and is root or inside it by file identity (another spelling).
    A path is a word, or taken whole with its spaces in backticks, quotes or a Markdown link's destination."""
    quoted = [g for groups in re.findall(QUOTED, text) for g in groups if g]
    words = [p.rstrip('.,;:') for p in re.findall(r'(?<![\w.~/-])~?/[^\s`\'"()<>\[\]]+', text)]
    return any(hit(Path(p).expanduser(), root) for p in quoted + words)


def hit(path, root):
    """path exists and is inside root; a path the system cannot stat (too long, say) is no hit."""
    try:
        return path.exists() and inside(path, root)
    except OSError:
        return False


def checked_brief(job, folder, brief):
    text = Path(brief).expanduser().read_text()
    why = refusal(job, folder, text)
    if why:
        raise ValueError(why)
    return text


def report_paths(folder, reports):
    folder = Path(folder).expanduser().resolve()
    reports = [str((folder / Path(r).expanduser()).resolve()) for r in reports] or [str(folder / REPORT)]
    outside = next((r for r in reports if not inside(Path(r), folder) or Path(r) == folder), None)
    if outside:
        raise ValueError(f'--report {outside} is outside the room: a room\'s report sits in the room; give a file in {folder}')
    return reports


def prepare(job, agent, folder, brief, kind=None, sources=None):
    """Make the room and record it: refusal() first (ValueError with its line), then the folder, the brief copied in as
    BRIEF.md, and agent -> folder in <job>/rooms.json. Returns (the folder, its BRIEF.md), both absolute.
    A Claude room (kind claude) also declines every project MCP server of the folders above it (decline), so Claude
    never stops at its prompt about one."""
    text = checked_brief(job, folder, brief)
    folder = Path(folder).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if sources:
        files = folder / 'files'
        files.mkdir(mode=0o700)
        for name, source in sources.items():
            copy = files / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            with copy.open('xb') as out:
                out.write(source.read_bytes())
        text = fix_brief(text, sources)
    if not (folder / BRIEF).is_file() or (folder / BRIEF).read_text() != text:  # the same room, or --brief named the copy
        (folder / BRIEF).write_text(text)
    if kind == 'claude':
        decline(folder)
    record(job, agent, folder)
    return folder, folder / BRIEF


def enter(job, agent, kind, folder, brief, reports, targets=()):
    """A start into a room: (the folder, its BRIEF.md, its reports), made by prepare. The reports are its REPORT.md by
    default; a relative one is a file in the room; one outside the room is refused (ValueError) before anything is made."""
    sources = check_fix(job, agent, folder, reports, targets) if targets else None
    reports = report_paths(folder, reports)
    folder, copy = prepare(job, agent, folder, brief, kind, sources)
    return folder, str(copy), reports


def record(job, agent, folder):
    """Set the agent's room in <job>/rooms.json, or drop it when folder is None, under the job's rooms lock."""
    path = Path(job) / 'rooms.json'
    with (Path(job) / '.rooms.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rooms = json.loads(path.read_text()) if path.is_file() else {}
        rooms.pop(agent, None)
        if folder:
            rooms[agent] = str(folder)
        staged = path.with_name('.rooms.json.tmp')  # moved into place whole: a reader never sees half a file
        staged.write_text(json.dumps(rooms, indent=2, sort_keys=True) + '\n')
        os.replace(staged, path)


def leave(job, agent):
    """A name started again without --clean-room is an ordinary worker: forget its room, so it gets the job folder."""
    if of(job, agent):
        record(job, agent, None)


def decline(folder):
    """Add the server names of every .mcp.json above folder (its mcpServers keys; one that does not parse is skipped) to
    folder/DECLINED's disabledMcpjsonServers, keeping what that file holds. No names: no file. A file that does not
    parse is left as it is."""
    names = set()
    for above in folder.parents:
        try:
            names |= set(json.loads((above / '.mcp.json').read_text()).get('mcpServers') or {})
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    path = folder / DECLINED
    if not names:
        return
    try:
        settings = json.loads(path.read_text()) if path.is_file() else {}
    except ValueError:
        return
    settings['disabledMcpjsonServers'] = sorted(set(settings.get('disabledMcpjsonServers') or []) | names)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + '\n')


def of(job, agent):
    """The room this agent of the job was started in, or None."""
    path = Path(job) / 'rooms.json'
    folder = json.loads(path.read_text()).get(agent) if path.is_file() else None
    return Path(folder) if folder else None


def add_dir(job, agent):
    """The flags that give an agent the job folder: none for an agent in a room, else ['--add-dir', <job>]."""
    return [] if of(job, agent) else ['--add-dir', str(Path(job).absolute())]


def fix_sources(job: Path, targets: list[str]) -> dict[Path, Path]:
    """Map each selected path relative to the repo to the source of its private copy."""
    if not (Path(job) / 'workdir').is_file() or not job_.workdir(job).expanduser().is_absolute():
        raise ValueError('--targeted-fix needs a job with a recorded repo')
    root = job_.workdir(job).expanduser().resolve()
    instructions = {f.lower() for f in INSTRUCTIONS}
    sources = {}
    for target in targets:
        name = Path(target)
        source = root / name
        if (name.is_absolute() or any(part.startswith('.') for part in name.parts) or not target.isprintable()
                or name.name.lower() in instructions or not source.is_file() or source.resolve() != source
                or inside(source, Path(job).resolve())):
            raise ValueError(f'--targeted-fix {target!r} needs a regular, non-hidden file relative to the repo, '
                             'without links, parent steps or agent instructions')
        if any(source.samefile(other) for other in sources.values()):
            raise ValueError(f'--targeted-fix {target!r} names the same file twice')
        sources[name] = source
    return sources


def check_fix(job, agent, folder, reports, targets):
    if reports:
        raise ValueError('--targeted-fix uses REPORT.md in the room: drop --report')
    if agent == 'lead' or agent in job_.roster(job)[0] or of(job, agent):
        raise ValueError('--targeted-fix needs a fresh worker name')
    folder = Path(folder).expanduser().resolve()
    if folder.is_dir() and any(folder.iterdir()):
        raise ValueError('--targeted-fix needs a fresh, empty room')
    return fix_sources(job, targets)


def fix_brief(text, sources):
    files = '\n'.join(f'- files/{path}' for path in sources)
    return (f'{text.rstrip()}\n\n## Targeted fix limits\n'
            f'Only make the requested fix in these copies in this room.\n{files}\n'
            'Stay in this room. Do not fetch history, delegate, refactor other code, commit or deploy. '
            'Run one quick smoke check on the change with tools already available. '
            'Do not build or start simulators, create custom harnesses, run full suites or run benchmarks. '
            'If the fix or check needs more, stop and report the blocker. '
            'Write REPORT.md with Status: DONE, the edits, the check and its result or what remains unverified. '
            'The lead reviews and applies the edits.\n')
