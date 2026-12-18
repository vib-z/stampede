"""stampede dashboard: your jobs on a live Faceplate board (dashboards/stampede.toml), else the same jobs as text; with a job,
that job's own board (<job>/dashboard.toml, from dashboards/job.toml), else the job as text. It only reads the job folders:
no Herdr, no Core, no network, so it can run beside any job and never stop one. The one write is a job's board file."""
import contextlib, json, os, shutil, sys, time
from pathlib import Path

from . import base as base_, job as job_, owner as owner_, settings as settings_

BOARD = base_.SCRIPTS.parents[2] / 'dashboards/stampede.toml'
JOB_BOARD = base_.SCRIPTS.parents[2] / 'dashboards/job.toml'
LAUNCHER = base_.SCRIPTS.parents[2] / 'scripts/stampede'
INSTALL = 'brew install vib-z/tap/faceplate'
SHOWN = 20  # ponytail: the newest 20 job folders; a flag for more when someone needs it
IDLE = 24 * 3600  # an unfinished job with nothing changed for a day reads idle, not working


def age(secs):
    secs = max(0, int(secs))
    minutes, hours, days = secs // 60, secs // 3600, secs // 86400
    return f'{days}d {hours % 24}h' if days else f'{hours}h {minutes % 60:02d}m' if hours else f'{minutes}m' if minutes else 'now'


def newest_line(path):
    try:
        return base_.line(next((row for row in reversed(Path(path).read_text(errors='replace').splitlines()) if row.strip()), ''))
    except OSError:
        return ''


def open_gates(folder):
    """Each gate asked in this job that has no recorded yes, oldest asked first, as its question. One it cannot read is
    left out. A no leaves no file, so a refused gate stays open here until the job finishes."""
    found = []
    for path in (folder / 'gates').glob('*.json'):
        try:
            if not path.with_suffix('.approved').exists():
                gate = json.loads(path.read_text())
                found.append((str(gate.get('asked', '')), path.stat().st_mtime, owner_.gate_question(gate)))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return [question for *_, question in sorted(found)]


def last_change(folder):
    """The newest change in the folder, one level down too: a worker that rewrites reports/<lane>.md counts. An entry it
    cannot read is left out, never the job."""
    paths = [folder]
    for child in folder.iterdir():
        paths.append(child)
        if child.is_dir() and not child.is_symlink():
            with contextlib.suppress(OSError):
                paths.extend(child.iterdir())
    times = []
    for path in paths:
        with contextlib.suppress(OSError):
            times.append(path.lstat().st_mtime)
    return max(times)


def row(folder, now):
    """One job as the board reads it. state uses Faceplate's words: done (finish ran), blocked (a gate waits for your yes),
    idle (unfinished, nothing changed for a day) or working."""
    finished = folder / 'finished'
    done = finished.is_file()
    gates = [] if done else open_gates(folder)
    changed = last_change(folder)
    summary = base_.line(finished.read_text(errors='replace'))[:300] if done else ''
    state = 'done' if done else 'blocked' if gates else 'idle' if now - changed > IDLE else 'working'
    question = gates[0] if gates else ''
    owner = (folder / 'owner').read_text().strip() if (folder / 'owner').is_file() else ''
    lead = (folder / 'lead').read_text().strip() if (folder / 'lead').is_file() else ''
    return {'name': folder.name, 'folder': str(folder), 'owner': owner or 'local', 'backend': job_.backend(folder), 'lead': lead,
            'state': state, 'since': int(changed), 'age': age(now - changed), 'gates_open': len(gates), 'question': question,
            'msg': question or summary or newest_line(folder / 'inbox.log'), 'summary': summary}


def started(folder):
    """When new wrote the job: its ask.md or lead file, whichever is older. Never moves, so rows keep their place."""
    return min((folder / name).stat().st_mtime for name in ('ask.md', 'lead') if (folder / name).is_file())


def jobs(root):
    """The newest job folders under <root>/jobs, newest start first."""
    base = root / 'jobs'
    found = []
    for folder in base.iterdir() if base.is_dir() else ():
        try:
            if folder.is_dir() and ((folder / 'lead').is_file() or (folder / 'ask.md').is_file()):
                found.append((started(folder), folder))
        except OSError:
            continue
    now, rows = time.time(), []
    for _, folder in sorted(found, key=lambda pair: pair[0], reverse=True)[:SHOWN]:
        try:
            rows.append(row(folder, now))
        except (OSError, ValueError):  # a folder removed or half-written while it was read: leave it out this time
            continue
    return rows


def agents(folder, done):
    """Each agent of agents.tsv, the lead first, as the board reads it: {name, kind, state, since, age, last, status,
    report}. state in Faceplate's words: done (the job finished, or its report has a Status), blocked (its question waits
    for the lead), the Rex pane's own state when Rex recorded one, idle (its newest line is a TURN or GONE), else working."""
    raise NotImplementedError


def needs(folder, done):
    """What waits on an answer, oldest first: each open gate (label you) and each worker question the lead has not
    answered (label <agent> asks the lead), as {label, state: blocked, since, question, where}. A finished job: none."""
    raise NotImplementedError


def job_doc(folder):
    """One job as its board reads it: row()'s fields, then agents, needs and lines (the newest inbox.log lines)."""
    raise NotImplementedError


def write_board(folder):
    """<job>/dashboard.toml from dashboards/job.toml, with the job's name as its title and full paths in its source. Never
    replaces a board that is there: the lead may have added panels. Returns its path."""
    raise NotImplementedError


def text(root, rows):
    if not rows:
        print(f'no jobs yet in {root / "jobs"}')
    width = max((len(r['name']) for r in rows), default=0)
    for r in rows:
        print(f'{r["state"]:<8} {r["name"]:<{width}}  {r["age"]:>7}  {r["msg"][:120]}'.rstrip())


def main(as_text=False, as_json=False, job=None):
    root = job_.jobs_root()
    if as_json:
        print(json.dumps({'ok': True, 'jobs_root': str(root), 'jobs': jobs(root)}, indent=1))
        return 0
    settings = settings_.current()
    board_wanted, faceplate = not as_text and settings.get('dashboard.app') == 'faceplate', shutil.which('faceplate')
    if board_wanted and faceplate:
        board = settings.get('dashboard.board')
        # Faceplate runs the source from the board's folder, and a new Rex pane gets only part of this environment
        inline = ['--inline'] if os.environ.get('REX_BLOCK') else []
        os.environ['FLEET_JOBS_ROOT'] = str(root)
        sys.stdout.flush()
        try:
            os.execv(faceplate, ['faceplate', 'dash', *inline, os.path.expanduser(board) if board else str(BOARD)])
        except OSError as error:
            print(f'faceplate did not start ({base_.line(error)}), so these are your jobs as text', file=sys.stderr)
    text(root, jobs(root))
    sys.stdout.flush()  # the list first, then the hint, also when both go to one pipe
    if board_wanted and not faceplate:
        print(f'faceplate is not on PATH, so these are your jobs as text. For the live board: {INSTALL} (docs/DASHBOARD.md)',
              file=sys.stderr)
    return 0
