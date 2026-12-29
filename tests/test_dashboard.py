"""stampede dashboard: the jobs it reads from the job folders, the Faceplate board it opens, and the text it prints when
Faceplate is not there or the setting says text. Each test runs the real command in a scratch HOME and jobs root."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
STAMPEDE = ROOT / 'scripts/stampede'
sys.path.insert(0, str(ROOT / 'skills/fleet/scripts'))
from stampede import doctor as doctor_, job as job_  # noqa: E402

try:
    import tomllib
except ModuleNotFoundError:  # Python before 3.11
    tomllib = None

DAY = 86400


class Dashboard(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.jobs = self.home / 'jobs-root' / 'jobs'
        self.jobs.mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(('HERDR_', 'FLEET_', 'STAMPEDE_', 'XDG_', 'REX_'))}
        self.env.update(HOME=str(self.home), PATH=f'{self.bin}:{Path(sys.executable).parent}:/usr/bin:/bin',
                        FLEET_JOBS_ROOT=str(self.home / 'jobs-root'), STAMPEDE_NO_UPDATE_CHECK='1')

    def job(self, name, started, files=(), changed=None):
        folder = self.jobs / name
        folder.mkdir()
        for rel, text in {'lead': 'lead-' + name.split('-')[-1], 'ask.md': 'the ask', **dict(files)}.items():
            path = folder / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        for path in [*folder.rglob('*'), folder]:
            os.utime(path, (started, changed or started))
        os.utime(folder / 'ask.md', (started, started))
        os.utime(folder / 'lead', (started, started))
        return folder

    def settings(self, text):
        path = self.home / '.config/stampede/config.toml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def faceplate(self):
        """A faceplate on PATH that records how it was called."""
        fake = self.bin / 'faceplate'
        fake.write_text('#!/bin/bash\nprintf "%s\\n" "$@" "$FLEET_JOBS_ROOT" > "$HOME/faceplate-args"\necho drawn\n')
        fake.chmod(0o755)
        return self.home / 'faceplate-args'

    def run_stampede(self, *args):
        return subprocess.run([str(STAMPEDE), 'dashboard', *args], env=self.env, capture_output=True, text=True, timeout=30)

    def rows(self):
        result = self.run_stampede('--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        doc = json.loads(result.stdout)
        self.assertEqual(doc['jobs_root'], str(self.home / 'jobs-root'))
        return {r['name']: r for r in doc['jobs']}, [r['name'] for r in doc['jobs']]

    def test_each_job_folder_reads_as_one_row_with_faceplates_state_words(self):
        now = time.time()
        gate = {'gate': 'aaaaaaaaaaaa', 'action': 'merge PR 12', 'pr': 12, 'sha': 'a' * 40, 'route': 'local', 'kind': 'merge'}
        answered = {**gate, 'gate': 'bbbbbbbbbbbb'}
        older, newer = {**gate, 'gate': 'ffffffffffff', 'asked': '2026-01-02 09:00'}, {**gate, 'gate': '000000000000', 'asked': '2026-01-02 09:00'}
        self.job('2026-01-01-local-done', now - 3 * 3600, {'finished': 'PR 12 merged; report in reports/lead.md\n', 'owner': 'sample-bot',
                                                         'gates/dddddddddddd.json': json.dumps({**gate, 'gate': 'dddddddddddd'})})
        self.job('2026-01-02-local-waits', now - 2 * 3600, {'gates/000000000000.json': json.dumps(newer),
                                                          'gates/ffffffffffff.json': json.dumps(older)})
        self.job('2026-01-03-local-runs', now - 3600, {'gates/bbbbbbbbbbbb.json': json.dumps(answered),
                                                        'gates/bbbbbbbbbbbb.approved': '{}', 'gates/cccccccccccc.json': '{not json',
                                                        'inbox.log': 'REPORT reports/build-api.md\nTURN build-api DONE\n\n',
                                                        'backend': 'native'}, changed=now - 60)
        self.job('2026-01-04-local-stale', now - 3 * DAY, {'inbox.log': 'TURN lead\n'})
        report = self.job('2026-01-05-local-report', now - 4 * DAY, {'reports/build.md': 'Status: DONE\n'}) / 'reports/build.md'
        os.utime(report, (now - 120, now - 120))
        os.utime(self.jobs / '2026-01-02-local-waits/gates/000000000000.json', (now - 30, now - 30))  # asked in the same minute, later
        locked = self.job('2026-01-06-local-locked', now - 5 * DAY, {'finished': 'shipped', 'scratch/x': ''}) / 'scratch'
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)
        unlisted = self.job('2026-01-07-local-unlisted', now - 6 * DAY, {'finished': 'shipped', 'scratch/x': ''}) / 'scratch'
        unlisted.chmod(0o400)
        self.addCleanup(unlisted.chmod, 0o700)
        (self.jobs / 'not-a-job').mkdir()
        rows, order = self.rows()
        self.assertEqual(order, ['2026-01-03-local-runs', '2026-01-02-local-waits', '2026-01-01-local-done', '2026-01-04-local-stale',
                                 '2026-01-05-local-report', '2026-01-06-local-locked', '2026-01-07-local-unlisted'],
                         'newest start first; a folder with no lead or ask.md is no job')
        runs, waits, done, stale, report, locked, unlisted = (rows[n] for n in order)
        self.assertEqual((locked['state'], unlisted['state']), ('done', 'done'), 'what it cannot read never hides the job')
        self.assertEqual((done['state'], done['gates_open'], done['msg'], done['summary'], done['owner']),
                         ('done', 0, 'PR 12 merged; report in reports/lead.md', 'PR 12 merged; report in reports/lead.md', 'sample-bot'),
                         'a finished job waits on nobody, whatever gates it left')
        self.assertEqual((waits['state'], waits['gates_open']), ('blocked', 2), 'a gate with no yes waits on you')
        self.assertEqual(waits['question'], 'Gate ffffffffffff (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?', 'the one asked first')
        self.assertEqual(waits['msg'], waits['question'])
        self.assertEqual((runs['state'], runs['gates_open'], runs['msg'], runs['backend'], runs['owner'], runs['lead']),
                         ('working', 0, 'TURN build-api DONE', 'native', 'local', 'lead-runs'),
                         'an approved gate and an unreadable one wait on nobody; msg is the newest inbox line')
        self.assertEqual(stale['state'], 'idle', 'unfinished and untouched for a day')
        self.assertTrue(stale['age'].startswith('3d '), stale['age'])
        self.assertLess(abs(runs['since'] - (now - 60)), 2)
        self.assertEqual((report['state'], report['age']), ('working', '2m'), 'a rewritten report counts as a change')

    def test_one_job_reads_as_its_agents_the_gates_waiting_on_you_and_its_newest_lines(self):
        now = time.time()
        gate = {'gate': 'aaaaaaaaaaaa', 'action': 'merge PR 12', 'pr': 12, 'sha': 'a' * 40, 'route': 'local', 'kind': 'merge'}
        tsv = '# herdr-reopen-snapshot: name\tkind\tsession\tbrief\targs\n' + ''.join(
            f'{name}\t{kind}\t\t/b/{name}.md\t\n' for name, kind in
            (('lead-api', 'claude'), ('build-api', 'claude'), ('review-api', 'codex'), ('build-docs', 'claude'), ('build-ui', 'claude'),
             ('build-cli', 'claude')))
        folder = self.job('2026-01-01-local-api', now - 3600, {
            'agents.tsv': tsv, 'gates/aaaaaaaaaaaa.json': json.dumps(gate),
            'reports/build-api.md': '# build-api\nStatus: DONE\n', 'reports/cli-full.md': '# draft\n', 'reports/cli-pass-2.md': 'Status: DONE\n',
            'hooks/build-cli.json': json.dumps({'kind': 'claude', 'reports': ['reports/cli-full.md', 'reports/cli-pass-2.md']}),
            'questions/review-api.md': '# Questions from review-api\n\nWhich branch do I review?\n',
            'outbox.log': '001 post PLAN READY\n002 question Which model?\n',
            'inbox.log': 'TURN lead-api\nREPORT reports/build-api.md\nTURN build-api DONE\nQUESTION review-api: Which branch do I review?\n'
                         'TURN build-docs\nREPORT reports/cli-pass-2.md\n' + ''.join(f'line {n}\n' for n in range(20))}, changed=now - 60)
        result = self.run_stampede(str(folder), '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        doc = json.loads(result.stdout)
        self.assertEqual((doc['ok'], doc['name'], doc['state'], doc['gates_open']), (True, '2026-01-01-local-api', 'blocked', 1),
                         'the job itself reads as its row on the jobs board')
        agents = {a['name']: a for a in doc['agents']}
        self.assertEqual(list(agents), ['lead-api', 'build-api', 'review-api', 'build-docs', 'build-ui', 'build-cli'], 'agents.tsv order')
        self.assertEqual({n: a['state'] for n, a in agents.items()},
                         {'lead-api': 'idle', 'build-api': 'done', 'review-api': 'working', 'build-docs': 'idle', 'build-ui': 'working',
                          'build-cli': 'done'})
        self.assertEqual((agents['build-api']['status'], agents['build-api']['report'], agents['build-api']['last']),
                         ('DONE', str(folder / 'reports/build-api.md'), 'TURN build-api DONE'))
        self.assertEqual((agents['build-cli']['status'], agents['build-cli']['report'], agents['build-cli']['last']),
                         ('DONE', str(folder / 'reports/cli-pass-2.md'), 'REPORT reports/cli-pass-2.md'),
                         'of the reports its start recorded, the one with a Status, and its REPORT line')
        self.assertEqual((agents['review-api']['kind'], agents['review-api']['report'], agents['review-api']['last']),
                         ('codex', '', 'QUESTION review-api: Which branch do I review?'))
        self.assertEqual(agents['lead-api']['last'], '001 post PLAN READY', "the lead's newest post, not its question")
        self.assertEqual([(n['label'], n['state'], n['question'], n['where']) for n in doc['needs']],
                         [('you', 'blocked', 'Gate aaaaaaaaaaaa (merge): merge PR 12 (PR #12) at aaaaaaaaaaaa?',
                           str(folder / 'gates/aaaaaaaaaaaa.json'))], 'only a gate waits on you: no file says a question was answered')
        self.assertEqual(doc['lines'][-1], 'line 19', 'the newest line last, as a log follows it')
        self.assertEqual(len(doc['lines']), 20)

    def test_on_rex_an_agent_reads_as_its_pane_until_it_ends_and_a_finished_job_waits_on_nobody(self):
        tsv = ''.join(f'{name}\tclaude\t\t\t\n' for name in ('lead-web', 'build-web', 'build-css', 'review-web'))
        folder = self.job('2026-01-01-local-web', time.time() - 600, {
            'agents.tsv': tsv, 'reports/build-web.md': 'Status: DONE\n', 'reports/review-web.md': '# r\nStatus: FINDINGS\n',
            'inbox.log': 'TURN review-web\n',
            'rex.json': json.dumps({'agents': {'lead-web': {'block': 'block:1'}, 'build-web': {'block': 'block:2'},
                                               'build-css': {'block': 'block:3'}}}),
            'rex-events.json': json.dumps({'block:1': {'state': 'blocked'}, 'block:2': {'state': 'working'},
                                           'block:3': {'state': 'working', 'ended': True, 'seq': 2}}),
            'gates/aaaaaaaaaaaa.json': json.dumps({'gate': 'aaaaaaaaaaaa', 'action': 'deploy', 'pr': None, 'sha': 'a' * 40, 'route': 'local'})})
        doc = json.loads(self.run_stampede(str(folder), '--json').stdout)
        self.assertEqual({a['name']: a['state'] for a in doc['agents']},
                         {'lead-web': 'blocked', 'build-web': 'working', 'build-css': 'idle', 'review-web': 'done'},
                         'the pane says working after a DONE report: a builder fixing review findings; an ended pane is not working, '
                         'with no GONE line as for the lead')
        self.assertEqual([n['label'] for n in doc['needs']], ['you'])
        (folder / 'finished').write_text('shipped\n')
        doc = json.loads(self.run_stampede(str(folder), '--json').stdout)
        self.assertEqual((doc['state'], doc['needs'], {a['state'] for a in doc['agents']}), ('done', [], {'done'}))

    def test_a_native_job_reads_its_agents_from_its_tree(self):
        nodes = {name: {'name': name, 'role': role, 'kind': kind, 'brief': '', 'state': state, **extra}
                 for name, role, kind, state, extra in (('lead-core', 'lead', 'codex', 'live', {}),
                                                        ('build-core', 'helper', 'claude', 'live', {'report': 'reports/core-a.md'}),
                                                        ('watch-ci', 'helper', 'program', 'exited', {'exit_code': 0}),
                                                        ('watch-site', 'helper', 'program', 'exited', {'exit_code': 1}),
                                                        ('build-gone', 'helper', 'claude', 'failed', {}))}
        folder = self.job('2026-01-01-local-core', time.time() - 60, {'backend': 'native', 'tree.json': json.dumps({'nodes': nodes}),
                                                                     'reports/core-a.md': 'Status: DONE\n'})
        doc = json.loads(self.run_stampede(str(folder), '--json').stdout)
        self.assertEqual([(a['name'], a['kind'], a['state'], a['age']) for a in doc['agents']],
                         [('lead-core', 'codex', 'working', '1m'), ('build-core', 'claude', 'done', '1m'),
                          ('watch-ci', 'program', 'idle', '1m'), ('watch-site', 'program', 'error', '1m'),
                          ('build-gone', 'claude', 'error', '1m')],
                         'an ended terminal is not working, and a node with no file of its own takes the job\'s time')

    def test_new_only_writes_a_board_when_requested_and_preserves_fitted_panels(self):
        plain = self.jobs / '2026-01-01-local-plain'
        self.assertEqual(job_.make_job(self.home, plain, 'Review the Faceplate dashboard', None, False, 'plain'), 'lead-plain')
        self.assertFalse((plain / 'dashboard.toml').exists())
        folder = self.jobs / '2026-01-01-local-board'
        self.assertEqual(job_.make_job(self.home, folder, 'the ask', None, False, 'board', dashboard=True), 'lead-board')
        board = (folder / 'dashboard.toml').read_text()
        self.assertIn('title = "2026-01-01-local-board"', board)
        self.assertIn(f'exec = [{json.dumps(str(STAMPEDE))}, "dashboard", {json.dumps(str(folder))}, "--json"]', board,
                      'full paths: the board works from any folder, and Faceplate\'s y/N shows exactly what runs')
        if tomllib:
            self.assertEqual(tomllib.loads(board)['source'][0]['exec'], [str(STAMPEDE), 'dashboard', str(folder), '--json'])
        odd = self.home / 'Jobs 🐎 "x"' / '2026-01-01-local-odd'
        odd.mkdir(parents=True)
        text = job_.write_board(odd).read_text(encoding='utf-8')
        self.assertIn('Jobs 🐎 \\"x\\"', text, 'any character as it is, a quote escaped: TOML reads it')
        if tomllib:
            self.assertEqual(tomllib.loads(text)['source'][0]['exec'][2], str(odd))
        (folder / 'dashboard.toml').write_text(board + '\n# the lead\'s panels\n')
        self.assertEqual(job_.write_board(folder), folder / 'dashboard.toml')
        self.assertTrue((folder / 'dashboard.toml').read_text().endswith('# the lead\'s panels\n'), 'the lead\'s board stays')
        with mock.patch.object(job_, 'JOB_BOARD', self.home / 'missing.toml'):
            self.assertEqual(job_.make_job(self.home, self.jobs / 'x', 'ask', None, False, 'x', dashboard=True), 'lead-x')
        self.assertFalse((self.jobs / 'x/dashboard.toml').exists())

    def test_a_job_opens_its_own_board_in_faceplate_and_prints_as_text_without_it(self):
        folder = self.job('2026-01-01-local-old', time.time() - 600, {'agents.tsv': 'lead-old\tclaude\t\t\t\n',
                                                                     'inbox.log': 'TURN lead-old\n', 'outbox.log': '001 post PLAN READY\n'})
        result = self.run_stampede(str(folder))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'^working +2026-01-01-local-old +10m +TURN lead-old\n  idle +lead-old +\S+ +001 post PLAN READY\n$')
        self.assertIn('faceplate is not on PATH, so this is the job as text', result.stderr)
        self.assertFalse((folder / 'dashboard.toml').exists(), 'the text reads only')
        called = self.faceplate()
        self.assertEqual(json.loads(self.run_stampede(str(folder), '--json').stdout)['name'], folder.name)
        self.assertIn('lead-old', self.run_stampede(str(folder), '--text').stdout)
        self.assertFalse((folder / 'dashboard.toml').exists(), 'reading text or JSON never creates a board')
        self.assertFalse(called.exists())
        self.env['REX_BLOCK'] = 'block:1'
        result = self.run_stampede(str(folder))
        self.assertEqual((result.returncode, result.stdout), (0, 'drawn\n'), result.stderr)
        self.assertEqual(called.read_text().splitlines()[:3], ['dash', '--inline', str(folder / 'dashboard.toml')],
                         'opening a board later is also a request')
        self.assertIn('title = "2026-01-01-local-old"', (folder / 'dashboard.toml').read_text())
        self.assertEqual(self.run_stampede(str(self.home)).returncode, 2, 'not a job folder')

    def test_build_results_and_action_share_one_dashboard_row(self):
        gate = {'gate': 'aaaaaaaaaaaa', 'action': 'Merge PR #12', 'pr': 12, 'sha': 'a' * 40, 'kind': 'merge',
                'results': 'Targeted tests passed. Review passed.'}
        self.job('2026-01-01-local-one', time.time(), {'gates/aaaaaaaaaaaa.json': json.dumps(gate)})
        result = self.run_stampede('--text')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        self.assertIn('Targeted tests passed. Review passed. Merge PR #12?', result.stdout)

    def test_with_no_faceplate_it_prints_the_jobs_as_text_and_the_install_line(self):
        self.job('2026-01-01-local-one', time.time() - 600, {'finished': 'all done'})
        result = self.run_stampede()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'^done +2026-01-01-local-one +10m +all done\n$')
        self.assertIn('faceplate is not on PATH', result.stderr)
        self.assertIn('brew install vib-z/tap/faceplate', result.stderr)

    def test_with_faceplate_it_opens_the_board_this_checkout_ships(self):
        called = self.faceplate()
        result = self.run_stampede()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, 'drawn\n', ''))
        self.assertEqual(called.read_text().splitlines(), ['dash', str(ROOT / 'dashboards/stampede.toml'), str(self.home / 'jobs-root')])
        self.env['FLEET_JOBS_ROOT'] = 'jobs-root'
        subprocess.run([str(STAMPEDE), 'dashboard'], env=self.env, cwd=self.home, capture_output=True, timeout=30)
        self.assertEqual(called.read_text().splitlines()[-1], str(self.home / 'jobs-root'),
                         'the board gets the jobs root whole: its source runs from the board\'s own folder')
        self.env['REX_BLOCK'] = 'block:1'
        subprocess.run([str(STAMPEDE), 'dashboard'], env=self.env, cwd=self.home, capture_output=True, timeout=30)
        self.assertEqual(called.read_text().splitlines()[:2], ['dash', '--inline'], 'a new Rex pane would lose FLEET_JOBS_ROOT')
        del self.env['FLEET_JOBS_ROOT']
        self.settings(f'jobs_root = "{self.home / "jobs-root"}"\n')
        subprocess.run([str(STAMPEDE), 'dashboard'], env=self.env, cwd=self.home, capture_output=True, timeout=30)
        self.assertEqual(called.read_text().splitlines()[:2], ['dash', '--inline'],
                         'a new Rex pane would not see a config folder set only here either: the board stays in your pane')

    def test_the_board_setting_names_another_board_and_text_needs_no_faceplate(self):
        called = self.faceplate()
        self.settings('[dashboard]\nboard = "~/boards/mine.toml"\n')
        self.run_stampede()
        self.assertEqual(called.read_text().splitlines()[:2], ['dash', str(self.home / 'boards/mine.toml')])
        called.unlink()
        self.settings('[dashboard]\napp = "text"\n')
        result = self.run_stampede()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, f'no jobs yet in {self.jobs}\n', ''))
        self.assertFalse(called.exists(), 'app = "text" never starts faceplate')
        self.settings('')
        self.assertEqual(self.run_stampede('--text').stdout, f'no jobs yet in {self.jobs}\n')
        self.assertFalse(called.exists(), '--text never starts faceplate')

    def test_doctor_names_faceplate_or_warns_with_the_install_line_never_a_problem(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.assertEqual([(c['level'], c['text']) for c in doctor_.faceplate()],
                             [('warn', 'faceplate is not on PATH, so stampede dashboard prints your jobs as text')])
            (self.bin / 'faceplate').write_text('#!/bin/bash\necho "faceplate 9.9.9"\n')
            (self.bin / 'faceplate').chmod(0o755)
            self.assertEqual([(c['level'], c['text']) for c in doctor_.faceplate()],
                             [('ok', f'faceplate 9.9.9 for stampede dashboard ({self.bin / "faceplate"})')])

    @unittest.skipUnless(tomllib, 'tomllib needs Python 3.11')
    def test_the_board_reads_only_stampede_dashboard_json_and_names_fields_each_row_has(self):
        board = tomllib.loads((ROOT / 'dashboards/stampede.toml').read_text())
        self.assertEqual([s.get('exec') for s in board['source']], [['stampede', 'dashboard', '--json']])
        self.assertNotIn('action', board, 'the board only reads: a gate takes the yes where the job asked it')
        self.job('2026-01-01-local-one', time.time())
        row = next(iter(self.rows()[0].values()))
        for panel in board['panel']:
            paths = list(panel.get('fields', {}).values()) + [c['path'].split('[].', 1)[1] for c in panel.get('columns', [])]
            self.assertTrue(paths and set(paths) <= set(row), f'{panel["title"]}: {set(paths) - set(row)}')

    @unittest.skipUnless(tomllib, 'tomllib needs Python 3.11')
    def test_the_job_board_reads_only_its_job_document_and_names_fields_it_has(self):
        board = tomllib.loads((ROOT / 'dashboards/job.toml').read_text())
        self.assertEqual([s.get('exec') for s in board['source']], [['stampede', 'dashboard', '.', '--json']])
        self.assertNotIn('action', board, 'the board only reads')
        gate = {'gate': 'aaaaaaaaaaaa', 'action': 'deploy', 'pr': None, 'sha': 'a' * 40, 'route': 'local'}
        folder = self.job('2026-01-01-local-one', time.time(), {'agents.tsv': 'lead-one\tclaude\t\t\t\n',
                                                               'gates/aaaaaaaaaaaa.json': json.dumps(gate),
                                                               'inbox.log': 'TURN lead-one\n'})
        doc = json.loads(self.run_stampede(str(folder), '--json').stdout)
        for panel in board['panel']:
            items = doc[panel['items']] if 'items' in panel else doc[panel['columns'][0]['path'].split('[]')[0]]
            paths = list(panel.get('fields', {}).values()) + [c['path'].split('[].', 1)[1] for c in panel.get('columns', [])]
            self.assertTrue(items, panel['title'])
            self.assertTrue(set(paths) <= set(items[0]) if paths else isinstance(items[0], str), f'{panel["title"]}: {paths}')


if __name__ == '__main__':
    unittest.main()
