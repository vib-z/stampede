"""The patterns, the scripts folder and the helpers with no dependency."""
import fcntl, re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
NAME = re.compile(r'[a-z][a-z0-9_-]{0,31}')
OWNER = re.compile(r'[a-z0-9][a-z0-9_-]{0,40}')  # a bot slug, as herdr-events-owner takes it
SHA = re.compile(r'[0-9a-f]{40}([0-9a-f]{24})?')
GATE = re.compile(r'[0-9a-f]{12}')
WS_ID = re.compile(r'w[0-9A-Za-z]+')
KEY = re.compile(r'hc-[0-9a-f]{12}')  # a Herdr Core job's key, where a TUI job has its workspace id
REX_KEY = re.compile(r'rex-[0-9a-f]{12}')  # a Rex job's key: its agents carry it, so the push hook knows them


def grid_split(sizes, below):
    """Pane id -> (fractional width, height), oldest first. Split the largest, newest on ties."""
    pane = max(reversed(sizes), key=lambda p: round(sizes[p][0] * sizes[p][1], 6))
    width, height = sizes[pane]
    return pane, 'right' if 2 * width > height else below


def line(value):
    return ' '.join(str(value).split())


def append(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as out:
        fcntl.flock(out, fcntl.LOCK_EX)
        out.write(text.rstrip('\n') + '\n')
PANE_ID = re.compile(r'[A-Za-z0-9_-]+:[A-Za-z0-9_-]+')  # a Herdr pane id, such as w1:p2


FOLLOWER = SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-event-core'


SESSION = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
class Retry(ValueError):
    """A refusal that carries the command to run instead: cli.main prints it on a line of its own, exactly as built (never
    through line, which would fold the spaces inside a quoted path)."""
    def __init__(self, text, command):
        super().__init__(text)
        self.command = command


MIN_PYTHON = (3, 9)  # the oldest Python the unit suite passes on (CI runs it); fleet_job.py refuses an older one


def detach(argv, log):
    """Start argv in the background, in a session of its own, its output appended to log, and return at once. A short
    shell starts it and exits, so nothing here waits on it or holds its process."""
    import subprocess
    with Path(log).open('a') as out:
        subprocess.run(['/bin/sh', '-c', '"$@" &', 'sh', *map(str, argv)], stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                       start_new_session=True)

ESCAPE = re.compile(r'\x1b(?:\[([0-9;:?]*)([@-~])|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)')  # CSI, OSC, or a two-byte escape

MCP_ONE = re.compile(r'New MCP server found in (this project|\.mcp\.json): \S')
MCP_SAFE = 'Continue without using this MCP server'
MCP_END = re.compile(re.escape(MCP_SAFE) + r' (?i:enter to confirm · esc to reject)')
MCP_KEY = 'esc'  # rejects the server whichever choice is selected when it lands, as the safe choice does
MCP_SKIPPED = f'Claude asked about a new project MCP server: stampede pressed Esc, which leaves it off as "{MCP_SAFE}" does'


def claude_mcp_prompt(screen):
    """True only when the screen ends in Claude's prompt about one new project MCP server with its safe choice selected:
    'New MCP server found in this project: <name>', the marker ❯ on 'Continue without using this MCP server', then
    'enter to confirm · esc to reject' and nothing after. A narrow pane wraps the rows, so they are read joined. Claude
    asks about two or more servers with a checklist that has every server ticked: never matched, nor any other dialog.
    Read live from Claude Code 2.1.352 on 17 Dec 2026: tests/fixtures/claude-2.1.352."""
    rows = [row for row in (' '.join(ESCAPE.sub('', row).split()) for row in screen.splitlines()) if row]
    marks = [i for i, row in enumerate(rows) if row.startswith('❯')]
    if not marks:
        return False
    return bool(MCP_END.fullmatch(' '.join(rows[marks[-1]:])[1:].strip())) and bool(MCP_ONE.search(' '.join(rows[:marks[-1]])))
