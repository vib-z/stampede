"""A clean room: a worker started in an empty folder outside every repo, with only its brief (start --clean-room).
The folder rules, the brief copy and the job's record of which agent is in which room. Imports base and job only."""
import json
from pathlib import Path

from . import base as base_, job as job_

INSTRUCTIONS = ('CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md', 'AGENTS.override.md')  # what a CLI reads from a folder above
KINDS = ('claude', 'codex')
BRIEF, REPORT, QUESTIONS = 'BRIEF.md', 'REPORT.md', 'QUESTIONS.md'  # a room's own files: nothing it is told names the job folder


def refusal(job, folder, brief_text):
    """Why folder cannot be a clean room for this brief, as one line; None when it can.
    Refused: inside a git work tree; inside the job folder or the job's repo; one of INSTRUCTIONS in it or in any folder
    above it; not empty, unless its BRIEF.md is this brief (the same room, started again); a brief that names a path
    inside the job's repo or the job folder, absolute or from ~."""
    raise NotImplementedError


def prepare(job, agent, folder, brief):
    """Make the room and record it: refusal() first (ValueError with its line), then the folder, the brief copied in as
    BRIEF.md, and agent -> folder in <job>/rooms.json. Returns (the folder, its BRIEF.md), both absolute."""
    raise NotImplementedError


def of(job, agent):
    """The room this agent of the job was started in, or None."""
    raise NotImplementedError


def add_dir(job, agent):
    """The flags that give an agent the job folder: none for an agent in a room, else ['--add-dir', <job>]."""
    raise NotImplementedError
