"""What stampede knows of each agent CLI that can lead a job: one row per CLI, read by every backend. No other module
names a kind to decide what a lead may do. A name with no row leads on the fallback row: its program is its name, its
flags are the user's own (lead.<kind>.args), it takes no first prompt and has no reader. Whether a lead tells its status
is never kept here: Rex and Herdr Core show what its pane reports, and stampede reads that live (Gemini reports only
with the gemini-status extension its owner turns on, references/clis.md). A new CLI is one row, a prompt reader and its
fixtures (CONTRIBUTING.md)."""
import re, shutil
from dataclasses import dataclass
from typing import Callable, Optional

from . import send as send_, tui as tui_


@dataclass(frozen=True)
class Lead:
    program: str                      # its executable on PATH
    auto: tuple = ()                  # the flags of the mode an agent of a job runs in: it asks only for risky actions
    model: Optional[str] = None       # its model flag; None: stampede has none, and lead.<kind>.args carries the user's
    effort: Optional[str] = None      # its effort flag, likewise
    first: Optional[tuple] = None     # the words before a first prompt given at start, () for a bare argument; None: typed in
    empty: Optional[Callable] = None  # (a screen read with its styles) -> True when its prompt holds no draft; None: no reader.
    #                                   A reader may answer None for a screen that shows no prompt of its CLI (False: it holds text)
    leave: tuple = ()                 # the keys that ask it to leave; none: stampede ends its pane or terminal
    skill: bool = False               # install.sh links the herdr-fleet skill for it; else its brief names the playbook by path


def styled(row, code):
    """[(character, on)] for one row of a screen read with its styles: each printed character, and whether the text
    style SGR code (3 italic, 7 inverse) was on for it. send.cells does the same for dim."""
    out, on, at = [], False, 0
    for found in tui_.ESCAPE.finditer(row):
        out += [(char, on) for char in row[at:found.start()] if char != '\r']
        at = found.end()
        if found.group(2) == 'm' and '?' not in found.group(1):
            codes, i = [int(c) if c else 0 for c in found.group(1).replace(':', ';').split(';')], 0
            while i < len(codes):
                if codes[i] in (38, 48, 58):  # a colour, then 5;n or 2;r;g;b
                    i += 3 if codes[i + 1:i + 2] == [5] else 5
                    continue
                on = True if codes[i] == code else False if codes[i] in (0, code + 20) else on
                i += 1
    return out + [(char, on) for char in row[at:] if char != '\r']


def plain(screen):
    """The screen's rows as plain text, without trailing spaces."""
    return [''.join(char for char, _ in send_.cells(row)).rstrip() for row in screen.splitlines()]


def hermes_prompt_empty(screen):
    """True when a Hermes screen's prompt holds no draft: its last prompt line ('❯ ' in column 0) shows Hermes's italic
    placeholder after the marker and nothing else, and the next row is the rule under the prompt or, in a narrow pane,
    its status row (' ☤ <model> ...'). An empty prompt always shows the placeholder (seen fresh, after typed text was
    deleted or cleared with ctrl+u, and 40 columns wide). Typed or pasted text is never italic, so a draft line,
    a bare '❯ ' included, is a draft. While it works the prompt line reads '☤ ❯ type to redirect...', and at its question card
    '? ❯ ': neither is in column 0, so both read as a draft. A plain-text read cannot tell the placeholder from a draft:
    a draft. Read live from Hermes 1.0.6 in Rex panes 80 and 40 columns wide on 18 Dec 2026 (tests/fixtures/hermes-1.0.6)."""
    rows = plain(screen)
    prompts = [i for i, row in enumerate(rows) if re.match('❯( |$)', row)]
    if not prompts or prompts[-1] + 1 >= len(rows) or not rows[prompts[-1] + 1].lstrip().startswith(('─', '☤')):
        return False
    shown = [(char, on) for char, on in styled(screen.splitlines()[prompts[-1]], 3)[1:] if char.strip()]
    return bool(shown) and '\x1b[' in screen and all(on for _, on in shown)


def boxed_prompt_empty(marker):
    """A reader for a CLI whose prompt is the first line in a rounded box: the box's upper border ('╭') on the row
    above, '│ <marker> ' then the draft and the right border '│', and the lower border ('╰') on the next row. Its prompt
    is empty when nothing but spaces sits between the marker and the border, with both borders next to it: a draft's
    lines sit in the box between them, so a draft line that reads as a bare marker has a draft line above it. A cursor
    drawn as an inverse space is a space. Any other screen is a draft. Still fooled: a box of the same shape drawn
    elsewhere on the screen, below the composer, that holds only the marker."""
    def empty(screen):
        rows = plain(screen)
        prompts = [i for i, row in enumerate(rows) if re.match(rf' *│ {re.escape(marker)}( |$)', row)]
        if not prompts or not 0 < prompts[-1] < len(rows) - 1 or not rows[prompts[-1] - 1].lstrip().startswith('╭') \
                or not rows[prompts[-1] + 1].lstrip().startswith('╰'):
            return False
        inside = rows[prompts[-1]].split(marker, 1)[1]
        return inside.strip() in ('', '│') and inside.rstrip().endswith('│')
    return empty


# Grok 2.0.21, read live in Rex panes 80 and 40 columns wide on 18 Dec 2026, signed out (tests/fixtures/grok-2.0.21):
# '│ ❯ ' and spaces to the border, no placeholder. Signed in it may show one: then it reads as a draft until seen.
grok_prompt_empty = boxed_prompt_empty('❯')
# Kimi 2.10.1, read live in Rex panes 80 and 40 columns wide on 18 Dec 2026 (tests/fixtures/kimi-2.10.1): '│ > ', its
# cursor as an inverse space (not drawn while it works), then spaces to the border; no placeholder.
kimi_prompt_empty = boxed_prompt_empty('>')
GEMINI_PLACEHOLDER = 'Type your message or @path/to/file'


def gemini_prompt_empty(screen):
    """True when a Gemini screen's prompt holds no draft, False when it holds one, None when the screen shows no prompt.
    Its prompt is the last band on the screen (▄ above, ▀ below) and holds the cursor, an inverse cell; Gemini's echo of
    a sent line is a band too, with no cursor, so a screen whose last band has none (its permission dialog, its sign-in,
    a plain-text read) shows no prompt. An empty prompt is one row: ' > ', the cursor as an inverse space right after
    the marker, then only Gemini's placeholder. Typed text sits before the cursor, and a draft's next lines sit in the
    band under the prompt line. Read live from Gemini CLI 0.74.1 in Rex panes 80 and 40 columns wide on 18 Dec 2026,
    signed out and run against a local stand-in for the Gemini API (its turns and its permission dialog came from it:
    tests/fixtures/gemini-0.74.1)."""
    rows, raw = plain(screen), screen.splitlines()
    tops = [i for i, row in enumerate(rows) if row.startswith('▄')]
    end = next((i for i in range(tops[-1] + 1, len(rows)) if rows[i].startswith('▀')), None) if tops else None
    band = [styled(row, 7) for row in raw[tops[-1] + 1:end]] if end else []
    if not any(on for row in band for _, on in row):
        return None
    if len(band) > 1 or not re.match(' ?> ', rows[tops[-1] + 1]):
        return False
    at = ''.join(char for char, _ in band[0]).index('> ') + 2
    return band[0][at:at + 1] == [(' ', True)] and ''.join(char for char, _ in band[0][at + 1:]).strip() in ('', GEMINI_PLACEHOLDER)


# Each row's first prompt, reader and leave keys were seen live in Rex panes (references/clis.md); Cursor's row is from its --help.
ROWS = {
    'claude': Lead('claude', ('--permission-mode', 'auto'), '--model', '--effort', (), empty=tui_.claude_prompt_empty,
                   leave=('/', 'e', 'x', 'i', 't', 'enter'), skill=True),
    # Codex takes its effort as a config value, which agents.kind_args writes: the flag here only says it takes one
    'codex': Lead('codex', ('--approve-for-me',), '-m', '-c', (), empty=tui_.composer_empty,
                  leave=('/', 'q', 'u', 'i', 't', 'enter'), skill=True),
    'cursor': Lead('cursor-agent', ('--auto-review',), '--model'),
    'hermes': Lead('hermes', (), '-m', '--reasoning', ('chat', '-q'), empty=hermes_prompt_empty,
                   leave=('/', 'e', 'x', 'i', 't', 'enter')),
    # Kimi's -y asks only for risky actions; its never-ask --auto is not an approved flag. Its -p prompt exits after it.
    'kimi': Lead('kimi', ('-y',), '-m', empty=kimi_prompt_empty, leave=('/', 'e', 'x', 'i', 't', 'enter')),
    'gemini': Lead('gemini', ('--approval-mode', 'auto_edit'), '-m', first=('-i',), empty=gemini_prompt_empty,
                   leave=('/', 'q', 'u', 'i', 't', 'enter')),
    'grok': Lead('grok', ('--permission-mode', 'auto'), '-m', '--reasoning-effort', (), empty=grok_prompt_empty,
                 leave=('/', 'q', 'u', 'i', 't', 'enter')),
}


def get(kind):
    """A CLI's row, or the fallback row for a name stampede has none for."""
    return ROWS.get(kind) or Lead(kind)


def program(kind):
    """The CLI's absolute path: a pane or a Core terminal runs it with its own environment, not the caller's PATH."""
    name = get(kind).program
    path = shutil.which(name)
    if not path:
        raise ValueError(name + ' is not on PATH')
    return path


def command(kind, args, pointer):
    """(argv, typed) for an agent started as the program of its own pane or terminal: its CLI, its flags (args), then
    its first prompt where its CLI takes one at start. typed: it takes none, so the caller types the pointer in once the
    agent is idle."""
    row = get(kind)
    argv = [program(kind), *args]
    return (argv, True) if row.first is None else (argv + [*row.first, pointer], False)
