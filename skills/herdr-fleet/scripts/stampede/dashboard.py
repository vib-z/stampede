"""stampede dashboard: your jobs on a live Faceplate board (dashboards/stampede.toml), else the same jobs as text; with a job,
that job's own board (<job>/dashboard.toml, from dashboards/job.toml), else the job as text. It only reads the job folders:
no Herdr, no Core, no network, so it can run beside any job and never stop one. The one write is a job's board file."""
import contextlib, json, os, re, shutil, sys, time
from pathlib import Path

from . import base as base_, job as job_, owner as owner_, settings as settings_

BOARD = base_.SCRIPTS.parents[2] / 'dashboards/stampede.toml'
INSTALL = 'brew install vib-z/tap/faceplate'
SHOWN = 20  # ponytail: the newest 20 job folders; a flag for more when someone needs it
IDLE = 24 * 3600  # an unfinished job with nothing changed for a day reads idle, not working
STATES = ('working', 'idle', 'done', 'blocked')  # Faceplate's words that a Rex pane's status record also uses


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
    """Each gate asked in this job that has no recorded yes, oldest asked first, as (asked, mtime, question, path). One it
    cannot read is left out. A no leaves no file, so a refused gate stays open here until the job finishes."""
    found = []
    for path in (folder / 'gates').glob('*.json'):
        try:
            if not path.with_suffix('.approved').exists():
                gate = json.loads(path.read_text())
                found.append((str(gate.get('asked', '')), path.stat().st_mtime, owner_.gate_question(gate), path))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return sorted(found, key=lambda gate: gate[:2])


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
    gates = [] if done else [question for _, _, question, _ in open_gates(folder)]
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


LINES = 20  # the newest inbox.log lines a job's board shows
STATUS = re.compile(r'Status:\s*([A-Z]+)\b')


def mtime(path):
    with contextlib.suppress(OSError):
        return path.stat().st_mtime
    return 0


def read_json(path):
    with contextlib.suppress(OSError, ValueError):
        doc = json.loads(path.read_text())
        return doc if isinstance(doc, dict) else {}
    return {}


def report_status(path):
    """The Status word in a report's first 10 lines (DONE, PASS, FINDINGS, ...), or ''."""
    with contextlib.suppress(OSError):
        for row in path.read_text(errors='replace').splitlines()[:10]:
            found = STATUS.match(row.strip())
            if found:
                return found.group(1)
    return ''


def members(folder):
    """name -> {kind, brief, reports, ended}: agents.tsv (the Herdr TUI, Rex and Core relay), then the nodes of a native
    job's tree.json, whose state says when an agent's terminal ended ('' while it lives, failed for a non-zero exit).
    reports: the report paths its start recorded (hooks/<name>.json, a node's report), as recorded, then reports/<name>.md."""
    found = {name: {'kind': row['kind'], 'brief': row['brief'], 'reports': [], 'ended': ''}
             for name, row in job_.agent_rows(folder).items()}
    nodes = read_json(folder / 'tree.json').get('nodes')
    for name, node in nodes.items() if isinstance(nodes, dict) else ():
        if isinstance(node, dict):
            entry = found.setdefault(name, {'kind': str(node.get('kind') or ''), 'brief': str(node.get('brief') or ''),
                                            'reports': [], 'ended': ''})
            entry['reports'] += [str(node['report'])] if node.get('report') else []
            failed = node.get('state') == 'failed' or node.get('exit_code') not in (None, 0)
            entry['ended'] = '' if node.get('state') in (None, '', 'live', 'starting') else 'failed' if failed else str(node['state'])
    for name, entry in found.items():
        recorded = read_json(folder / 'hooks' / (name + '.json')).get('reports')
        entry['reports'] = [str(r) for r in (recorded if isinstance(recorded, list) else [])] + entry['reports'] + [f'reports/{name}.md']
    return found


def agents(folder, done):
    """Each agent of the job (members), the lead first, as the board reads it: {name, kind, state, since, age, last, status,
    report}. state in Faceplate's words, the first that holds: done (the job finished), the Rex pane's own state while it
    lives, error (a native terminal that failed), done (a report has a Status), idle (its pane or terminal ended, or its
    newest line is a TURN or GONE), else working. report: the first with a Status, else the first there. last: its newest
    line (one that names it, or a REPORT of one of its reports); the lead's, its newest post."""
    lines = inbox_lines(folder, keep=None)
    posts = [row for row in inbox_lines(folder, 'outbox.log', keep=None) if row.split()[1:2] == ['post']]
    panes, live = read_json(folder / 'rex.json').get('agents', {}), read_json(folder / 'rex-events.json')
    lead, now, found = job_.roster(folder)[1], time.time(), []
    for name, cells in members(folder).items():
        paths = [folder / r for r in cells['reports']]
        report = next((path for path in paths if report_status(path)), None) or next((path for path in paths if path.is_file()), paths[-1])
        status = report_status(report)
        said = [row for row in lines if row.split()[1:2] in ([name], [name + ':'])
                or row.startswith('REPORT ') and row[len('REPORT '):] in cells['reports']]
        pane = live.get((panes.get(name) or {}).get('block', ''))
        pane = pane if isinstance(pane, dict) else {}
        ended = cells['ended'] or pane.get('ended')  # Rex writes no GONE line when the lead's pane ends
        rex = None if ended else pane.get('state')
        state = ('done' if done else rex if rex in STATES else 'error' if cells['ended'] == 'failed' else 'done' if status
                 else 'idle' if ended or (said and said[-1].startswith(('TURN ', 'GONE '))) else 'working')
        files = [report, folder / 'inbox' / (name + '.md')] + ([Path(cells['brief'])] if cells['brief'] else [])
        since = max(mtime(path) for path in files) or mtime(folder / 'agents.tsv') or mtime(folder / 'tree.json') or mtime(folder)
        found.append({'name': name, 'kind': cells['kind'], 'state': state, 'since': int(since), 'age': age(now - since),
                      'last': ((posts if name == lead else []) or said or [''])[-1], 'status': status,
                      'report': str(report) if report.is_file() else ''})
    return found


def needs(folder, done):
    """Each gate waiting for your yes, oldest asked first, as {label: you, state: blocked, since, question, where}. A
    finished job: none."""
    if done:
        return []
    return [{'label': 'you', 'state': 'blocked', 'since': int(at), 'question': question, 'where': str(path)}
            for _, at, question, path in open_gates(folder)]


def inbox_lines(folder, name='inbox.log', keep=LINES):
    """The newest keep lines of a log in the job folder (None: all), oldest first; blank ones left out."""
    with contextlib.suppress(OSError):
        rows = [base_.line(row) for row in (folder / name).read_text(errors='replace').splitlines() if row.strip()]
        return rows[-keep:] if keep else rows
    return []


def job_doc(folder):
    """One job as its board reads it: row()'s fields, then agents, needs and lines (the newest inbox.log lines)."""
    folder = Path(folder).expanduser().absolute()
    doc = row(folder, time.time())
    done = doc['state'] == 'done'
    return {'ok': True, **doc, 'agents': agents(folder, done), 'needs': needs(folder, done), 'lines': inbox_lines(folder)}


def text(root, rows):
    if not rows:
        print(f'no jobs yet in {root / "jobs"}')
    width = max((len(r['name']) for r in rows), default=0)
    for r in rows:
        print(f'{r["state"]:<8} {r["name"]:<{width}}  {r["age"]:>7}  {r["msg"][:120]}'.rstrip())


def text_job(doc):
    """The job's own line, as on the jobs board, then one line per agent."""
    text(None, [doc])
    width = max((len(a['name']) for a in doc['agents']), default=0)
    for a in doc['agents']:
        print(f'  {a["state"]:<8} {a["name"]:<{width}}  {a["age"]:>7}  {a["last"][:110]}'.rstrip())


def main(as_text=False, as_json=False, job=None):
    root, folder = job_.jobs_root(), Path(job).expanduser().absolute() if job else None
    if as_json:
        print(json.dumps(job_doc(folder) if folder else {'ok': True, 'jobs_root': str(root), 'jobs': jobs(root)}, indent=1))
        return 0
    settings = settings_.current()
    board_wanted, faceplate = not as_text and settings.get('dashboard.app') == 'faceplate', shutil.which('faceplate')
    what = 'this is the job' if folder else 'these are your jobs'
    if board_wanted and faceplate:
        try:
            # a job made before job boards gets its board now; the jobs board is the setting's, else this checkout's
            board = str(job_.write_board(folder)) if folder else os.path.expanduser(settings.get('dashboard.board') or '') or str(BOARD)
            # Faceplate runs the source from the board's folder, and a new Rex pane gets only part of this environment
            inline = ['--inline'] if os.environ.get('REX_BLOCK') else []
            os.environ['FLEET_JOBS_ROOT'] = str(root)
            sys.stdout.flush()
            os.execv(faceplate, ['faceplate', 'dash', *inline, board])
        except (OSError, ValueError) as error:
            print(f'faceplate did not start ({base_.line(error)}), so {what} as text', file=sys.stderr)
    text_job(job_doc(folder)) if folder else text(root, jobs(root))
    sys.stdout.flush()  # the list first, then the hint, also when both go to one pipe
    if board_wanted and not faceplate:
        print(f'faceplate is not on PATH, so {what} as text. For the live board: {INSTALL} (docs/DASHBOARD.md)',
              file=sys.stderr)
    return 0
