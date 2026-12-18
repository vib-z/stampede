"""What stampede knows of each agent CLI that can lead a job: one row per CLI, read by every backend. No other module
names a kind to decide what a lead may do. A name with no row leads on the fallback row: its program is its name, its
flags are the user's own (lead.<kind>.args), it takes no first prompt and has no reader. Whether a lead tells its status
is never kept here: Rex and Herdr Core show what its pane reports, and stampede reads that live. A new CLI is one row,
a prompt reader and its fixtures (CONTRIBUTING.md)."""
import shutil
from dataclasses import dataclass
from typing import Callable, Optional

from . import tui as tui_


@dataclass(frozen=True)
class Lead:
    program: str                      # its executable on PATH
    auto: tuple = ()                  # the flags of the mode an agent of a job runs in: it asks only for risky actions
    model: Optional[str] = None       # its model flag; None: stampede has none, and lead.<kind>.args carries the user's
    effort: Optional[str] = None      # its effort flag, likewise
    first: Optional[tuple] = None     # the words before a first prompt given at start, () for a bare argument; None: typed in
    setup: Optional[Callable] = None  # (job, agent) -> (flags, {name: value}): hooks that print its status, for this run alone
    empty: Optional[Callable] = None  # (a screen read with its styles) -> True when its prompt holds no draft; None: no reader
    leave: tuple = ()                 # the keys that ask it to leave; none: stampede ends its pane or terminal
    skill: bool = False               # install.sh links the herdr-fleet skill for it; else its brief names the playbook by path


# Each row's facts were read from that CLI's own --help unless its line says it was seen live (references/clis.md).
ROWS = {
    'claude': Lead('claude', ('--permission-mode', 'auto'), '--model', '--effort', (), empty=tui_.claude_prompt_empty,
                   leave=('/', 'e', 'x', 'i', 't', 'enter'), skill=True),
    # Codex takes its effort as a config value, which agents.kind_args writes: the flag here only says it takes one
    'codex': Lead('codex', ('--approve-for-me',), '-m', '-c', (), empty=tui_.composer_empty,
                  leave=('/', 'q', 'u', 'i', 't', 'enter'), skill=True),
    'cursor': Lead('cursor-agent', ('--auto-review',), '--model'),
    'hermes': Lead('hermes', (), '-m', '--reasoning'),
    'kimi': Lead('kimi', ('-y',), '-m'),  # Kimi's -y asks only for risky actions; its never-ask --auto is not an approved flag
    'gemini': Lead('gemini', ('--approval-mode', 'auto_edit'), '-m'),
    'grok': Lead('grok', ('--permission-mode', 'auto'), '-m', '--reasoning-effort'),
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


def command(job, agent, kind, args, pointer):
    """(argv, typed) for an agent started as the program of its own pane or terminal: its CLI, its flags (args), its
    status hooks for this run, then its first prompt where its CLI takes one at start. typed: it takes none, so the
    caller types the pointer in once the agent is idle."""
    row = get(kind)
    flags, env = row.setup(job, agent) if row.setup else ((), {})
    argv = (['/usr/bin/env', *(f'{name}={value}' for name, value in env.items())] if env else []) + [program(kind), *args, *flags]
    return (argv, True) if row.first is None else (argv + [*row.first, pointer], False)
