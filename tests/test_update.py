"""The update check, new's note and stampede update, with a local reply file or fake server and scratch git
repos; no network."""
import http.server, json, os, re, select, shutil, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tests'))
import stampede_update as su
from test_fleet_job import fake_herdr  # noqa: E402

VERSION = (ROOT / 'VERSION').read_text().strip()
GIT_ENV = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t',
           'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}


class RateLimited(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(403)
        self.end_headers()
        self.wfile.write(b'{"message": "API rate limit exceeded"}')

    def log_message(self, *args):
        pass


class Trickle(RateLimited):
    """A 200 reply that never ends: one byte every 0.4 s, so no single socket wait times out."""

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        try:
            for _ in range(100):
                self.wfile.write(b' ')
                self.wfile.flush()
                time.sleep(0.4)
        except OSError:
            pass  # the check gave up and closed the socket


class Check(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.reply = self.dir / 'reply.json'
        self.cache = self.dir / 'cache/stampede/latest-release'
        self.env = {**os.environ, 'XDG_CACHE_HOME': str(self.dir / 'cache'), 'STAMPEDE_UPDATE_URL': self.reply.as_uri()}
        self.env.pop('STAMPEDE_NO_UPDATE_CHECK', None)

    def release(self, tag):
        self.reply.write_text('{"tag_name": "%s", "name": "stampede"}' % tag)

    def serve(self, handler):
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f'http://127.0.0.1:{server.server_port}/'

    def run_stampede(self, *args, **env):
        return subprocess.run([str(ROOT / 'scripts/stampede'), *args], env={**self.env, **env},
                              capture_output=True, text=True, timeout=30)

    def test_versions_compare_as_numbers(self):
        self.assertGreater(su.parse('0.10.0'), su.parse('v0.9.0'))
        self.assertEqual(su.parse('v1.2.3'), (1, 2, 3))
        for bad in ('1.2', 'nightly', 'v1.2.3-rc1', ''):
            self.assertIsNone(su.parse(bad), bad)

    def test_behind_warns_on_stderr_and_the_version_stays_first(self):
        self.release('v99.0.0')
        out = self.run_stampede('--version')
        self.assertEqual((out.returncode, out.stdout), (0, VERSION + '\n'))
        self.assertEqual(out.stderr, f'stampede 99.0.0 is out, this is {VERSION}: run stampede update\n')
        out = self.run_stampede('update', '--check')
        self.assertEqual((out.returncode, out.stdout), (1, f'stampede 99.0.0 is out, this is {VERSION}: run stampede update\n'))

    def test_the_same_or_an_older_release_is_not_behind(self):
        for tag in ('v' + VERSION, '0.0.1'):
            self.cache.unlink(missing_ok=True)
            self.release(tag)
            out = self.run_stampede('--version')
            self.assertEqual((out.returncode, out.stdout, out.stderr), (0, VERSION + '\n', ''), tag)
            out = self.run_stampede('update', '--check')
            self.assertEqual(out.returncode, 0, tag)
            self.assertIn('the latest release is ' + tag.lstrip('v'), out.stdout)

    def test_offline_rate_limited_or_malformed_is_silent(self):
        cases = {'offline': (self.dir / 'missing.json').as_uri(), 'rate limited': self.serve(RateLimited)}
        for name, body in (('not json', 'Bad gateway'), ('no tag', '{"message": "Not Found"}'), ('a list', '[]'),
                           ('not X.Y.Z', '{"tag_name": "nightly"}')):
            (self.dir / name).write_text(body)
            cases[name] = (self.dir / name).as_uri()
        for name, url in cases.items():
            self.cache.unlink(missing_ok=True)
            for args, code in ((['--version'], 0), (['update', '--check'], 0)):
                out = self.run_stampede(*args, STAMPEDE_UPDATE_URL=url)
                self.assertEqual((out.returncode, out.stderr), (code, ''), (name, args))
                self.assertEqual(out.stdout, VERSION + '\n' if args == ['--version'] else '', (name, args))
            self.assertTrue(self.cache.exists(), name)  # the failure is cached too: no retry for a day

    def test_a_server_that_trickles_bytes_cannot_block(self):
        url = self.serve(Trickle)
        for args, stdout in ((['update', '--check'], ''), (['--version'], VERSION + '\n')):
            self.cache.unlink(missing_ok=True)
            start = time.monotonic()
            out = self.run_stampede(*args, STAMPEDE_UPDATE_URL=url)
            self.assertLess(time.monotonic() - start, 5, args)
            self.assertEqual((out.returncode, out.stdout, out.stderr), (0, stdout, ''), args)
            self.assertTrue(self.cache.exists(), args)  # a miss is cached like any failure

    def test_the_cache_answers_for_24_hours(self):
        self.release('v99.0.0')
        self.assertEqual(self.run_stampede('update', '--check').returncode, 1)
        self.release('v' + VERSION)  # a newer reply is not read while the cache is fresh
        self.assertEqual(self.run_stampede('update', '--check').returncode, 1)
        day_ago = time.time() - 24 * 3600 - 60
        os.utime(self.cache, (day_ago, day_ago))
        self.assertEqual(self.run_stampede('update', '--check').returncode, 0)
        self.assertEqual(self.cache.read_text().strip(), 'v' + VERSION)

    def test_the_opt_out_checks_nothing(self):
        self.release('v99.0.0')
        for args in (['--version'], ['update', '--check']):
            out = self.run_stampede(*args, STAMPEDE_NO_UPDATE_CHECK='1')
            self.assertEqual((out.returncode, out.stderr), (0, ''))
            self.assertNotIn('99.0.0', out.stdout)
        self.assertFalse(self.cache.exists())

    def test_herdr_doctor_warns_never_a_problem(self):
        home = self.dir / 'home'
        (home / '.local/bin').mkdir(parents=True)
        (home / '.local/bin/stampede').symlink_to(ROOT / 'scripts/stampede')
        (home / '.local/bin/herdr').write_text('#!/bin/bash\necho {}\n')  # never the real Herdr
        (home / '.local/bin/herdr').chmod(0o755)
        self.release('v99.0.0')
        out = subprocess.run([str(ROOT / 'skills/grokbot-stampede/scripts/herdr-doctor')], capture_output=True, text=True,
                             timeout=60, env={**self.env, 'HOME': str(home), 'FLEET_TRUST_ROOT': str(home)})
        self.assertIn(f'warn stampede 99.0.0 is out, this is {VERSION}: run stampede update\n', out.stdout)
        self.assertNotIn('PROBLEM stampede', out.stdout)


NOTES = '## Added\n\n- Any agent can lead a job\n- new says when a newer release is out\n'
URL = 'https://github.com/vib-z/stampede/releases/tag/v99.0.0'
NOTE = f"""stampede 99.0.0 is out, this is {VERSION}: run stampede update
What is new in 99.0.0:
  ## Added
  - Any agent can lead a job
  - new says when a newer release is out
  {URL}
The job starts on {VERSION} all the same.
"""


def copy_tree(to):
    """The files stampede runs from, without .git: a stand-in for a plugin install."""
    for part in ('scripts', 'skills'):
        shutil.copytree(ROOT / part, to / part, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy(ROOT / 'VERSION', to / 'VERSION')
    return to


class BeforeNew(unittest.TestCase):
    """new prints a note on stderr when a newer release is out, once per release, and starts the job all the same."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.reply, self.cache = self.home / 'reply.json', self.home / 'cache/stampede'
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(('HERDR_', 'FLEET_', 'STAMPEDE_', 'HC_', 'XDG_'))}
        self.env.update(HOME=str(self.home), HC_SOCKET=str(self.home / 'no-core.sock'), XDG_CACHE_HOME=str(self.home / 'cache'),
                        FLEET_JOBS_ROOT=str(self.home / 'jobs-root'), STAMPEDE_UPDATE_URL=self.reply.as_uri())
        repo = self.home / 'repo'
        repo.mkdir()
        (self.home / 'ask.md').write_text('Fix the login bug\n')
        self.env['HERDR'], _ = fake_herdr(repo)

    def release(self, tag, body=NOTES):
        (self.cache / 'latest-release').unlink(missing_ok=True)  # as if a day went by
        self.reply.write_text(json.dumps({'tag_name': tag, 'body': body, 'html_url': URL.replace('v99.0.0', tag)}))

    def new(self, *flags, root=ROOT, **env):
        return subprocess.run([str(root / 'scripts/stampede'), 'new', '--file', str(self.home / 'ask.md'), '--workspace', 'w9', *flags],
                              capture_output=True, text=True, env={**self.env, **env}, cwd=self.home, timeout=60)

    def jobs(self):
        folder = self.home / 'jobs-root/jobs'
        return sorted(folder.iterdir()) if folder.exists() else []

    def test_a_newer_release_prints_a_note_on_stderr_and_the_job_starts_all_the_same(self):
        self.release('v99.0.0')
        quiet = self.new(STAMPEDE_NO_UPDATE_CHECK='1')
        out = self.new()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stderr.startswith(NOTE), out.stderr)
        same = lambda text: re.sub(r'fix-login-bug(-\d+)?', 'X', text)
        self.assertEqual(same(out.stdout), same(quiet.stdout))
        self.assertEqual(len(self.jobs()), 2)
        self.assertEqual((self.cache / 'noted-release').read_text().strip(), 'v99.0.0')

    def test_json_carries_the_update_fact(self):
        self.release('v99.0.0')
        out = self.new('--json')
        self.assertEqual(out.returncode, 0, out.stderr)
        obj = json.loads(out.stdout)
        self.assertEqual((obj['ok'], obj['command']), (True, 'new'))
        self.assertEqual(obj['update'], {'latest': '99.0.0', 'current': VERSION, 'command': 'stampede update',
                                         'notes': ['## Added', '- Any agent can lead a job', '- new says when a newer release is out'],
                                         'url': URL})
        self.assertEqual(len(self.jobs()), 1)
        self.assertNotIn('update', json.loads(self.new('--json').stdout), 'once per release')

    def test_the_note_is_printed_once_per_release(self):
        self.release('v99.0.0')
        self.assertIn('is out', self.new().stderr)
        out = self.new()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn('is out', out.stderr)
        self.release('v100.0.0')
        out = self.new()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stderr.startswith(f'stampede 100.0.0 is out, this is {VERSION}: run stampede update\n'), out.stderr)
        self.assertEqual(len(self.jobs()), 3)

    def test_when_it_cannot_know_or_is_off_nothing_is_printed(self):
        cases = (('the latest', 'v' + VERSION, {}), ('ahead of the latest', '0.0.1', {}), ('not X.Y.Z', 'nightly', {}),
                 ('offline', 'v99.0.0', {'STAMPEDE_UPDATE_URL': (self.home / 'missing.json').as_uri()}),
                 ('opted out', 'v99.0.0', {'STAMPEDE_NO_UPDATE_CHECK': '1'}))
        for n, (name, tag, env) in enumerate(cases, 1):
            with self.subTest(name):
                self.release(tag)
                out = self.new(**env)
                self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                for said in ('is out', '99.0.0', 'What is new'):
                    self.assertNotIn(said, out.stdout + out.stderr)
                self.assertEqual(len(self.jobs()), n)
                self.assertFalse((self.cache / 'noted-release').exists())

    def test_a_plugin_install_names_herdr_plugin_update(self):
        plugin = copy_tree(self.home / 'plugin')
        self.release('v99.0.0')
        out = self.new(root=plugin)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stderr.startswith(f'stampede 99.0.0 is out, this is {VERSION}: run herdr plugin update stampede --yes\n'),
                        out.stderr)

    def test_the_notes_are_cut_to_15_short_lines_and_kept_for_their_tag(self):
        body = '\n\n'.join(f'- change {i}' for i in range(30)) + '\n' + 'x' * 500
        self.release('v99.0.0', body)
        with mock.patch.dict(os.environ, {'XDG_CACHE_HOME': str(self.home / 'cache'), 'STAMPEDE_UPDATE_URL': self.reply.as_uri()}):
            self.assertEqual(su.latest(), 'v99.0.0')
            self.assertEqual(su.release_notes('v99.0.0'), (['- change %d' % i for i in range(15)], URL))
            self.assertEqual(su.release_notes('v98.0.0'), ([], ''))
            self.release('v99.0.0', 'y' * 500)
            su.latest()
            (line,), _ = su.release_notes('v99.0.0')
            self.assertLessEqual(len(line), 200)
            self.release('v99.0.0', 'clear\x1b[2J the screen')
            su.latest()
            self.assertEqual(su.release_notes('v99.0.0')[0], ['clear [2J the screen'], 'no escape reaches the terminal')

    def test_at_a_terminal_stdin_is_never_read(self):
        """stdin a pty that never gets a line: a prompt would wait there until the timeout."""
        self.release('v99.0.0')
        master, slave = os.openpty()
        argv = [str(ROOT / 'scripts/stampede'), 'new', '--file', str(self.home / 'ask.md'), '--workspace', 'w9']
        proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave, env=self.env, cwd=self.home)
        os.close(slave)
        shown, end = b'', time.monotonic() + 30
        while time.monotonic() < end and select.select([master], [], [], end - time.monotonic())[0]:
            try:
                chunk = os.read(master, 4096)
            except OSError:  # every end of the pty is closed: the command is done
                break
            if not chunk:
                break
            shown += chunk
        os.close(master)
        code = proc.wait(10)
        shown = shown.decode(errors='replace').replace('\r\n', '\n')
        self.assertEqual(code, 0, shown)
        self.assertIn(NOTE, shown)
        self.assertEqual(len(self.jobs()), 1)


class Update(unittest.TestCase):
    """stampede update in scratch checkouts of a scratch origin: refusals keep every local change."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        origin = self.dir / 'origin'
        (origin / 'scripts').mkdir(parents=True)
        shutil.copy(ROOT / 'scripts/stampede_update.py', origin / 'scripts')
        (origin / 'VERSION').write_text('0.1.0\n')
        (origin / 'install.sh').write_text('touch "$(dirname "$0")/installed"\n')
        (origin / '.gitignore').write_text('installed\n__pycache__/\nlocal-settings.txt\nlocal\n local-settings.txt\n')
        self.git(origin, 'init', '-q', '-b', 'main')
        self.git(origin, 'add', '.')
        self.git(origin, 'commit', '-qm', 'one')
        self.origin, self.clone = origin, self.dir / 'clone'
        self.git(self.dir, 'clone', '-q', str(origin), str(self.clone))
        (origin / 'VERSION').write_text('0.2.0\n')
        self.git(origin, 'commit', '-qam', 'two')

    def git(self, where, *args):
        subprocess.run(['git', '-C', str(where), *args], env={**os.environ, **GIT_ENV}, check=True, capture_output=True)

    def update(self, where, *args, **env):
        return subprocess.run([sys.executable, '-I', str(where / 'scripts/stampede_update.py'), *args],
                              env={**os.environ, **GIT_ENV, **env}, capture_output=True, text=True, timeout=60)

    def test_skill_rename_updates_an_install_from_the_old_layout(self):
        home = self.dir / 'home'
        commands = home / '.local/bin'
        commands.mkdir(parents=True)
        aliases = {'herdr-fleet': 'fleet', 'grokbot-herdr': 'grokbot-stampede'}
        paths = {'herdr-fleet': ('scripts/fleet-job', 'references/gates.md', 'scripts/stampede/base.py'),
                 'grokbot-herdr': ('scripts/herdr-send', 'scripts/herdr-platform', 'references/relay.md')}
        for skill, files in paths.items():
            for name in ('SKILL.md', *files):
                path = self.origin / 'skills' / skill / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('old')
        shutil.copy(ROOT / 'scripts/stampede', self.origin / 'scripts')
        self.git(self.origin, 'add', '.')
        self.git(self.origin, 'commit', '-qm', 'old skill layout')
        self.git(self.clone, 'pull', '--ff-only')
        for app in ('.claude', '.codex'):
            skills = home / app / 'skills'
            skills.mkdir(parents=True)
            for old in aliases:
                (skills / old).symlink_to(self.clone / 'skills' / old)
        for command, target in {'stampede': 'scripts/stampede', 'fleet-job': 'skills/herdr-fleet/scripts/fleet-job',
                                'herdr-send': 'skills/grokbot-herdr/scripts/herdr-send'}.items():
            (commands / command).symlink_to(self.clone / target)

        shutil.rmtree(self.origin / 'skills')
        shutil.copytree(ROOT / 'skills', self.origin / 'skills', symlinks=True, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copy(ROOT / 'install.sh', self.origin)
        self.git(self.origin, 'add', '.')
        self.git(self.origin, 'commit', '-qm', 'rename skills')
        env = dict(os.environ, **GIT_ENV, HOME=str(home), STAMPEDE_NO_UPDATE_CHECK='1')
        for key in ('XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'REX', 'REX_BIN_DIR'):
            env.pop(key, None)
        out = subprocess.run([str(commands / 'stampede'), 'update'], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        for old, new in aliases.items():
            for app in ('.claude', '.codex'):
                for skill in (old, new):
                    entry = home / app / 'skills' / skill / 'SKILL.md'
                    self.assertIn(f'name: {skill}\n', entry.read_text())
            for name in paths[old]:
                self.assertTrue((self.clone / 'skills' / old / name).samefile(self.clone / 'skills' / new / name))
        self.assertEqual(commands.joinpath('herdr-send').resolve(), self.clone / 'skills/grokbot-stampede/scripts/herdr-send')
        for name in ('stampede', 'fleet-job'):
            check = subprocess.run([str(commands / name), '--help'], env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(check.returncode, 0, check.stderr)

    def test_a_clean_main_fast_forwards_and_reinstalls(self):
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('stampede 0.1.0 -> 0.2.0', out.stdout)
        self.assertEqual((self.clone / 'VERSION').read_text(), '0.2.0\n')
        self.assertTrue((self.clone / 'installed').exists())

    def test_a_dirty_tree_or_another_branch_is_refused_and_kept(self):
        (self.clone / 'install.sh').write_text('# my change\n')
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 1)
        self.assertIn('has local changes', out.stderr)
        self.assertEqual((self.clone / 'install.sh').read_text(), '# my change\n')
        self.assertEqual((self.clone / 'VERSION').read_text(), '0.1.0\n')
        self.git(self.clone, 'checkout', '-q', '--', 'install.sh')
        self.git(self.clone, 'switch', '-qc', 'mine')
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 1)
        self.assertIn('is on mine, not main', out.stderr)

    def test_an_untracked_file_is_refused_and_kept(self):
        (self.clone / 'untracked.txt').write_text('my notes\n')
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 1)
        self.assertIn('has local changes or untracked files', out.stderr)
        self.assertEqual((self.clone / 'untracked.txt').read_text(), 'my notes\n')
        self.assertEqual((self.clone / 'VERSION').read_text(), '0.1.0\n')

    def test_an_ignored_file_the_update_would_overwrite_is_refused_and_kept(self):
        for path in ('local-settings.txt', 'local'):  # the same path, and a file where the update needs a folder
            (self.clone / path).write_text('LOCAL WORK TO KEEP\n')
        (self.origin / 'local-settings.txt').write_text('RELEASE DEFAULTS\n')
        (self.origin / 'local').mkdir()
        (self.origin / 'local/defaults.txt').write_text('RELEASE DEFAULTS\n')
        self.git(self.origin, 'add', '-f', 'local-settings.txt', 'local/defaults.txt')
        self.git(self.origin, 'commit', '-qm', 'three')
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('the update adds local-settings.txt, local/defaults.txt', out.stderr)
        for path in ('local-settings.txt', 'local'):
            self.assertEqual((self.clone / path).read_text(), 'LOCAL WORK TO KEEP\n')
        self.assertEqual((self.clone / 'VERSION').read_text(), '0.1.0\n')
        self.assertFalse((self.clone / 'installed').exists())

    def test_an_ignored_file_whose_name_starts_with_a_space_is_kept(self):
        name = ' local-settings.txt'
        (self.clone / name).write_text('LOCAL WORK TO KEEP\n')
        (self.origin / name).write_text('RELEASE DEFAULTS\n')
        self.git(self.origin, 'add', '-f', name)
        self.git(self.origin, 'commit', '-qm', 'three')
        out = self.update(self.clone)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn(f'the update adds {name}, already in', out.stderr)
        self.assertEqual((self.clone / name).read_text(), 'LOCAL WORK TO KEEP\n')

    def test_a_plugin_install_names_herdr_plugin_update(self):
        plain = self.dir / 'plain'
        shutil.copytree(self.origin, plain, ignore=shutil.ignore_patterns('.git'))
        out = self.update(plain)
        self.assertEqual(out.returncode, 1)
        self.assertIn('run herdr plugin update stampede --yes', out.stdout)

    def test_an_ordinary_clone_under_a_folder_named_github_installations_updates(self):
        clone = self.dir / 'my-projects/github-installations/ordinary-clone'
        self.git(self.dir, 'clone', '-q', str(self.origin), str(clone))
        self.git(clone, 'reset', '-q', '--hard', 'HEAD~1')
        out = self.update(clone)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn('stampede 0.1.0 -> 0.2.0', out.stdout)

    def test_a_herdr_managed_checkout_holding_git_names_herdr_plugin_update(self):
        managed = self.dir / 'plugins/github-installations/stampede-x/1-0/checkout'
        self.git(self.dir, 'clone', '-q', str(self.origin), str(managed))  # Herdr's checkout keeps .git
        self.git(managed, 'reset', '-q', '--hard', 'HEAD~1')  # behind, so a git update would move it
        out = self.update(managed)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('is a Herdr plugin install: run herdr plugin update stampede --yes', out.stdout)
        self.assertEqual((managed / 'VERSION').read_text(), '0.1.0\n')
        reply = self.dir / 'reply.json'
        reply.write_text('{"tag_name": "v99.0.0"}')
        env = {'XDG_CACHE_HOME': str(self.dir / 'cache'), 'STAMPEDE_UPDATE_URL': reply.as_uri(), 'STAMPEDE_NO_UPDATE_CHECK': '0'}
        out = self.update(managed, '--check', **env)
        self.assertEqual((out.returncode, out.stdout),
                         (1, 'stampede 99.0.0 is out, this is 0.1.0: run herdr plugin update stampede --yes\n'))


if __name__ == '__main__':
    unittest.main()
