"""stampede update: the daily check for a newer release, and the update of a git checkout. Python 3 stdlib only.
  stampede update --check   one line: a newer release (exit 1), or this is the latest (exit 0); nothing when unknown or off
  stampede update           fast-forward a clean checkout on main, then rerun install.sh; never overwrites a local file.
                            A Herdr plugin install names herdr plugin update instead"""
import json, os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY = 24 * 3600
DEADLINE = 3  # seconds for the whole fetch: DNS, connect and the reply
X_Y_Z = re.compile(r'v?(\d+)\.(\d+)\.(\d+)')


def parse(version):
    """'v0.10.0' -> (0, 10, 0), so versions compare as numbers; None when it is not X.Y.Z."""
    m = X_Y_Z.fullmatch(str(version).strip())
    return tuple(map(int, m.groups())) if m else None


def fetch(url, got):
    """Append the reply's (tag_name, body, html_url) to got. Runs in a thread, so a slow server cannot outlast DEADLINE."""
    try:
        with urllib.request.urlopen(url, timeout=2) as reply:
            release = json.loads(reply.read(262144))  # a release reply is a few KB, its notes included
            got.append((str(release['tag_name']), str(release.get('body') or ''), str(release.get('html_url') or '')))
    except Exception:
        pass


def cached(name):
    """A file in stampede's cache folder, $XDG_CACHE_HOME/stampede."""
    return Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'stampede' / name


def latest():
    """The latest release's tag, cached for 24 h under $XDG_CACHE_HOME/stampede; '' when offline, limited or malformed.
    Its notes go beside it, in latest-release-notes, for new to show what is new."""
    cache = cached('latest-release')
    try:
        if 0 <= time.time() - cache.stat().st_mtime < DAY:
            return cache.read_text().strip()
    except OSError:
        pass
    got = []
    url = os.environ.get('STAMPEDE_UPDATE_URL') or 'https://api.github.com/repos/vib-z/stampede/releases/latest'
    worker = threading.Thread(target=fetch, args=(url, got), daemon=True)
    worker.start()
    worker.join(DEADLINE)  # past it the daemon thread is abandoned and the check counts as failed
    tag, body, url = got[0] if got else ('', '', '')
    try:  # a failure is cached too, so an offline machine waits a day, not 3 s on every command
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(tag + '\n')
        if tag:
            cached('latest-release-notes').write_text(json.dumps({'tag': tag, 'body': body, 'url': url}))
    except OSError:
        pass
    return tag


def release_notes(tag):
    """(lines, url): what is new in tag, as its release notes say, for a terminal: at most 15 non-blank lines, each cut to
    200 characters, markdown as it is, control characters as spaces. ([], '') when there are none, or the cached notes
    are another release's."""
    try:
        notes = json.loads(cached('latest-release-notes').read_text())
        if notes['tag'] != tag:
            return [], ''
        lines = [re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', line).rstrip()[:200] for line in str(notes['body']).splitlines() if line.strip()][:15]
        return lines, str(notes['url']) if lines else ''
    except Exception:
        return [], ''


def noted():
    """The release new last printed its note for; '' when none."""
    try:
        return cached('noted-release').read_text().strip()
    except OSError:
        return ''


def note(tag):
    """Remember that new printed tag's note, so it prints once per release. A failure only means it prints again."""
    try:
        cached('noted-release').parent.mkdir(parents=True, exist_ok=True)
        cached('noted-release').write_text(tag + '\n')
    except OSError:
        pass


def how():
    """The command that updates this install."""
    return 'herdr plugin update stampede --yes' if plugin_install() else 'stampede update'


def warning(mine, tag):
    """The one line that says a newer release is out, and the command that updates."""
    return f'stampede {tag.lstrip("v")} is out, this is {mine}: run {how()}'


def behind():
    """(this version, the newer release's tag) when a newer release is out; None when not, off or unknown."""
    try:
        if os.environ.get('STAMPEDE_NO_UPDATE_CHECK', '0') not in ('', '0'):
            return None
        mine, tag = (ROOT / 'VERSION').read_text().strip(), latest()
        return (mine, tag) if parse(mine) and parse(tag) and parse(tag) > parse(mine) else None
    except Exception:
        return None


def check():
    """(1, the warning) when a newer release is out, (0, an ok line) when not, (0, '') when off or unknown."""
    try:
        if os.environ.get('STAMPEDE_NO_UPDATE_CHECK', '0') not in ('', '0'):
            return 0, ''
        mine, tag = (ROOT / 'VERSION').read_text().strip(), latest()
        if not (parse(mine) and parse(tag)):
            return 0, ''
        if parse(tag) > parse(mine):
            return 1, warning(mine, tag)
        return 0, f'stampede {mine}, the latest release is {tag.lstrip("v")}'
    except Exception:
        return 0, ''


MANAGED = re.compile(r'/plugins/github-installations/stampede-[^/]+/\d+-\d+/checkout\Z')  # one Herdr plugin checkout


def plugin_install():
    """Herdr's managed checkout keeps .git on a detached HEAD, so its path says it, not .git; a copy without .git too."""
    return bool(MANAGED.search(ROOT.as_posix())) or not (ROOT / '.git').exists()


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def in_the_way(path):
    """Something already on disk where an incoming file goes, or a file where it needs a folder. After a clean
    git status that can only be an ignored file, and a fast-forward would overwrite it."""
    rel = Path(path)
    return os.path.lexists(ROOT / rel) or any(
        os.path.lexists(ROOT / d) and not (ROOT / d).is_dir() for d in list(rel.parents)[:-1])


def update():
    if plugin_install():
        print(f'{ROOT} is a Herdr plugin install: run herdr plugin update stampede --yes')
        return 1
    branch = git('symbolic-ref', '-q', '--short', 'HEAD')
    if branch != 'main':
        print(f'refused: {ROOT} is on {branch or "a detached HEAD"}, not main: git switch main, then rerun', file=sys.stderr)
        return 1
    if git('status', '--porcelain'):
        print(f'refused: {ROOT} has local changes or untracked files: commit, stash or move them, then rerun', file=sys.stderr)
        return 1
    if subprocess.run(['git', '-C', str(ROOT), 'fetch']).returncode:
        print('refused: git fetch failed (above); your files are as they were', file=sys.stderr)
        return 1
    added = subprocess.run(['git', '-C', str(ROOT), 'diff', '-z', '--name-only', '--no-renames', '--diff-filter=A',
                            'HEAD', '@{u}'], capture_output=True).stdout  # raw bytes: a path may start or end with a space
    clash = [p for p in map(os.fsdecode, added.split(b'\0')) if p and in_the_way(p)]
    if clash:
        print(f'refused: the update adds {", ".join(clash)}, already in {ROOT} (ignored by git, so it would be '
              'overwritten): move it away, then rerun', file=sys.stderr)
        return 1
    before = (ROOT / 'VERSION').read_text().strip()
    if subprocess.run(['git', '-C', str(ROOT), 'merge', '--ff-only', '@{u}']).returncode:
        print('refused: git merge --ff-only failed (above); your files are as they were', file=sys.stderr)
        return 1
    if subprocess.run(['bash', str(ROOT / 'install.sh')]).returncode:
        return 1
    after = (ROOT / 'VERSION').read_text().strip()
    print('stampede ' + (after if after == before else f'{before} -> {after}'))
    return 0


HELP = '''usage: stampede update [--check]

Update this checkout to the latest release: fast-forward a clean checkout on main, then run install.sh again to link
new skills and their aliases. It never overwrites a local file; a Herdr plugin install names herdr plugin update instead.

options:
  -h, --help  show this help message and exit
  --check     one line: a newer release is out (exit 1), or this is the latest (exit 0); nothing when offline or
              with STAMPEDE_NO_UPDATE_CHECK=1

examples:
  stampede update --check
  stampede update'''


def main(argv):
    if argv in (['-h'], ['--help']):
        print(HELP)
        return 0
    if argv == ['--check']:
        code, text = check()
        if text:
            print(text)
        return code
    if argv:
        print('usage: stampede update [--check] (stampede update --help says more)', file=sys.stderr)
        return 2
    return update()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
