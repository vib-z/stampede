"""new's first step: when a newer release is out, a note on stderr says so and what is new in it. The job starts all the same."""
import importlib.util, sys

from . import base as base_, out as out_

SCRIPT = base_.SCRIPTS.parents[2] / 'scripts/stampede_update.py'  # standalone, so it is loaded by path, as update runs it


def before_new():
    """Print the note once per release, before new makes anything: never a prompt, never an exit code, never an update.
    With --json the note lands under notes, and the object gets the update fact."""
    if not SCRIPT.exists():
        return
    spec = importlib.util.spec_from_file_location('stampede_update', SCRIPT)
    su = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(su)
    found = su.behind()
    if not found or su.noted() == found[1]:
        return
    mine, tag = found
    latest, (notes, url), how = tag.lstrip('v'), su.release_notes(tag), su.how()
    what = [f'What is new in {latest}:', *('  ' + line for line in notes), '  ' + url] if notes else []
    print('\n'.join([su.warning(mine, tag), *what, f'The job starts on {mine} all the same.']), file=sys.stderr, flush=True)
    out_.fact(update={'latest': latest, 'current': mine, 'command': how, 'notes': notes, 'url': url})
    su.note(tag)
