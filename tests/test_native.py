"""A Core-native job (stampede new --core, docs/CORE-NATIVE.md): the lead as a root, helpers as Core children, the cap
and its queue, the tabs, the tree, tell, and the shared commands. Every Core call goes to tests/fake_hc.py through HC."""
import contextlib, io, json, os, shlex, subprocess, sys, unittest
from pathlib import Path
from unittest import mock
os.environ['STAMPEDE_NO_UPDATE_CHECK'] = '1'  # new checks for a newer release first: never from a test

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_core import CoreCase, SCRIPTS, SHA, LEAD  # noqa: E402
from stampede import job as job_, hcapi as hcapi_, herdrapi as herdrapi_, owner as owner_, relay as relay_, native as native_, cli as cli_, leads as leads_

FLEET = SCRIPTS / 'fleet-job'


class NativeCase(CoreCase):
    def new(self, **kw):
        ask = self.root / 'ask.md'
        ask.write_text('Fix the login bug\n')
        return self.quiet(cli_.new, str(ask), None, core=True, cwd=str(self.repo), **kw)

    def started(self, **kw):
        code, out = self.new(**kw)
        self.assertEqual(code, 0, out)
        return self.job

    def start(self, name, *program, kind='claude', **kw):
        brief = None if program else str(self.brief(self.job, name))
        return self.quiet(cli_.start, self.job, name, None if program else kind, None, brief, program=program, **kw)

    def runs(self):
        return self.calls('run')

    def addresses(self):
        return {t['labels'].get('stampede.agent'): a for a, t in self.state()['terminals'].items() if t['labels'].get('stampede.agent')}

    def cli(self, *args, env=None):
        return subprocess.run([str(FLEET), *map(str, args)], capture_output=True, text=True, env={**os.environ, **(env or {})})


class New(NativeCase):
    def test_a_job_from_before_profiles_still_finds_the_callers_claude_session(self):
        job = self.started()
        record = job_.owner_record(job)
        del record['profile']
        job_.record_path(job).write_text(json.dumps(record))
        session = self.option(self.runs()[0], '--session-id')
        home = self.root / 'legacy'
        folder = home / 'projects/project'
        folder.mkdir(parents=True)
        (folder / (session + '.jsonl')).write_text('{}\n')
        hcapi_.hc('kill', 't1')
        result = self.cli('reopen', job, env={'CLAUDE_CONFIG_DIR': str(home)})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('--resume', self.runs()[-1])
        self.assertEqual(self.option(self.runs()[-1], '--resume'), session)

    def test_reopen_looks_for_the_session_in_the_same_profile_it_launches(self):
        home = self.root / 'team home'
        with mock.patch.dict(os.environ, {'CLAUDE_CONFIG_DIR': str(home)}):
            job = self.started()
        session = self.option(self.runs()[0], '--session-id')
        folder = home / 'projects/project'
        folder.mkdir(parents=True)
        (folder / (session + '.jsonl')).write_text('{}\n')
        hcapi_.hc('kill', 't1')
        result = self.cli('reopen', job, env={'CLAUDE_CONFIG_DIR': '/different'})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.option(self.runs()[-1], '--resume'), session)
        self.assertIn('CLAUDE_CONFIG_DIR=' + str(home), self.runs()[-1])

    def test_the_lead_is_a_root_with_the_space_labels_and_no_follower(self):
        job = self.started()
        self.assertEqual(len(self.runs()), 1)
        run = self.runs()[0]
        self.assertIn('--no-parent', run)
        tags = self.labels(run)
        key = job_.job_key(job)
        self.assertEqual({k: tags[k] for k in ('stampede.job', 'stampede.role', 'stampede.agent', 'stampede.space', 'stampede.kind',
                                               'herdr.space', 'herdr.tab')},
                         {'stampede.job': key, 'stampede.role': 'lead', 'stampede.agent': LEAD, 'stampede.space': 'fix-login-bug',
                          'stampede.kind': 'claude', 'herdr.space': 'fix-login-bug', 'herdr.tab': 'main'})
        self.assertEqual(tags['stampede.session'], self.option(run, '--session-id'))
        self.assertNotIn('--settings', run)
        self.assertEqual(job_.backend(job), 'native')
        for name in ('backend', 'endpoint', 'workspace', 'lead', 'space', 'tree.json', 'briefs/' + LEAD + '.md'):
            self.assertTrue((job / name).is_file(), name)
        for name in ('inbox', 'inbox.log', 'hooks', 'core.json', 'agents.tsv', 'relay-state.json', 'max-helpers'):
            self.assertFalse((job / name).exists(), name)
        self.assertEqual((self.events / 'jobs' / key).read_text().strip(), str(job))
        node = json.loads((job / 'tree.json').read_text())['nodes'][LEAD]
        self.assertEqual((node['role'], node['address'], node['state'], node['tab']), ('lead', 't1', 'live', 'main'))
        self.assertTrue(self.program(run)[-1].startswith(f'You are {LEAD}. Read {job / "briefs" / LEAD}.md'))

    def test_a_lead_of_any_kind_is_a_root_with_its_rows_flags_and_its_first_prompt(self):
        """Any agent leads a native job: its row (leads.ROWS) gives its program, its flags and how it takes a first
        prompt; the user's own flags (lead.<kind>.args) follow. Nothing of Claude's or Codex's reaches it."""
        (self.bin / 'grok').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'grok').chmod(0o755)
        row = leads_.Lead('grok', ('--permission-mode', 'auto'), '-m', '--reasoning-effort', first=())
        with mock.patch.dict(leads_.ROWS, {'grok': row}):
            code, out = self.new(kind='grok', lead_model='grok-x', lead_effort='high')
        self.assertEqual(code, 0, out)
        self.assertIn(f'STARTED {LEAD}', out)
        (run,) = self.runs()
        program = self.program(run)
        at = program.index(str(self.bin / 'grok'))
        self.assertEqual(program[at + 1:-1], ['--permission-mode', 'auto', '-m', 'grok-x', '--reasoning-effort', 'high'])
        self.assertTrue(program[-1].startswith(f'You are {LEAD}. Read {self.job / "briefs" / LEAD}.md'))
        self.assertEqual(self.labels(run)['stampede.kind'], 'grok')
        self.assertNotIn('stampede.session', self.labels(run))

    def test_the_lead_brief_names_the_native_commands_and_only_the_recorded_yes(self):
        brief = (self.started() / 'briefs' / (LEAD + '.md')).read_text()
        for said in ('hc wait --children any', 'next', 'tree', 'hc send', 'reports', 'hc run --bg', 'At most 12 helpers',
                     'Helpers share your main tab', 'Only the owner', 'gate-ok', 'A typed yes does not count on Core', 'finish'):
            self.assertIn(said, brief)
        self.assertFalse({chr(0x2013), chr(0x2014)} & set(brief))

    def test_the_space_is_the_slug_or_space_and_gets_a_suffix_on_a_clash(self):
        self.add_terminal('t1', labels={'stampede.job': 'hc-000000000000', 'stampede.space': 'fix-login-bug'})
        job = self.started()
        self.assertEqual((job / 'space').read_text().strip(), 'fix-login-bug-' + job_.job_key(job)[3:7])
        self.setUp()
        job = self.started(space='login', max_helpers=3)
        self.assertEqual((job / 'space').read_text().strip(), 'login')
        self.assertEqual((job / 'max-helpers').read_text().strip(), '3')
        self.assertEqual(self.labels(self.runs()[0])['herdr.space'], 'login')

    def test_b4_set_beats_max_helpers_in_the_cap_file(self):
        from stampede import settings as settings_
        with mock.patch.object(settings_, 'SETS', ['helpers.max=6']):
            job = self.started(max_helpers=3)
        self.assertEqual(((job / 'max-helpers').read_text().strip(), native_.cap(job)), ('6', 6))
        (job / 'max-helpers').write_text('2\n')  # a later edit of the file still wins
        self.assertEqual(native_.cap(job), 2)
        self.setUp()
        with mock.patch.object(settings_, 'SETS', ['helpers.max=5']):
            job = self.started()
        self.assertEqual(((job / 'max-helpers').exists(), native_.cap(job)), (False, 5), 'a --set alone: the saved cap')

    def test_b2_a_start_reads_the_brief_sections_the_job_saved(self):
        from stampede import settings as settings_
        job = self.started()
        saved = json.loads((job / 'settings.json').read_text())
        saved['values']['brief.sections'], saved['sources']['brief.sections'] = ['Goal'], 'repo'
        (job / 'settings.json').write_text(json.dumps(saved))
        brief = job / 'briefs' / 'goal-only.md'
        brief.write_text('## Goal\nShip it.\n')
        code, out = self.quiet(cli_.start, job, 'goal-only', 'claude', None, str(brief))
        self.assertIn('STARTED goal-only', out)
        self.assertEqual(settings_.current().get('brief.sections')[:2], ['Goal', 'Why'], 'the live layers keep seven')

    def test_relay_makes_the_earlier_kind_and_space_needs_native(self):
        with mock.patch.object(relay_, 'new_core', return_value=0) as core:
            self.new(relay=True)
        core.assert_called_once()
        with self.assertRaises(ValueError):
            self.new(relay=True, space='x')

    def test_a_lead_that_ends_at_once_is_failed_and_taken_back(self):
        self.shape(on_run={LEAD: {'state': 'finished', 'exit_code': 1, 'reason': 'exited'}})
        code, out = self.new()
        self.assertEqual(code, 1)
        self.assertIn(f'FAILED {LEAD}', out)
        self.assertFalse((self.events / 'jobs' / job_.job_key(self.job)).exists())


class Start(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def test_a_helper_is_a_child_of_the_lead_by_default_with_its_labels_and_prompt(self):
        code, out = self.start('build-api')
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), f'STARTED build-api (t2) under {LEAD}')
        run = self.runs()[-1]
        self.assertEqual(self.option(run, '--parent'), 't1')
        tags = self.labels(run)
        self.assertEqual((tags['stampede.role'], tags['stampede.agent'], tags['stampede.kind'], tags['herdr.tab'], tags['herdr.space']),
                         ('helper', 'build-api', 'claude', 'main', 'fix-login-bug'))
        self.assertNotIn('stampede.space', tags)
        prompt = self.program(run)[-1]
        report = self.job / 'reports/build-api.md'
        for said in ('You are build-api', f'Your parent is {LEAD} at t1', str(self.job / 'briefs/build-api.md'), str(report),
                     f'hc send t1 "build-api: <one line> {report}"', 'hc get $HC_TERMINAL_ID'):
            self.assertIn(said, prompt)
        self.assertEqual(self.state()['terminals']['t2']['parent'], 't1')
        node = json.loads((self.job / 'tree.json').read_text())['nodes']['build-api']
        self.assertEqual((node['parent'], node['session'], node['report']), (LEAD, tags['stampede.session'], str(report)))

    def test_codex_runs_without_its_daemon_and_with_no_hooks(self):
        self.start('build-ui', kind='codex')
        run = self.runs()[-1]
        self.assertIn('--no-daemon', run)
        self.assertFalse([a for a in run if 'notify=' in a])
        self.assertFalse((self.job / 'hooks').exists())

    def test_the_caller_is_the_parent_and_parent_names_another(self):
        self.start('build-api')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('test-api')
        self.assertEqual(self.option(self.runs()[-1], '--parent'), 't2')
        self.start('test-ui', parent='build-api', outlive=True)
        self.assertEqual(self.option(self.runs()[-1], '--parent'), 't2')
        self.assertIn('--outlive-parent', self.runs()[-1])
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't99'}):
            _, out = self.start('docs-api')
        self.assertIn(f'under {LEAD}', out)

    def test_a_program_after_dashes_runs_as_kind_program(self):
        code, out = self.start('watch-ci', 'sleep', '60')
        self.assertEqual(code, 0, out)
        run = self.runs()[-1]
        self.assertEqual(self.program(run), ['sleep', '60'])
        self.assertEqual(self.labels(run)['stampede.kind'], 'program')

    def test_refusals(self):
        self.start('build-api')
        bad = self.job / 'briefs/bad.md'
        bad.write_text('## Goal\nx\n')
        for kw, said in (({'agent': 'build-api'}, 'is taken'), ({'agent': LEAD}, 'is taken'), ({'pane': 'w1:p1'}, 'as a program'),
                         ({'brief': str(bad)}, 'is missing'), ({'kind': 'cursor'}, 'as a program'), ({'parent': 'nobody'}, 'no agent nobody')):
            args = {'agent': 'other', 'kind': 'claude', 'pane': None, 'brief': str(self.brief(self.job, 'other')), **kw}
            with self.subTest(kw=kw), self.assertRaises(ValueError) as refused:
                self.quiet(cli_.start, self.job, args.pop('agent'), args.pop('kind'), args.pop('pane'), args.pop('brief'), **args)
            self.assertIn(said, str(refused.exception))
        self.assertEqual(len(self.runs()), 2)

    def test_the_cli_refuses_pane_in_one_line(self):
        result = self.cli('start', self.job, 'x', '--kind', 'cursor', '--pane', 'w1:p1', '--brief', self.brief(self.job, 'x'))
        self.assertEqual(result.returncode, 2)
        refusal, command = result.stderr.strip().splitlines()   # one line, then the command to run, quoted as built
        self.assertIn('run that CLI as a program', refusal)
        self.assertEqual(shlex.split(command)[:4], ['stampede', 'start', str(self.job), 'x'])

    def test_the_cli_takes_flags_before_the_program(self):
        """argparse before 3.13 loses a program after -- once a flag stands before it: the CLI cuts at -- itself."""
        result = self.cli('start', self.job, 'watch-ci', '--tab', 'ci', '--outlive-parent', '--', 'sleep', '--', '60')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        run = self.runs()[-1]
        self.assertEqual(self.program(run), ['sleep', '--', '60'])
        self.assertEqual(self.labels(run)['herdr.tab'], 'ci')
        self.assertIn('--outlive-parent', run)


class Room(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()
        self.room = self.root / 'rethink/a'

    def test_a_clean_room_helper_starts_in_its_room_with_its_copy_and_its_report(self):
        for kind, name in (('claude', 'design-a'), ('codex', 'design-b')):
            room = self.root / 'rethink' / name
            code, out = self.start(name, kind=kind, room=str(room))
            self.assertEqual(code, 0, out)
            run = self.runs()[-1]
            self.assertEqual(self.option(run, '--cwd'), str(room.resolve()))
            self.assertNotIn('--add-dir', self.program(run))
            prompt = self.program(run)[-1]
            self.assertIn(str(room.resolve() / 'BRIEF.md'), prompt)
            self.assertIn(str(room.resolve() / 'REPORT.md'), prompt)
            self.assertNotIn(str(self.job), prompt, 'nothing it is told names the job folder')
            node = json.loads((self.job / 'tree.json').read_text())['nodes'][name]
            self.assertEqual((node['cwd'], node['brief'], node['report']),
                             (str(room.resolve()), str(room.resolve() / 'BRIEF.md'), str(room.resolve() / 'REPORT.md')))
        self.start('build-api')
        self.assertIn('--add-dir', self.program(self.runs()[-1]), 'an agent outside a room still gets the job folder')

    def test_reopen_brings_a_room_helper_back_in_its_room(self):
        self.start('design-a', room=str(self.room))
        self.quiet(native_.snapshot, self.job)
        hcapi_.hc('kill', 't1')
        before = len(self.runs())
        code, out = self.quiet(native_.reopen, self.job, False, False, False)
        self.assertEqual(code, 0, out)
        run = next(r for r in self.runs()[before:] if self.labels(r).get('stampede.agent') == 'design-a')
        self.assertEqual(self.option(run, '--cwd'), str(self.room.resolve()))
        self.assertNotIn('--add-dir', self.program(run))
        self.assertIn(str(self.room.resolve() / 'BRIEF.md'), self.program(run)[-1])

    def test_refused_before_the_room_is_made(self):
        bad = self.job / 'briefs/bad.md'
        bad.write_text('## Goal\nx\n')
        brief = str(self.brief(self.job, 'design-a'))
        for args, kw, said in ((('design-a', 'claude', 'w1:p1', brief), {}, '--pane is for the Herdr TUI'),
                               (('design-a', 'claude', None, str(bad)), {}, 'is missing'),
                               (('lead', 'claude', None, brief), {}, 'lead names the job'),
                               (('design-a', None, None, None), {'program': ('sleep', '1')}, 'not a program'),
                               (('design-a', 'claude', None, brief), {'cwd': str(self.root)}, 'drop --cwd')):
            with self.subTest(said=said), self.assertRaises(ValueError) as refused:
                self.quiet(cli_.start, self.job, *args, room=str(self.room), **kw)
            self.assertIn(said, str(refused.exception))
        self.assertFalse(self.room.exists())
        self.assertEqual(len(self.runs()), 1, 'only the lead runs')


class RoomUnderTheLock(NativeCase):
    """F6: the room is entered, or an ordinary start leaves one, only once native.start's own checks pass."""
    def setUp(self):
        super().setUp()
        self.started(max_helpers=1)
        self.room = self.root / 'rethink/a'

    def start_in(self, name, **kw):
        return self.quiet(cli_.start, self.job, name, 'claude', None, str(self.brief(self.job, name)), room=str(self.room), **kw)

    def test_a_start_refused_by_native_makes_no_room(self):
        for name, kw, said in ((LEAD, {}, 'is taken'), ('design-a', {'tab': 'Bad Tab'}, '--tab takes'),
                               ('design-a', {'parent': 'nobody'}, 'no agent nobody')):
            with self.subTest(said=said), self.assertRaises(ValueError) as refused:
                self.start_in(name, **kw)
            self.assertIn(said, str(refused.exception))
            self.assertFalse(self.room.exists())
            self.assertFalse((self.job / 'rooms.json').exists())

    def test_a_refused_ordinary_start_keeps_a_queued_room(self):
        self.start('build-api')
        code, out = self.start_in('design-a')
        self.assertIn('QUEUED design-a', out)
        with self.assertRaises(ValueError):
            self.start('design-a')
        self.assertEqual(json.loads((self.job / 'rooms.json').read_text()), {'design-a': str(self.room.resolve())})


class Cap(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def test_the_thirteenth_queues_and_next_starts_it_once_one_is_done(self):
        for n in range(12):
            self.start(f'h{n}')
        code, out = self.start('h12')
        self.assertEqual((code, out.strip()), (0, 'QUEUED h12 (12 running, cap 12)'))
        code, out = self.start('h13')
        self.assertIn('QUEUED h13 (12 running, cap 12)', out)
        self.assertEqual(self.quiet(native_.next_, self.job)[1].strip(), 'WAITING 2 queued (12 running, cap 12)')
        self.terminal(self.addresses()['h0'], status={'state': 'done'})
        code, out = self.quiet(native_.next_, self.job)
        self.assertEqual(out.splitlines()[0], f'STARTED h12 (t{14}) under {LEAD}')   # oldest first
        self.terminal(self.addresses()['h1'], status={'state': 'idle'}, turn=1)
        hcapi_.hc('kill', self.addresses()['h2'])
        _, out = self.quiet(native_.next_, self.job)
        self.assertIn('STARTED h13', out)
        self.assertEqual(self.quiet(native_.next_, self.job)[1].strip(), 'NOTHING QUEUED')

    def test_depth_two_counts_and_the_lead_and_plain_children_do_not(self):
        for n in range(2):
            self.start(f'h{n}')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('deep')
        self.add_terminal('t9', parent='t1', labels={})   # a bare hc run of the lead's: no stampede label
        (self.job / 'max-helpers').write_text('3\n')
        _, out = self.start('more')
        self.assertIn('QUEUED more (3 running, cap 3)', out)

    def test_the_setting_and_the_file(self):
        with mock.patch.dict(os.environ, {'STAMPEDE_MAX_HELPERS': '1'}):
            self.start('h0')
            self.assertIn('cap 1', self.start('h1')[1])
            (self.job / 'max-helpers').write_text('2\n')
            self.assertIn('STARTED h1', self.quiet(native_.next_, self.job)[1])

    def test_a_queued_start_whose_parent_is_gone_is_dropped(self):
        (self.job / 'max-helpers').write_text('1\n')
        self.start('h0')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('child')
        hcapi_.hc('kill', 't2')
        _, out = self.quiet(native_.next_, self.job)
        self.assertIn('DROPPED child: its parent h0 is gone', out)
        self.assertTrue(list((self.job / 'queue/dropped').glob('*-child.json')))


class Tabs(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def tab(self, name):
        return self.state()['terminals'][self.addresses()[name]]['labels']['herdr.tab']

    def test_four_per_tab_then_the_next_and_tab_names_a_workstream(self):
        for n in range(4):
            self.start(f'h{n}')
        self.assertEqual([self.tab(f'h{n}') for n in range(4)], ['main', 'main', 'main', 'main-2'])
        for n in range(5):
            self.start(f'w{n}', tab='docs')
        self.assertEqual([self.tab(f'w{n}') for n in range(5)], ['docs'] * 4 + ['docs-2'])

    def test_the_setting(self):
        with mock.patch.dict(os.environ, {'STAMPEDE_TAB_PANES': '2'}):
            self.start('h0')
            self.start('h1')
        self.assertEqual((self.tab('h0'), self.tab('h1')), ('main', 'main-2'))


class Layout(NativeCase):
    """The owner's split order: the lead top left, then right of it, down of that, down of the lead; 4 a tab."""
    def setUp(self):
        super().setUp()
        self.started()

    def places(self, *names):
        tags = {t['labels'].get('stampede.agent'): t['labels'] for t in self.state()['terminals'].values() if t['state'] == 'live'}
        return [(tags[n]['herdr.tab'], tags[n]['stampede.pane'], tags[n].get('stampede.split'), tags[n].get('stampede.beside'))
                for n in names]

    def test_the_lead_and_three_helpers_then_four_a_tab(self):
        for n in range(1, 8):
            self.start(f'h{n}')
        self.assertEqual(self.places(LEAD, 'h1', 'h2', 'h3'), [('main', '1', None, None), ('main', '2', 'right', LEAD),
                                                              ('main', '3', 'down', 'h1'), ('main', '4', 'down', LEAD)])
        self.assertEqual(self.places('h4', 'h5', 'h6', 'h7'), [('main-2', '1', None, None), ('main-2', '2', 'right', 'h4'),
                                                              ('main-2', '3', 'down', 'h5'), ('main-2', '4', 'down', 'h4')])

    def test_a_workstream_tab_and_a_nested_level(self):
        for n in range(1, 4):
            self.start(f'w{n}', tab='ci')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': self.addresses()['w1']}):
            self.start('w1-sub', tab='ci')
            self.start('deep')
        self.assertEqual(self.places('w1', 'w2', 'w3', 'w1-sub', 'deep'),
                         [('ci', '1', None, None), ('ci', '2', 'right', 'w1'), ('ci', '3', 'down', 'w2'), ('ci', '4', 'down', 'w1'),
                          ('main', '2', 'right', LEAD)])

    def test_a_freed_place_is_taken_again_lowest_first_with_the_fall_back(self):
        for n in range(1, 4):
            self.start(f'h{n}')
        hcapi_.hc('kill', self.addresses()['h1'])
        hcapi_.hc('kill', self.addresses()['h2'])
        self.start('a')
        self.start('b')
        self.assertEqual(self.places('a', 'b'), [('main', '2', 'right', LEAD), ('main', '3', 'down', 'a')])
        hcapi_.hc('kill', self.addresses()['a'])
        self.start('c')   # pane 2 again; then pane 3's split target gone: it would split the lead right
        hcapi_.hc('kill', self.addresses()['c'])
        hcapi_.hc('kill', self.addresses()['b'])
        self.start('d')
        self.start('e')
        self.assertEqual(self.places('d', 'e'), [('main', '2', 'right', LEAD), ('main', '3', 'down', 'd')])
        hcapi_.hc('kill', self.addresses()['d'])
        self.terminal(self.addresses()['e'], labels={**self.state()['terminals'][self.addresses()['e']]['labels'], 'stampede.pane': '9'})
        self.start('f')
        self.assertEqual(self.places('f'), [('main', '2', 'right', LEAD)])

    def test_the_fall_back_when_the_split_target_is_free(self):
        self.start('h1')
        self.start('h2')
        hcapi_.hc('kill', self.addresses()['h1'])
        self.terminal(self.addresses()['h2'], labels={**self.state()['terminals'][self.addresses()['h2']]['labels'], 'stampede.pane': '3'})
        self.start('h3')
        self.start('h4')
        self.assertEqual(self.places('h3', 'h4'), [('main', '2', 'right', LEAD), ('main', '4', 'down', LEAD)])
        with self.core_file() as path:
            state = self.state(path)
            state['terminals']['t1']['labels'].pop('stampede.pane')
            path.write_text(json.dumps(state))
        hcapi_.hc('kill', self.addresses()['h3'])
        self.start('h5')   # the lead holds a place but no number: pane 1 is free, so no split
        self.assertEqual(self.places('h5'), [('main', '1', None, None)])

    def test_the_setting_at_6(self):
        with mock.patch.dict(os.environ, {'STAMPEDE_TAB_PANES': '6'}):
            for n in range(1, 7):
                self.start(f'h{n}')
        self.assertEqual([p[1:] for p in self.places('h4', 'h5', 'h6')], [('5', 'right', 'h3'), ('6', 'right', 'h4'), ('1', None, None)])
        self.assertEqual(self.places('h6')[0][0], 'main-2')

    def test_a_second_job_has_its_own_main(self):
        ask = self.root / 'ask2.md'
        ask.write_text('Another job\n')
        code, out = self.quiet(cli_.new, str(ask), None, name='other', core=True, cwd=str(self.repo))
        self.assertEqual(code, 0, out)
        other = job_.job_key(next((job_.jobs_root() / 'jobs').glob('*-other')))
        lead = next(t for t in self.state()['terminals'].values() if t['labels'].get('stampede.job') == other)
        self.assertEqual((lead['labels']['herdr.tab'], lead['labels']['stampede.pane']), ('main', '1'))

    def test_reopen_keeps_places_and_tree_shows_them(self):
        for n in range(1, 4):
            self.start(f'h{n}', kind='codex')
        hcapi_.hc('kill', 't1')
        self.quiet(native_.reopen, self.job, True, False, False)
        self.assertEqual(self.places(LEAD, 'h1', 'h2', 'h3'), [('main', '1', None, None), ('main', '2', 'right', LEAD),
                                                              ('main', '3', 'down', 'h1'), ('main', '4', 'down', LEAD)])
        nodes = json.loads((self.job / 'tree.json').read_text())['nodes']
        self.assertEqual((nodes['h2']['pane'], nodes['h2']['split'], nodes['h2']['beside']), (3, 'down', 'h1'))
        _, out = self.quiet(native_.tree, self.job)
        self.assertIn('h3 (t', out)
        self.assertTrue(any(line.endswith('tab main pane 4') and 'h3' in line for line in out.splitlines()), out)
        _, out = self.quiet(native_.tree, self.job, True)
        row = next(r for r in json.loads(out)['nodes'] if r['name'] == 'h1')
        self.assertEqual((row['tab'], row['pane'], row['split'], row['beside']), ('main', 2, 'right', LEAD))


class TreeTell(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def test_tree_text_and_json_with_an_unlabelled_child(self):
        self.start('build-api')
        self.add_terminal('t3', name='ci-wait', parent='t2', labels={}, status=None, argv=['make', 'watch'])
        self.add_terminal('t4', name='compiler watch', parent='t3', labels={}, status=None, argv=['/bin/zsh'])  # nested, never judged
        (self.job / 'max-helpers').write_text('1\n')
        self.start('later')
        code, out = self.quiet(native_.tree, self.job)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ['space fix-login-bug (' + job_.job_key(self.job) + ')',
                                            f'  {LEAD} (t1) lead claude idle tab main pane 1', '    build-api (t2) helper claude idle tab main pane 2',
                                            '      ci-wait (t3) plain - live tab -', '        compiler watch (t4) plain - live tab -',
                                            f'  queued later under {LEAD} (claude)'])
        shown = json.loads(self.quiet(native_.tree, self.job, True)[1])
        self.assertEqual([(n['name'], n['depth'], n['parent'], n['role'], n['kind'], n['shell_of']) for n in shown['nodes']],
                         [(LEAD, 0, None, 'lead', 'claude', None), ('build-api', 1, 't1', 'helper', 'claude', None),
                          ('ci-wait', 2, 't2', 'plain', '-', None), ('compiler watch', 3, 't3', 'plain', '-', None)])
        self.assertEqual(shown['queue'][0]['name'], 'later')

    def test_a_wait_or_relay_terminal_with_an_ordinary_argv_is_shown_as_it_is(self):
        key = job_.core_key(self.job)
        for address, role, parent in (('t2', 'wait', None), ('t3', 'relay', None), ('t4', 'wait', 't1'), ('t5', 'relay', 't1')):
            self.add_terminal(address, name=f'{role}-{address}', parent=parent, status=None, argv=['sleep', '300'],
                              labels={'stampede.job': key, 'stampede.role': role})
        code, out = self.quiet(native_.tree, self.job)
        lines = [line.strip() for line in out.splitlines()]
        for address, role in (('t2', 'wait'), ('t3', 'relay'), ('t4', 'wait'), ('t5', 'relay')):
            self.assertIn(f'{role}-{address} ({address}) {role} - live tab -', lines)
        self.assertNotIn('shell', out)
        nodes = {n['address']: n for n in json.loads(self.quiet(native_.tree, self.job, True)[1])['nodes']}
        self.assertEqual([(nodes[a]['name'], nodes[a]['role'], nodes[a]['kind'], nodes[a]['status'], nodes[a]['shell_of'], nodes[a]['depth'])
                          for a in ('t2', 't3', 't4', 't5')],
                         [('wait-t2', 'wait', '-', 'live', None, 1), ('relay-t3', 'relay', '-', 'live', None, 1),
                          ('wait-t4', 'wait', '-', 'live', None, 1), ('relay-t5', 'relay', '-', 'live', None, 1)])

    def test_tell_sends_and_a_refusal_is_failed_exit_2(self):
        self.start('build-api')
        code, out = self.quiet(owner_.tell, self.job, 'build-api', 'Use the v2 endpoint')
        self.assertEqual((code, out.strip()), (0, 'SUBMITTED build-api (t2)'))
        self.assertEqual(self.state()['terminals']['t2']['sent'], ['Use the v2 endpoint'])
        self.assertFalse([c for c in self.calls('send') if '--force' in c])
        self.quiet(owner_.tell, self.job, 'lead', 'the owner says hi')
        self.assertEqual(self.state()['terminals']['t1']['sent'], ['the owner says hi'])
        self.shape(send_error={'t2': 'cancelled'})
        code, out = self.quiet(owner_.tell, self.job, 'build-api', 'again')
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith('FAILED build-api ('))
        result = self.cli('tell', self.job, 'nobody', 'x')
        self.assertEqual(result.returncode, 2)   # the names it has, as tell on the other backends gives them
        self.assertRegex(result.stdout.strip(), r'^FAILED nobody \(no live terminal of this job is nobody; it has: lead, build-api(, [a-z-]+)*\)$')

    def test_notify_lead_types_into_the_lead_and_never_raises(self):
        self.quiet(owner_.notify_lead, self.job, 'TURN build-api')
        self.assertEqual(self.state()['terminals']['t1']['sent'], ['TURN build-api'])
        self.shape(ls_error='unavailable')
        self.quiet(owner_.notify_lead, self.job, 'lost')


class Shared(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def test_ask_gate_ok_and_approve_gate(self):
        self.assertFalse(owner_.pane_yes(self.job))
        with mock.patch.object(owner_, 'ASK_CMD', 'true'):
            self.assertEqual(self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres')[0], 0)
        self.assertIn('ANSWER Which db?: postgres', self.state()['terminals']['t1']['sent'][-1])
        with mock.patch.object(owner_, 'ask_background'):
            self.quiet(owner_.ask_gate, self.job, 'Merge PR #3', SHA, 3)
        gate = next((self.job / 'gates').glob('*.json')).stem
        with self.assertRaises(PermissionError) as refused:
            owner_.gate_ok(self.job, gate, SHA)
        self.assertNotIn('typed in your pane', str(refused.exception))
        self.quiet(owner_.tell, self.job, 'lead', 'yes')
        with self.assertRaises(PermissionError):
            owner_.gate_ok(self.job, gate, SHA)
        with mock.patch.object(owner_, 'ASK_CMD', 'true'):
            self.quiet(owner_.ask_now, self.job, 'q', [], None, gate)
        self.assertIn('APPROVED', self.quiet(owner_.gate_ok, self.job, gate, SHA)[1])

    def test_an_answer_the_lead_cannot_take_is_kept_private_and_the_ask_fails(self):
        self.terminal('t1', status={'state': 'blocked', 'kind': 'permission'})
        self.shape(send_error={'t1': 'blocked'})
        kept = self.job / 'asks' / 'a1b2c3d4e5f6.answer'
        old = os.umask(0)  # private whatever the umask
        try:
            code, out = self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres', ident='a1b2c3d4e5f6')
        finally:
            os.umask(old)
        self.assertEqual(code, 1)
        self.assertIn('ANSWER Which db?: postgres', kept.read_text())
        self.assertEqual(kept.stat().st_mode & 0o777, 0o600)
        self.assertTrue(out.startswith(f'FAILED {LEAD} (hc send: t1 is blocked; the line is kept in {kept})'), out)
        self.assertIn(f'read {self.job / "asks"}/*.answer', (self.job / 'briefs' / f'{LEAD}.md').read_text())
        kept.chmod(0o644)  # a second try with the same id replaces the file and keeps it private
        self.terminal('t1', state='finished', reason='killed', status=None)
        self.assertEqual(self.quiet(owner_.ask_now, self.job, 'Again?', [], 'echo yes', ident='a1b2c3d4e5f6')[0], 1)
        self.assertIn('ANSWER Again?: yes', kept.read_text())
        self.assertEqual(kept.stat().st_mode & 0o777, 0o600)
        self.shape(send_error={})
        self.terminal('t1', state='live', status={'state': 'idle'})
        self.assertEqual(self.quiet(owner_.ask_now, self.job, 'Last?', [], 'echo ok', ident='c1b2c3d4e5f6')[0], 0)
        self.assertFalse((self.job / 'asks' / 'c1b2c3d4e5f6.answer').exists())
        self.assertIn('ANSWER Last?: ok', self.state()['terminals']['t1']['sent'][-1])

    def test_an_answer_stays_whole_private_and_under_asks(self):
        self.terminal('t1', status={'state': 'blocked', 'kind': 'permission'})
        self.shape(send_error={'t1': 'blocked'})
        before, asked = sorted(self.root.rglob('*')), self.root / 'asked'
        for ident in ('../escaped', str(self.root / 'outside'), 'nested/a1b2c3d4e5f6'):
            with self.subTest(ident=ident), self.assertRaises(ValueError):
                owner_.ask_now(self.job, 'Which db?', [], f'touch {asked}', ident=ident)
        self.assertEqual((sorted(self.root.rglob('*')), asked.exists()), (before, False))  # nothing asked, nothing written
        folder = self.job / 'asks'
        folder.mkdir(mode=0o777)
        folder.chmod(0o777)
        old = os.umask(0)
        try:
            self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres', ident='a1b2c3d4e5f6')
        finally:
            os.umask(old)
        kept = folder / 'a1b2c3d4e5f6.answer'
        self.assertEqual((folder.stat().st_mode & 0o777, kept.stat().st_mode & 0o777), (0o700, 0o600))
        kept.chmod(0o644)
        inode, reader = kept.stat().st_ino, kept.open()
        self.quiet(owner_.ask_now, self.job, 'Again?', [], 'echo mysql', ident='a1b2c3d4e5f6')
        self.assertNotEqual(kept.stat().st_ino, inode)  # a new file put in place: the old one's reader sees only the old answer
        self.assertIn('postgres', reader.read())
        reader.close()
        self.assertEqual((kept.stat().st_mode & 0o777, 'mysql' in kept.read_text()), (0o600, True))
        with mock.patch.object(owner_.os, 'replace', side_effect=OSError('disk full')):  # keeping fails: sent as main does
            code, out = self.quiet(owner_.ask_now, self.job, 'Third?', [], 'echo sqlite', ident='a1b2c3d4e5f6')
        self.assertEqual((code, 'kept in' in out), (1, False))
        self.assertIn('mysql', kept.read_text())  # the old answer whole, and no temporary file left
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['a1b2c3d4e5f6.answer'])
        folder.chmod(0o777)  # the background ask makes the folder private too
        with mock.patch.object(owner_.subprocess, 'Popen', return_value=mock.Mock(pid=1)):
            self.quiet(owner_.ask_background, self.job, 'Later?', [], 'echo')
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)

    def outside(self):
        """A folder outside the job holding an answer of the id the tests use, mode 0755: (folder, its listing)."""
        folder = self.root / 'elsewhere'
        folder.mkdir(exist_ok=True)
        (folder / 'a1b2c3d4e5f6.answer').write_text('not the job\'s\n')
        folder.chmod(0o755)
        return folder, lambda: (folder.stat().st_mode & 0o777, {f.name: (f.stat().st_ino, f.read_text()) for f in folder.iterdir()})

    def test_an_asks_link_is_not_followed_and_the_answer_still_goes(self):
        folder, listing = self.outside()
        before = listing()
        (self.job / 'asks').symlink_to(folder)
        code, out = self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres', ident='a1b2c3d4e5f6')
        self.assertEqual(code, 0, out)
        self.assertIn('ANSWER Which db?: postgres', self.state()['terminals']['t1']['sent'][-1])
        self.terminal('t1', status={'state': 'blocked', 'kind': 'permission'})
        self.shape(send_error={'t1': 'blocked'})
        code, out = self.quiet(owner_.ask_now, self.job, 'Again?', [], 'echo mysql', ident='a1b2c3d4e5f6')
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith(f'FAILED {LEAD} (hc send: t1 is blocked)'), out)
        self.assertEqual(listing(), before)  # nothing made, replaced or chmodded there

    def test_an_asks_file_does_not_stop_the_answer(self):
        (self.job / 'asks').write_text('a file\n')
        asked = self.root / 'asked'
        code, out = self.quiet(owner_.ask_now, self.job, 'Which db?', [], f'sh -c "touch {asked}; echo postgres"', ident='a1b2c3d4e5f6')
        self.assertEqual((code, asked.exists()), (0, True), out)
        self.assertIn('ANSWER Which db?: postgres', self.state()['terminals']['t1']['sent'][-1])
        self.assertEqual((self.job / 'asks').read_text(), 'a file\n')

    def test_a_folder_swapped_for_a_link_while_the_owner_thinks_changes_nothing(self):
        folder, listing = self.outside()
        before, real, pin = listing(), self.job / 'asks.real', owner_.pin_asks

        def pinned_then_swapped(job):
            fd = pin(job)
            (self.job / 'asks').rename(real)
            (self.job / 'asks').symlink_to(folder)
            return fd
        self.terminal('t1', status={'state': 'blocked', 'kind': 'permission'})
        self.shape(send_error={'t1': 'blocked'})
        with mock.patch.object(owner_, 'pin_asks', pinned_then_swapped):
            self.assertEqual(self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres', ident='a1b2c3d4e5f6')[0], 1)
        self.assertIn('ANSWER Which db?: postgres', (real / 'a1b2c3d4e5f6.answer').read_text())
        self.assertEqual(listing(), before)

    def test_keeping_leaves_no_descriptor_open(self):
        def descriptors():
            return len(os.listdir('/dev/fd'))
        keep = owner_.keep

        def failing(pin, name, text):  # writing fails inside keep only, after the temporary file is open (os.fdopen too, the
            # review's case: whatever wraps the descriptor, nothing may lose it)
            with mock.patch.object(owner_.os, 'write', side_effect=OSError('disk full')), \
                    mock.patch.object(owner_.os, 'fdopen', side_effect=OSError('no wrapper')):
                return keep(pin, name, text)
        for blocked in (True, False):
            self.shape(send_error={'t1': 'blocked'} if blocked else {})
            self.terminal('t1', status={'state': 'blocked' if blocked else 'idle'})
            for fails in (True, False):
                with self.subTest(blocked=blocked, fails=fails):
                    before = descriptors()
                    with mock.patch.object(owner_, 'keep', failing if fails else keep):
                        code, out = self.quiet(owner_.ask_now, self.job, 'Which db?', [], 'echo postgres', ident='a1b2c3d4e5f6')
                    self.assertEqual((descriptors(), code), (before, 1 if blocked else 0), out)
                    self.assertEqual('kept in' in out, blocked and not fails)
                    self.assertFalse([f for f in (self.job / 'asks').iterdir() if f.name.startswith('.')])  # no temporary file

    def test_approve_gate_for_a_bot_and_post_and_finish(self):
        (self.job / 'owner').write_text('alpha\n')
        self.quiet(owner_.ask_gate, self.job, 'Merge PR #3', SHA, 3)
        gate = json.loads(next((self.job / 'gates').glob('*.json')).read_text())
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=True), self.assertRaises(PermissionError) as refused:
            owner_.approve_gate(self.job, gate['gate'], SHA, 'owner', owner_.gate_digest(gate))
        self.assertIn('Herdr Core', str(refused.exception))
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            self.assertIn('APPROVED', self.quiet(owner_.approve_gate, self.job, gate['gate'], SHA, 'owner in chat', owner_.gate_digest(gate))[1])
        self.assertIn('APPROVED', self.quiet(owner_.gate_ok, self.job, gate['gate'], SHA)[1])
        self.assertIn('POSTED 001 to alpha', self.quiet(owner_.post, self.job, 'PLAN READY')[1])
        self.assertIn('FINISHED', self.quiet(owner_.finish, self.job, 'done')[1])
        events = [json.loads(p.read_text())['payload'] for p in (self.root / 'queue/queue').glob('*') if not p.name.startswith('.')]
        self.assertTrue(events)
        key = job_.job_key(self.job)
        for event in events:
            self.assertEqual((event['workspace'], event['lead_pane']), (key, f'hc:{key}/t1'))
        self.assertFalse((self.events / 'jobs' / key).exists())

    def test_the_cli_routes(self):
        for verb in ('hook', '_deliver', '_wake'):
            args = ('hook', 'claude-stop', self.job, '--agent', 'x') if verb == 'hook' else (verb, self.job)
            self.assertEqual(self.cli(*args).returncode, 0, verb)
        relay, _ = self.core_job()
        for verb in ('next', 'tree', 'snapshot', 'reopen', 'close'):
            result = self.cli(verb, relay)
            self.assertEqual(result.returncode, 2, verb)
            self.assertEqual(len(result.stderr.strip().splitlines()), 1, verb)
        self.assertEqual(self.cli('tree', self.job).returncode, 0)


class FrontDoor(NativeCase):
    """new --core --front-door: a chat outside Herdr and Core is the owner's only contact. The lead posts to
    <job>/outbox, stampede wait hands each item to the chat, and answers, approve and approve-gate reach the lead
    through Core (hc send), never an inbox file."""

    def setUp(self):
        super().setUp()
        self.started(front=True, review=True)

    def item(self, n):
        return (self.job / 'outbox' / f'{n:03d}.md').read_text()

    def answer_line(self, n):
        """The command an outbox item says to run, as the chat runs it (shlex), without the trailing no line."""
        return shlex.split(self.item(n).split('Answer with: ', 1)[1].split('   (a no:', 1)[0])

    def heard(self):
        return self.state()['terminals']['t1']['sent']

    def test_new_writes_the_file_and_a_brief_with_no_card_and_the_plan_posted(self):
        self.assertTrue((self.job / 'front-door').is_file())
        brief = (self.job / 'briefs' / (LEAD + '.md')).read_text()
        for said in ('talks only to the chat that started this job', f'post {self.job} "PLAN READY: <one line>" --file',
                     'reaches no one from a Core terminal', 'Core types the answer into this terminal',
                     'posted to the chat with its approve line', 'Post your report first', 'gate-ok'):
            self.assertIn(said, brief)
        self.assertNotIn('.answer', brief)  # a front door's answer comes by tell, which keeps nothing
        self.assertFalse({chr(0x2013), chr(0x2014)} & set(brief))

    def test_new_refuses_it_with_relay_and_for_a_bot(self):
        for kw, env, says in (({'relay': True}, {}, 'drop --relay'), ({}, {'HERDR_EVENTS_OWNER': 'alpha'}, 'a bot relays its own jobs')):
            super().setUp()  # a fresh scratch each
            with mock.patch.dict(os.environ, env), self.assertRaises(ValueError) as refused:
                self.new(front=True, **kw)
            self.assertIn(says, str(refused.exception))
            self.assertFalse(self.job.exists(), 'nothing is made')
            self.assertEqual(self.runs(), [])
        result = self.cli('new', '--core', '--relay', '--front-door', '--file', self.root / 'ask.md', '--cwd', self.repo)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    def test_post_ask_gate_and_finish_write_outbox_items_and_wait_hands_them_on(self):
        self.assertIn('POSTED 001 for the front door to relay', self.quiet(owner_.post, self.job, 'PLAN READY: two helpers')[1])
        ident, out = self.quiet(owner_.ask, self.job, 'Which db?', ['postgres', 'sqlite'])
        self.assertIn('posted to the front door as outbox 002', out)
        self.assertIn('Core types the answer into your terminal', out)
        self.assertNotIn('inbox', out)
        self.quiet(owner_.ask_gate, self.job, 'Merge PR #3', SHA, 3)
        self.assertFalse((self.job / 'asks').exists(), 'no phone card')
        code, out = self.quiet(owner_.wait, self.job, 5, 0)
        self.assertEqual(code, 0)
        for said in ('# 001 post', '# 002 question', '- postgres', '# 003 gate', 'approve-gate'):
            self.assertIn(said, out)
        self.assertEqual(self.quiet(owner_.wait, self.job, 0, 0)[0], 3, 'each item once, then a timeout')
        self.assertIn('TIMEOUT', self.quiet(owner_.wait, self.job, 0, 0)[1])
        self.quiet(owner_.finish, self.job, 'all done')
        self.assertIn('# 004 done', self.item(4))
        self.assertEqual(self.queue_events(), [], 'no bot hears a front-door job')

    def queue_events(self):
        return list((self.root / 'queue/queue').glob('*.json')) if (self.root / 'queue/queue').is_dir() else []

    def test_an_answer_and_approve_reach_the_lead_through_core(self):
        ident, _ = self.quiet(owner_.ask, self.job, 'Which db?', [])
        argv = self.answer_line(1)
        self.assertEqual(argv[:4], ['fleet-job', 'tell', str(self.job), 'lead'])
        code, out = self.quiet(owner_.tell, self.job, 'lead', argv[4].replace('<their words>', 'postgres'))
        self.assertEqual((code, out.strip()), (0, f'SUBMITTED {LEAD} (t1)'))
        self.assertEqual(self.heard()[-1], f'ANSWER {ident} Which db?: postgres')
        self.assertFalse((self.job / 'inbox').exists(), 'no inbox file on Core')
        (self.job / 'plan.md').write_text('two helpers\n')
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False), self.assertRaises(PermissionError):
            owner_.approve(self.job, 'owner')  # not posted yet
        self.quiet(owner_.post, self.job, 'PLAN READY', [str(self.job / 'plan.md')])
        self.quiet(owner_.wait, self.job, 5, 0)
        item = max(p.stem for p in (self.job / 'outbox').glob('[0-9]*.md'))
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=True), self.assertRaises(PermissionError):
            owner_.approve(self.job, 'owner', item)  # the lead's own approve
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            self.quiet(owner_.approve, self.job, "owner in desktop chat: 'go'", item)
        self.assertIn('Start the helpers the plan names', self.heard()[-1])
        self.assertEqual(self.quiet(owner_.require_approval, self.job)[0], None)

    def test_the_gate_loop_opens_only_on_the_chat_s_approve_gate(self):
        self.quiet(owner_.ask_gate, self.job, 'Merge PR #3', SHA, 3)
        ident = next((self.job / 'gates').glob('*.json')).stem
        self.assertEqual(owner_.load_gate(self.job, ident)['route'], 'front-door')
        self.quiet(owner_.wait, self.job, 5, 0)
        argv = self.answer_line(1)
        self.assertEqual(argv[1:3], ['approve-gate', str(self.job)])
        self.quiet(owner_.tell, self.job, 'lead', 'yes')  # typed into the lead: never a yes
        with self.assertRaises(PermissionError):
            owner_.gate_ok(self.job, ident, SHA)
        by = argv[-1].replace('<chat>: <their exact words>', "desktop chat: 'merge it'")
        inside = self.cli(*argv[1:-1], by, env={'HC_TERMINAL_ID': 't9'})  # from a Core terminal
        self.assertEqual(inside.returncode, 2)
        self.assertIn("an agent's own say-so never counts", inside.stderr)
        self.assertFalse((self.job / 'gates' / (ident + '.approved')).exists())
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            flags = dict(zip(argv[4::2], argv[5::2]))
            self.assertIn('APPROVED', self.quiet(owner_.approve_gate, self.job, ident, flags['--sha'], by, flags['--digest'])[1])
        self.assertIn(f'GATE {ident} APPROVED by owner in desktop chat', self.heard()[-1])
        self.assertIn('APPROVED', self.quiet(owner_.gate_ok, self.job, ident, SHA)[1])

    def test_wait_says_blocked_with_the_screen_and_lead_gone(self):
        self.terminal('t1', status={'state': 'blocked', 'kind': 'permission'}, screen='Allow this command?\n  1. Yes\n')
        code, out = self.quiet(owner_.wait, self.job, 5, 0)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(f'BLOCKED {LEAD}: permission. Core says it waits at a dialog in its terminal t1'), out)
        self.assertIn('Allow this command?', out)
        self.assertNotIn('BLOCKED_ON_CARD', out)
        self.terminal('t1', status={'state': 'idle'})
        self.assertEqual(self.quiet(owner_.wait, self.job, 0, 0)[0], 3)
        self.terminal('t1', state='finished', reason='killed', status=None)
        code, out = self.quiet(owner_.wait, self.job, 5, 0)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(f'LEAD_GONE {LEAD}: Herdr Core holds no live lead'), out)
        self.shape(ls_error='unavailable')  # Core does not answer: no news, not gone
        self.assertEqual(self.quiet(owner_.wait, self.job, 0, 0)[0], 3)


class Timeouts(NativeCase):
    """Review round 2, B2: every hc call of a native command is timed by its own job's timeouts.hc_call, whatever the
    process targeted before (a fresh command targets nothing; one process may serve two jobs)."""

    def connect_timeouts(self, call, *args):
        reply = subprocess.CompletedProcess([], 0, '{"jsonrpc":"2.0","result":{"terminals":[]}}', '')
        with mock.patch.object(subprocess, 'run', return_value=reply) as run:
            self.quiet(call, *args)
        return [c.kwargs.get('timeout') for c in run.call_args_list if 'connect' in c.args[0]]

    def test_post_and_finish_in_a_fresh_command_use_the_jobs_timeout(self):
        (self.repo / '.stampede.toml').write_text('timeouts.hc_call = 1\n')
        with mock.patch.dict(os.environ, {'HERDR_EVENTS_OWNER': 'alpha'}):
            self.started()
        for call, args in ((owner_.post, (self.job, 'a post')), (owner_.finish, (self.job, 'all done'))):
            with self.subTest(call=call.__name__), mock.patch.object(hcapi_, 'TARGET', []):
                found = self.connect_timeouts(call, *args)
                self.assertTrue(found, 'it lists Core')
                self.assertEqual(set(found), {1})

    def test_two_jobs_in_one_process_each_use_their_own(self):
        (self.repo / '.stampede.toml').write_text('timeouts.hc_call = 2\n')
        first = self.started()
        self.setUp()
        (self.repo / '.stampede.toml').write_text('timeouts.hc_call = 9\n')
        second = self.started()
        with mock.patch.object(hcapi_, 'TARGET', [first]):
            self.assertEqual((hcapi_.hc_call(), hcapi_.hc_call(second)), (2, 9), 'no job given: the targeted one')
            self.assertEqual(set(self.connect_timeouts(native_.caller_ids, second)), {9})
            self.assertEqual(set(self.connect_timeouts(native_.lead_alive, second)), {9})
            self.assertEqual(set(self.connect_timeouts(native_.tree, first)), {2})

    def test_a_front_door_job_saves_its_settings_and_wait_reads_them(self):
        (self.repo / '.stampede.toml').write_text('[timeouts]\nwait = 0\nhc_call = 4\n')
        self.started(front=True)
        saved = json.loads((self.job / 'settings.json').read_text())
        self.assertEqual((saved['values']['timeouts.wait'], saved['sources']['timeouts.wait']), (0, 'repo'))
        (self.repo / '.stampede.toml').unlink()  # the job keeps what it saved
        with mock.patch.object(hcapi_, 'TARGET', []):
            code, out = self.quiet(owner_.wait, self.job)
        self.assertEqual(code, 3)
        self.assertIn('after 0s;', out)
        self.assertEqual(hcapi_.hc_call(self.job), 4)

    TIMED = {'hc': {'job', 'limit'}, 'listing': {'job', 'seconds'}, 'hc_call': {'job'}, 'core_env': {'timeout'},
             'core_hold': {'timeout'}, 'hc_version': {'timeout'}, 'typing_guard': {'timeout'}, 'typing_unsafe': {'timeout'},
             'send_limit': {'timeout'}}  # each call that reaches Core, and the argument that times it
    UNTIMED = {  # (module, function, call): a call that truly has neither, each the last resort for a caller outside
        ('hcapi', 'core_env', 'hc_call'),     # core_env(timeout=None): timeout or hc_call(), for a caller outside the package
        ('hcapi', 'hc_version', 'hc_call'),   # the same in hc_version
    }

    def test_every_call_that_reaches_core_is_timed_by_its_job(self):
        """By construction: every call in the package of hc, listing, hc_call or a helper that runs hc passes its job or
        an explicit timeout (by keyword, or listing's and hc_call's first argument), so none can read another job's
        timeout or the default. The fallback to target()'s job is only for callers outside the package (UNTIMED)."""
        import ast
        bad, allowed = [], set()
        for path in sorted((SCRIPTS / 'stampede').glob('*.py')):
            for fn in [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)]:
                for call in [c for c in ast.walk(fn) if isinstance(c, ast.Call)]:
                    name = getattr(call.func, 'attr', getattr(call.func, 'id', ''))
                    if name not in self.TIMED:
                        continue
                    given = {k.arg for k in call.keywords} | ({'job'} if name in ('listing', 'hc_call') and call.args else set())
                    if name == 'send_limit' and len(call.args) > 1 or given & self.TIMED[name]:
                        continue
                    if (path.stem, fn.name, name) in self.UNTIMED:
                        allowed.add((path.stem, fn.name, name))
                        continue
                    bad.append(f'{path.name}:{call.lineno} {fn.name} calls {name} with no job or timeout')
        self.assertEqual(bad, [])
        self.assertEqual(allowed, self.UNTIMED, 'an entry that no longer matches a call goes')

    def test_a_codex_front_door_new_times_its_preflight_with_the_jobs_timeout(self):
        """Review round 3: new with a Codex lead asks Core for its version and environment before the job folder exists;
        those calls take the timeouts.hc_call just resolved, whatever this process targeted before."""
        (self.repo / '.stampede.toml').write_text('timeouts.hc_call = 1\n[lead]\nkind = "codex"\n')
        real = subprocess.run
        seen = []

        def run(argv, *args, **kw):
            seen.append((Path(str(argv[0])).name, argv[1] if len(argv) > 1 else '', kw.get('timeout')))
            return real(argv, *args, **kw)
        other = self.root / 'other-job'
        other.mkdir()
        (other / 'settings.json').write_text(json.dumps({'values': {'timeouts.hc_call': 7}, 'sources': {'timeouts.hc_call': 'user'}}))
        for targeted in ([], [other]):
            with self.subTest(targeted=targeted), mock.patch.object(hcapi_, 'TARGET', list(targeted)), \
                    mock.patch.object(subprocess, 'run', run):
                seen.clear()
                hcapi_.typing_unsafe(timeout=1)
                self.assertTrue(seen)
                self.assertEqual({t for _, _, t in seen}, {1}, seen)
        (self.repo / '.stampede.toml').write_text('timeouts.hc_call = 1\n')  # and the real new, with its preflight
        with mock.patch.object(hcapi_, 'TARGET', [other]), mock.patch.object(subprocess, 'run', run), \
                mock.patch.object(hcapi_, 'typing_unsafe', wraps=hcapi_.typing_unsafe) as preflight:
            seen.clear()
            self.new(front=True, kind='codex')
        self.assertEqual(preflight.call_args.kwargs, {'timeout': 1})
        self.assertEqual({t for _, verb, t in seen if verb in ('exec', '--version', '--core-version')}, {1}, seen)

class Fake(CoreCase):
    def test_a_parent_from_parent_or_the_caller_and_its_end_ends_its_branch(self):
        hcapi_.hc('run', '--bg', '--no-parent', '--name', 'a', '--', 'x')
        hcapi_.hc('run', '--bg', '--parent', 'a', '--name', 'b', '--', 'x')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            hcapi_.hc('run', '--bg', '--name', 'c', '--', 'x')
            hcapi_.hc('run', '--bg', '--outlive-parent', '--name', 'd', '--', 'x')
        self.assertEqual([hcapi_.hc('get', t)['parent'] for t in ('t1', 't2', 't3', 't4')], [None, 't1', 't2', 't2'])
        hcapi_.hc('kill', 't1')
        self.assertEqual([hcapi_.hc('get', t)['state'] for t in ('t1', 't2', 't3', 't4')], ['finished', 'finished', 'finished', 'live'])
        self.assertEqual({t['address'] for t in native_.listing(self.job)}, {'t1', 't2', 't3', 't4'})


class Record(NativeCase):
    def nodes(self):
        return json.loads((self.job / 'tree.json').read_text())['nodes']

    def test_the_record_s_three_files_at_new_and_after_a_start(self):
        job = self.started()
        for name in ('tree.json', 'REOPEN.md', 'reopen.sh'):
            self.assertTrue((job / name).is_file(), name)
        self.assertTrue(os.access(job / 'reopen.sh', os.X_OK))
        self.assertIn(f'reopen {job}', (job / 'reopen.sh').read_text())
        self.assertNotIn('build-api', (job / 'REOPEN.md').read_text())
        self.start('build-api')
        self.assertIn('| build-api | helper | ' + LEAD + ' | claude |', (job / 'REOPEN.md').read_text())

    def test_a_fork_s_record_is_what_a_reopen_needs(self):
        sid = '12345678-1234-1234-1234-123456789abc'
        self.started(fork=sid)
        self.assertIn('--fork-session', self.runs()[0])
        argv = self.nodes()[LEAD]['argv']
        self.assertNotIn('--fork-session', argv)
        self.assertNotIn(sid, argv)
        self.assertIn('--session-id', argv)

    def test_a_snapshot_with_a_plain_child_a_finished_node_and_a_gone_node(self):
        self.started()
        self.start('build-api')
        self.start('watch-ci', 'make', 'watch')
        self.add_terminal('t4', name='ci-wait', parent='t2', labels={}, status=None, argv=['make', 'test'])
        self.terminal('t3', state='finished', exit_code=3, reason='exited', status=None)
        self.terminal('t2', labels={**self.state()['terminals']['t2']['labels'], 'stampede.kind': 'codex'})
        native_.record(self.job, 'old-one', role='helper', kind='claude', state='live')
        session = self.nodes()['build-api']['session']
        code, out = self.quiet(native_.snapshot, self.job)
        self.assertEqual((code, out.strip()), (0, str(self.job / 'tree.json')))
        nodes = self.nodes()
        self.assertEqual((nodes['ci-wait']['role'], nodes['ci-wait']['argv'], nodes['ci-wait']['parent']), ('plain', ['make', 'test'], 'build-api'))
        self.assertEqual((nodes['watch-ci']['state'], nodes['watch-ci']['exit_code'], nodes['watch-ci']['reason']), ('finished', 3, 'exited'))
        self.assertEqual(nodes['old-one']['state'], 'gone')
        self.assertEqual((nodes['build-api']['kind'], nodes['build-api']['session'], nodes['build-api']['address']), ('claude', session, 't2'))
        self.assertIn('ci-wait', (self.job / 'REOPEN.md').read_text())
        self.shape(ls_error='unavailable')
        self.assertEqual(self.cli('snapshot', self.job).returncode, 1)

    def test_herdr_reopen_snapshot_hands_a_native_job_to_fleet_job_snapshot(self):
        self.started()
        self.start('build-api')
        hcapi_.hc('kill', 't2')
        script = SCRIPTS.parent.parent / 'grokbot-stampede/scripts/herdr-reopen-snapshot'
        done = subprocess.run([str(script), job_.job_key(self.job), str(self.job)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.nodes()['build-api']['state'], 'finished')
        self.shape(ls_error='unavailable')
        self.assertNotEqual(subprocess.run([str(script), job_.job_key(self.job), str(self.job)], capture_output=True).returncode, 0)

    def test_finish_refreshes_the_record_and_never_fails_for_it(self):
        self.started()
        self.start('build-api')
        hcapi_.hc('kill', 't2')
        self.quiet(owner_.finish, self.job, 'done')
        self.assertEqual(self.nodes()['build-api']['state'], 'finished')
        self.shape(ls_error='unavailable')
        (self.job / 'finished').unlink()
        self.assertIn('FINISHED', self.quiet(owner_.finish, self.job, 'done again')[1])


class ReopenPolicy(NativeCase):
    def test_a_restart_left_in_the_queue_checks_live_policy_at_next(self):
        self.started(max_helpers=1)
        code, out = self.start('build-waiting', model='claude-sonnet-5-5', effort='medium')
        self.assertEqual(code, 0, out)
        self.terminal('t2', state='finished')
        code, out = self.start('build-blocker', model='claude-opus-5-5', effort='medium')
        self.assertEqual(code, 0, out)
        reopened = self.cli('reopen', self.job)
        self.assertEqual(reopened.returncode, 0, reopened.stdout + reopened.stderr)
        self.assertIn('QUEUED build-waiting', reopened.stdout)
        (_, request), = native_.queued(self.job)
        self.assertTrue(request['place'])
        config = self.root / 'home/.config/stampede/config.toml'
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text('[workers]\nforbid = ["claude-sonnet-5-5"]\n')
        self.terminal('t3', state='finished')
        before = self.runs()
        got = self.cli('next', self.job)
        self.assertEqual(got.returncode, 1, got.stdout + got.stderr)
        self.assertIn('FAILED build-waiting (build-waiting may not run on claude-sonnet-5-5 (workers.forbid))', got.stdout)
        self.assertEqual(self.runs(), before)
        self.assertEqual(native_.queued(self.job), [])

    def test_reopen_refuses_before_starting_any_agent_or_queuing_a_restart(self):
        self.started()
        code, out = self.start('build-api', model='claude-sonnet-5-5', effort='medium')
        self.assertEqual(code, 0, out)
        before = self.runs()
        config = self.root / 'home/.config/stampede/config.toml'
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text('[lead]\nallow = ["claude-fable-5-2"]\n')
        got = self.cli('reopen', self.job)
        self.assertEqual(got.returncode, 0, got.stderr)  # live lead is outside the list
        hcapi_.hc('kill', 't1')
        for text, who, rule in (
                ('[lead]\nallow = ["claude-fable-5-2"]\n', LEAD, 'lead.allow'),
                ('[lead]\nallow = ["claude-opus-5-5"]\n[workers]\nmax_effort = "low"\n', 'build-api', 'workers.max_effort')):
            config.write_text(text)
            for flags in ((), ('--fresh',)):
                with self.subTest(who=who, flags=flags):
                    got = self.cli('reopen', self.job, *flags)
                    self.assertEqual(got.returncode, 2, got.stdout + got.stderr)
                    self.assertEqual(got.stdout, '')
                    self.assertTrue(got.stderr.startswith(f'REFUSED {who}: '), got.stderr)
                    self.assertIn(rule, got.stderr)
                    self.assertEqual(self.runs(), before)
                    self.assertEqual(native_.queued(self.job), [])
        config.write_text('[lead]\nallow = ["claude-opus-5-5"]\n[workers]\nmax_effort = "medium"\n')
        got = self.cli('reopen', self.job, '--fresh')
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn('STARTED build-api', got.stdout)


class Reopen(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()
        self.start('build-api')                       # t2, claude, its session file exists
        self.start('build-ui', kind='codex')          # t3
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('deep')                        # t4, under build-api
        self.start('watch-ci', 'make', 'watch')       # t5, a program
        self.add_terminal('t6', name='ci-wait', parent='t1', labels={}, status=None, argv=['make', 'test'], die_with_parent=True)
        self.quiet(native_.snapshot, self.job)
        self.nodes = json.loads((self.job / 'tree.json').read_text())['nodes']
        folder = self.root / 'home/.claude/projects/x'
        folder.mkdir(parents=True)
        (folder / (self.nodes['build-api']['session'] + '.jsonl')).write_text('{}\n')
        hcapi_.hc('kill', 't1')                           # the whole tree ends with the lead
        self.before = len(self.runs())

    def reopen(self, *flags):
        return self.quiet(native_.reopen, self.job, '--fresh' in flags, '--prompt' in flags, '--rerun-programs' in flags)

    def run_of(self, name):
        return next(r for r in self.runs()[self.before:] if self.labels(r).get('stampede.agent') == name)

    def test_parents_first_each_under_its_parent_s_new_address(self):
        code, out = self.reopen()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines(), [f'STARTED {LEAD} (t7)', f'STARTED build-api (t8) under {LEAD}',
                                            'SKIPPED build-ui (codex keeps no session to resume: --fresh starts it again with its brief)',
                                            'SKIPPED watch-ci (a program: --rerun-programs runs it again)',
                                            'SKIPPED ci-wait (a plain child: run it again if still needed: make test)',
                                            'STARTED deep (t9) under build-api'])   # its session never ran: through the queue, after the walk
        lead, api, deep = (self.run_of(n) for n in (LEAD, 'build-api', 'deep'))
        self.assertIn('--no-parent', lead)
        self.assertEqual(self.option(lead, '--session-id'), self.nodes[LEAD]['session'])   # no session file: it never ran
        self.assertTrue(self.program(lead)[-1].startswith(f'You are {LEAD}.'))
        self.assertEqual((self.option(api, '--parent'), self.option(api, '--resume')), ('t7', self.nodes['build-api']['session']))
        self.assertNotIn('--session-id', api)
        self.assertNotIn('You are', self.program(api)[-1])
        self.assertEqual(self.labels(api)['stampede.resumed'], '1')
        self.assertEqual(self.option(deep, '--parent'), 't8')
        self.assertIn('Your parent is build-api at t8', self.program(deep)[-1])
        self.assertEqual(self.labels(deep)['herdr.tab'], self.nodes['deep']['tab'])
        self.assertIn('You were reopened', self.state()['terminals']['t7']['sent'][-1])
        self.assertEqual(self.state()['terminals']['t8']['sent'], [])
        code, out = self.reopen()
        self.assertEqual(len(self.runs()), self.before + 3)
        self.assertEqual(sorted(row.split()[0] for row in out.splitlines()), ['LIVE'] * 3 + ['SKIPPED'] * 3)

    def test_prompt_and_fresh(self):
        self.reopen('--prompt')
        self.assertIn(f'Your parent is {LEAD} at t7', self.state()['terminals']['t8']['sent'][-1])
        self.setUp()
        self.reopen('--fresh')
        api = self.run_of('build-api')
        self.assertNotIn('--resume', api)
        self.assertNotEqual(self.option(api, '--session-id'), self.nodes['build-api']['session'])

    def test_programs_run_again_only_with_the_flag_and_never_after_exit_0(self):
        self.assertIn('STARTED watch-ci', self.reopen('--rerun-programs')[1])
        self.assertEqual(self.program(self.run_of('watch-ci')), ['make', 'watch'])
        self.setUp()
        native_.record(self.job, 'watch-ci', state='finished', exit_code=0)
        self.assertIn('DONE watch-ci (exited 0)', self.reopen('--rerun-programs')[1])

    def test_tree_after_reopen_shows_a_skipped_helper_as_ended(self):
        self.reopen()
        code, out = self.quiet(native_.tree, self.job)
        self.assertEqual(code, 0, out)
        row = next(line for line in out.splitlines() if line.strip().startswith('watch-ci (t5)'))
        self.assertNotIn('live', row.split())
        self.assertEqual(sum(line.strip().startswith('build-api ') for line in out.splitlines()), 1)  # its old terminal is not shown again

    def test_a_failed_parent_s_children_are_skipped(self):
        self.shape(run_error={'build-api': 'spawn_failed'})
        code, out = self.reopen()
        self.assertEqual(code, 1)
        self.assertIn('FAILED build-api (', out)
        self.assertIn('SKIPPED deep: its parent build-api is not running', out)

    def test_the_marker_and_tag_come_back_and_closed_goes_and_a_finished_job_gets_neither(self):
        key = job_.job_key(self.job)
        (self.job / 'owner').write_text('alpha\n')
        (self.events / 'jobs' / key).unlink()
        (self.job / 'closed').write_text('x\n')
        self.reopen()
        self.assertTrue((self.events / 'jobs' / key).is_file())
        self.assertIn('owner=alpha', (self.events / 'owners' / key).read_text())
        self.assertFalse((self.job / 'closed').exists())
        self.setUp()
        key = job_.job_key(self.job)
        (self.job / 'finished').write_text('done\n')
        (self.events / 'jobs' / key).unlink()
        self.reopen()
        self.assertFalse((self.events / 'jobs' / key).exists())

    def test_a_resumed_idle_agent_holds_no_place_under_the_cap(self):
        self.reopen()
        (self.job / 'max-helpers').write_text('1\n')   # build-api (resumed, idle) does not count; deep does
        self.assertIn('QUEUED', self.start('more')[1])
        (self.job / 'max-helpers').write_text('2\n')
        self.assertIn('STARTED more', self.quiet(native_.next_, self.job)[1])


class ReopenedLead(NativeCase):
    """A lost lead whose terminal Core kept: a shell with the lead's labels at its old address, which no command takes
    for the lead after a reopen."""

    def setUp(self):
        super().setUp()
        self.started()
        self.terminal('t1', status=None, argv=['/bin/zsh'])
        self.assertEqual(self.quiet(native_.reopen, self.job, False, False, False)[0], 0)

    def test_every_command_follows_the_new_lead_and_kills_nothing(self):
        key = job_.core_key(self.job)
        self.assertEqual(native_.lead_of(key, native_.listing(self.job))['address'], 't2')
        self.assertEqual(native_.caller_ids(self.job)['lead_pane'], f'hc:{key}/t2')
        self.assertTrue(native_.lead_alive(self.job))
        self.quiet(native_.snapshot, self.job)
        self.assertEqual(json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD]['address'], 't2')
        self.terminal('t2', status={'state': 'blocked', 'kind': 'permission'}, screen='Allow this command?\n')
        self.assertEqual(native_.lead_blocked(self.job)[:2], ('permission', 't2'))
        code, out = self.quiet(owner_.wait, self.job, 5, 0)
        self.assertTrue(out.startswith(f'BLOCKED {LEAD}: permission. Core says it waits at a dialog in its terminal t2'), out)
        self.terminal('t2', state='finished', reason='killed', status=None)
        self.assertFalse(native_.lead_alive(self.job))
        code, out = self.quiet(owner_.wait, self.job, 5, 0)
        self.assertTrue(out.startswith(f'LEAD_GONE {LEAD}: Herdr Core holds no live lead'), out)
        self.assertEqual(self.state()['terminals']['t1']['state'], 'live')
        self.assertFalse(self.calls('kill') + self.calls('rm'))
        self.quiet(native_.snapshot, self.job)  # the finished new lead is still the lead's node, never the shell
        node = json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD]
        self.assertEqual((node['address'], node['state']), ('t2', 'finished'))

    def test_tree_shows_the_shell_as_a_plain_terminal_and_one_lead(self):
        self.start('build-api')                                                   # t3, under the new lead t2
        self.terminal('t3', argv=['/bin/zsh'], status=None)                       # the helper lost too: a shell in its place
        code, out = self.quiet(native_.tree, self.job)
        self.assertEqual(code, 0, out)
        lines = [line.strip() for line in out.splitlines()[1:]]
        self.assertEqual([line for line in lines if line.startswith(LEAD)], [f'{LEAD} (t2) lead claude idle tab main pane 1'])
        self.assertIn(f"t1 (t1) plain shell live tab main pane 1 left in {LEAD}'s place", lines)
        self.assertIn("t3 (t3) plain shell live tab main pane 2 left in build-api's place", lines)
        self.assertFalse([line for line in lines if line.startswith('build-api')])
        nodes = json.loads(self.quiet(native_.tree, self.job, True)[1])['nodes']
        self.assertEqual([(n['name'], n['address'], n['role'], n['kind'], n['shell_of']) for n in nodes if n['kind'] != 'claude'],
                         [('t3', 't3', 'plain', 'shell', 'build-api'), ('t1', 't1', 'plain', 'shell', LEAD)])
        self.assertEqual([n['address'] for n in nodes if n['name'] == LEAD], ['t2'])

    def test_a_job_with_only_a_shell_for_its_lead_has_no_lead(self):
        hcapi_.hc('kill', 't2')
        hcapi_.hc('rm', 't2')
        code, out = self.quiet(native_.tree, self.job)
        self.assertEqual(code, 1, out)
        self.assertFalse(native_.lead_alive(self.job))
        self.assertIn(f"t1 (t1) plain shell live tab main pane 1 left in {LEAD}'s place", out)
        self.assertTrue(out.splitlines()[-1].startswith('NO LEAD: Herdr Core holds no lead of '), out)

    def test_close_ends_the_new_lead_its_helpers_and_the_shell(self):
        self.start('build-api')
        code, out = self.quiet(native_.close, self.job)
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(out.splitlines()), sorted([f'CLOSED {LEAD} (t1)', 'CLOSED build-api (t3)', f'CLOSED {LEAD} (t2)']))
        self.assertEqual(self.state()['terminals'], {})


class Selection(NativeCase):
    """Two terminals carrying one agent's labels (tA, then tB), in every pair of forms: which is the agent (lead_of,
    lead_alive, lead_blocked, caller_ids, the record's node; a shell never counts, the first live one wins) and what close
    ends (as main does). In a helper row the lead is t1, live and idle, so only the node and close vary."""
    FORMS = {'live': {'status': {'state': 'blocked', 'kind': 'permission'}}, 'finished': {'state': 'finished', 'status': None},
             'shell': {'argv': ['/bin/zsh'], 'status': None, 'keep': False}, 'kept': {'argv': ['/bin/zsh'], 'status': None, 'keep': True},
             'noargv': {'argv': [], 'status': {'state': 'blocked', 'kind': 'permission'}}, 'gone': None}
    # (lead_of, lead_alive, lead_blocked, caller_ids' terminal, node, closed by close <job>, by close <job> <name>; ! refused)
    TABLE = {
        'lead live live': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead live finished': ('tA', True, 'tA', 'tA', 'tA live', 'tA', 'tA'),
        'lead live shell': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead live kept': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead live noargv': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead live gone': ('tA', True, 'tA', 'tA', 'tA live', 'tA', 'tA'),
        'lead finished live': ('tB', True, 'tB', 'tB', 'tB live', 'tB', 'tB'),
        'lead finished finished': ('tB', False, None, None, 'tB finished', 'tB', 'tB'),
        'lead finished shell': ('tA', False, None, None, 'tA finished', 'tB', 'tB'),
        'lead finished kept': ('tA', False, None, None, 'tA finished', 'tB', 'tB'),
        'lead finished noargv': ('tB', True, 'tB', 'tB', 'tB live', 'tB', 'tB'),
        'lead finished gone': ('tA', False, None, None, 'tA finished', 'tA', 'tA'),
        'lead shell live': ('tB', True, 'tB', 'tB', 'tB live', 'tA tB', 'tA tB'),
        'lead shell finished': ('tB', False, None, None, 'tB finished', 'tA', 'tA'),
        'lead shell shell': (None, False, None, None, 'gone', 'tA tB', 'tA tB'),
        'lead shell kept': (None, False, None, None, 'gone', 'tA tB', 'tA tB'),
        'lead shell noargv': ('tB', True, 'tB', 'tB', 'tB live', 'tA tB', 'tA tB'),
        'lead shell gone': (None, False, None, None, 'gone', 'tA', 'tA'),
        'lead kept live': ('tB', True, 'tB', 'tB', 'tB live', 'tA tB', 'tA tB'),
        'lead kept finished': ('tB', False, None, None, 'tB finished', 'tA', 'tA'),
        'lead kept shell': (None, False, None, None, 'gone', 'tA tB', 'tA tB'),
        'lead kept kept': (None, False, None, None, 'gone', 'tA tB', 'tA tB'),
        'lead kept noargv': ('tB', True, 'tB', 'tB', 'tB live', 'tA tB', 'tA tB'),
        'lead kept gone': (None, False, None, None, 'gone', 'tA', 'tA'),
        'lead noargv live': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead noargv finished': ('tA', True, 'tA', 'tA', 'tA live', 'tA', 'tA'),
        'lead noargv shell': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead noargv kept': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead noargv noargv': ('tA', True, 'tA', 'tA', 'tA live', 'tA tB', 'tA tB'),
        'lead noargv gone': ('tA', True, 'tA', 'tA', 'tA live', 'tA', 'tA'),
        'lead gone live': ('tB', True, 'tB', 'tB', 'tB live', 'tB', 'tB'),
        'lead gone finished': ('tB', False, None, None, 'tB finished', 'tB', 'tB'),
        'lead gone shell': (None, False, None, None, 'gone', 'tB', 'tB'),
        'lead gone kept': (None, False, None, None, 'gone', 'tB', 'tB'),
        'lead gone noargv': ('tB', True, 'tB', 'tB', 'tB live', 'tB', 'tB'),
        'lead gone gone': (None, False, None, None, 'gone', '!', '!'),
        'helper live live': ('tA live', 't1 tA tB', 'tA'),
        'helper live finished': ('tA live', 't1 tA tB', 'tA'),
        'helper live shell': ('tA live', 't1 tA tB', 'tA'),
        'helper live kept': ('tA live', 't1 tA tB', 'tA'),
        'helper live noargv': ('tA live', 't1 tA tB', 'tA'),
        'helper live gone': ('tA live', 't1 tA', 'tA'),
        'helper finished live': ('tB live', 't1 tA tB', 'tB'),
        'helper finished finished': ('tB finished', 't1 tA tB', 'tB'),
        'helper finished shell': ('tA finished', 't1 tA tB', 'tB'),
        'helper finished kept': ('tA finished', 't1 tA tB', 'tB'),
        'helper finished noargv': ('tB live', 't1 tA tB', 'tB'),
        'helper finished gone': ('tA finished', 't1 tA', 'tA'),
        'helper shell live': ('tB live', 't1 tA tB', 'tA'),
        'helper shell finished': ('tB finished', 't1 tA tB', 'tA'),
        'helper shell shell': ('gone', 't1 tA tB', 'tA'),
        'helper shell kept': ('gone', 't1 tA tB', 'tA'),
        'helper shell noargv': ('tB live', 't1 tA tB', 'tA'),
        'helper shell gone': ('gone', 't1 tA', 'tA'),
        'helper kept live': ('tB live', 't1 tA tB', 'tA'),
        'helper kept finished': ('tB finished', 't1 tA tB', 'tA'),
        'helper kept shell': ('gone', 't1 tA tB', 'tA'),
        'helper kept kept': ('gone', 't1 tA tB', 'tA'),
        'helper kept noargv': ('tB live', 't1 tA tB', 'tA'),
        'helper kept gone': ('gone', 't1 tA', 'tA'),
        'helper noargv live': ('tA live', 't1 tA tB', 'tA'),
        'helper noargv finished': ('tA live', 't1 tA tB', 'tA'),
        'helper noargv shell': ('tA live', 't1 tA tB', 'tA'),
        'helper noargv kept': ('tA live', 't1 tA tB', 'tA'),
        'helper noargv noargv': ('tA live', 't1 tA tB', 'tA'),
        'helper noargv gone': ('tA live', 't1 tA', 'tA'),
        'helper gone live': ('tB live', 't1 tB', 'tB'),
        'helper gone finished': ('tB finished', 't1 tB', 'tB'),
        'helper gone shell': ('gone', 't1 tB', 'tB'),
        'helper gone kept': ('gone', 't1 tB', 'tB'),
        'helper gone noargv': ('tB live', 't1 tB', 'tB'),
        'helper gone gone': ('gone', 't1', '!'),
    }

    def cells(self, who, a, b):
        saved, record = self.state(), (self.job / 'tree.json').read_text()
        state = json.loads(json.dumps(saved))
        base = state['terminals']['t1' if who == 'lead' else 't2']
        state['terminals'] = {k: v for k, v in state['terminals'].items() if who == 'helper' and k == 't1'}
        for address, form in (('tA', self.FORMS[a]), ('tB', self.FORMS[b])):
            if form is not None:
                state['terminals'][address] = {**json.loads(json.dumps(base)), 'address': address, **form}
        with self.core_file() as path:
            path.write_text(json.dumps(state))
        lead, blocked = native_.lead_of(job_.core_key(self.job), native_.listing(self.job)), native_.lead_blocked(self.job)
        name, terminals = LEAD if who == 'lead' else 'build-api', native_.listing(self.job)
        rows = [r for r in json.JSONDecoder().raw_decode(self.quiet(native_.tree, self.job, True)[1])[0]['nodes'] if r['address'] in ('tA', 'tB')]
        shells = {t['address'] for t in terminals if hcapi_.shelled(t)}
        self.assertFalse([r for r in rows if r['name'] == name and r['address'] in shells])  # a shell is never the agent's row
        self.assertTrue(all((r['name'], r['kind'], r['shell_of']) == (r['address'], 'shell', name) for r in rows if r['address'] in shells))
        if shells:
            self.assertLessEqual(sum(r['name'] == name for r in rows), 1)
        self.quiet(native_.snapshot, self.job)
        node = json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD if who == 'lead' else 'build-api']
        got = [lead and lead['address'], native_.lead_alive(self.job), blocked and blocked[1],
               native_.caller_ids(self.job).get('lead_pane', '').split('/')[-1] or None,
               node['state'] if node['state'] == 'gone' else f"{node['address']} {node['state']}"]
        for name in (None, LEAD if who == 'lead' else 'build-api'):
            with self.core_file() as path:
                path.write_text(json.dumps(state))
            try:
                code, said = self.quiet(native_.close, self.job, name)
                self.assertEqual(code, 0, said)
                got.append(' '.join(sorted(line.split('(')[1].split(')')[0] for line in said.splitlines() if line.startswith('CLOSED'))))
            except ValueError:
                got.append('!')
        with self.core_file() as path:
            path.write_text(json.dumps(saved))
        (self.job / 'tree.json').write_text(record)
        with contextlib.suppress(FileNotFoundError):
            (self.job / 'closed').unlink()
        return tuple(got[4:] if who == 'helper' else got)

    def test_every_pair_of_forms(self):
        self.started()
        for who in ('lead', 'helper'):
            if who == 'helper':
                self.start('build-api')
            for a in self.FORMS:
                for b in self.FORMS:
                    with self.subTest(who=who, pair=(a, b)), mock.patch.object(native_, 'LEAVE_FOR', 0):
                        self.assertEqual(self.cells(who, a, b), self.TABLE[f'{who} {a} {b}'])

    def test_a_finished_helper_whose_shell_has_a_live_child_is_closed_with_it(self):
        self.started()
        self.start('build-api')                                                   # t2, then a shell in its place at t3
        self.add_terminal('t3', **{k: v for k, v in self.state()['terminals']['t2'].items() if k not in ('address', 'sent')})
        self.terminal('t2', state='finished', status=None)
        self.terminal('t3', argv=['/bin/zsh'], status=None)
        self.add_terminal('t4', name='still-running', parent='t3', argv=['make', 'test'])
        code, out = self.quiet(native_.close, self.job, 'build-api')
        self.assertEqual((code, out.splitlines()), (0, ['CLOSED still-running (t4)', 'CLOSED build-api (t3)']))


class NoWorkByItself(NativeCase):
    """A reopen never hands out work by itself (R1, R3), and an uncertain start is never lost or doubled (R2)."""
    def running(self):
        return sum(native_.running(t) for t in self.state()['terminals'].values())

    def waiting(self):
        return [r['name'] for _, r in native_.queued(self.job)]

    def reopen(self, *flags):
        return self.quiet(native_.reopen, self.job, '--fresh' in flags, '--prompt' in flags, '--rerun-programs' in flags)

    def test_r1_reopen_keeps_the_cap(self):
        self.started(max_helpers=1)
        self.start('a', kind='codex')
        self.terminal('t2', status={'state': 'done'}, turn=1)
        self.start('b', kind='codex')
        hcapi_.hc('kill', 't1')
        code, out = self.reopen()
        self.assertIn('SKIPPED a (codex keeps no session to resume: --fresh starts it again with its brief)', out)
        self.assertEqual((self.running(), self.waiting()), (0, []))
        code, out = self.reopen('--fresh')
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[1:], [f'STARTED a (t5) under {LEAD}', 'QUEUED b (1 running, cap 1)'])
        self.assertEqual((self.running(), self.waiting()), (1, ['b']))
        self.assertIn(f'Your parent is {LEAD} at t4', self.program(self.runs()[-1])[-1])

    def test_r2_a_start_that_timed_out_but_began_is_adopted_and_holds_its_place(self):
        self.started(max_helpers=1)
        for name in ('a', 'b', 'c'):
            self.start(name)
        self.terminal('t2', status={'state': 'done'}, turn=1)
        self.shape(run_error={'b': 'timeout'}, spawn_also=True)
        code, out = self.quiet(native_.next_, self.job)
        self.assertEqual(out.splitlines(), [f'STARTED b (t3) under {LEAD}', 'WAITING 1 queued (1 running, cap 1)'])
        self.assertEqual((code, self.running(), self.waiting()), (0, 1, ['c']))
        node = json.loads((self.job / 'tree.json').read_text())['nodes']['b']
        self.assertEqual((node['address'], node['session']), ('t3', self.state()['terminals']['t3']['labels']['stampede.session']))

    def test_r3_a_finished_job_reopens_for_reading_only(self):
        self.started(max_helpers=1)
        self.start('a', kind='codex')
        self.quiet(owner_.finish, self.job, 'accepted')
        hcapi_.hc('kill', 't1')
        before = len(self.runs())
        code, out = self.reopen()
        self.assertEqual(len(self.runs()), before)
        self.assertIn(f'SKIPPED {LEAD} (the job is finished, and its Claude session never ran', out)
        self.assertIn(f'SKIPPED a: its parent {LEAD} is not running', out)
        folder = self.root / 'home/.claude/projects/x'
        folder.mkdir(parents=True)
        session = json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD]['session']
        (folder / (session + '.jsonl')).write_text('{}\n')
        code, out = self.reopen('--prompt')
        lead = self.runs()[-1]
        self.assertEqual((len(self.runs()), self.option(lead, '--resume')), (before + 1, session))
        self.assertNotIn('Read ', self.program(lead)[-1])
        self.assertIn('SKIPPED a (the job is finished, and codex keeps no session to resume)', out)
        self.assertIn('reopened for reading: the job is finished', self.state()['terminals']['t3']['sent'][-1])
        self.assertEqual(self.waiting(), [])

    def test_the_refusals_on_a_finished_job(self):
        self.started()
        (self.job / 'finished').write_text('done\n')
        for flag in ('--fresh', '--rerun-programs'):
            done = self.cli('reopen', self.job, flag)
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertIn('reopens for reading only', done.stderr)

    def test_r5_a_finished_job_never_runs_its_queue(self):
        self.started(max_helpers=1)
        self.start('a', kind='codex')
        self.start('b', kind='codex')
        self.quiet(owner_.finish, self.job, 'accepted')
        self.terminal('t2', status={'state': 'done'}, turn=1)
        before = len(self.runs())
        code, out = self.reopen()
        self.assertEqual((code, len(self.runs()), self.waiting()), (0, before, ['b']))
        self.assertEqual(out.splitlines(), ['SKIPPED b (the job is finished: its queued start stays in the queue)',
                                            f'LIVE {LEAD} (t1)', 'LIVE a (t2)'])
        for verb in (('next', self.job), ('start', self.job, 'c', '--kind', 'claude')):
            done = self.cli(*verb)
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertIn('the job is finished: it starts no helper', done.stderr)
        self.assertEqual((len(self.runs()), self.waiting()), (before, ['b']))

    def test_fresh_and_rerun_programs_go_through_the_cap(self):
        self.started()
        self.start('build-api')
        self.start('build-ui', kind='codex')
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('deep')
        self.start('watch-ci', 'make', 'watch')
        (self.job / 'max-helpers').write_text('1\n')
        hcapi_.hc('kill', 't1')
        code, out = self.reopen('--fresh', '--rerun-programs')
        self.assertEqual(out.splitlines(), [f'STARTED {LEAD} (t6)', f'STARTED build-api (t7) under {LEAD}',
                                            'QUEUED build-ui (1 running, cap 1)', 'QUEUED deep (1 running, cap 1)',
                                            'QUEUED watch-ci (1 running, cap 1)'])
        self.terminal('t7', status={'state': 'done'}, turn=1)
        self.assertIn('STARTED build-ui (t8) under', self.quiet(native_.next_, self.job)[1])
        self.terminal('t8', status={'state': 'done'}, turn=1)
        _, out = self.quiet(native_.next_, self.job)
        self.assertIn('STARTED deep (t9) under build-api', out)
        self.assertIn('Your parent is build-api at t7', self.program(self.runs()[-1])[-1])

    def test_a_child_whose_parent_still_waits_is_left_waiting_then_started_after_it(self):
        self.started()
        queue = self.job / 'queue'
        queue.mkdir(exist_ok=True)
        for stamp, name, parent in ((1, 'child', 'p'), (2, 'p', LEAD)):
            request = dict(name=name, kind='claude', brief=str(self.brief(self.job, name)), model=None, effort=None, cwd=str(self.repo),
                           tab=None, parent=parent, outlive=False, program=[], yolo=False, report=str(self.job / 'reports' / name))
            (queue / f'{stamp}-{name}.json').write_text(json.dumps(request))
        _, out = self.quiet(native_.next_, self.job)
        self.assertEqual(out.splitlines(), [f'STARTED p (t2) under {LEAD}', 'WAITING 1 queued (1 running, cap 12)'])
        self.assertEqual(self.quiet(native_.next_, self.job)[1].strip(), 'STARTED child (t3) under p')

    def test_a_request_whose_terminal_already_lives_is_adopted(self):
        self.started()
        (self.job / 'max-helpers').write_text('1\n')
        self.start('h0')
        self.start('h1')
        self.terminal('t2', status={'state': 'done'}, turn=1)
        self.add_terminal('t9', parent='t1', labels={'stampede.job': job_.job_key(self.job), 'stampede.role': 'helper',
                                                     'stampede.agent': 'h1', 'stampede.kind': 'claude', 'herdr.tab': 'main'})
        before = len(self.runs())
        _, out = self.quiet(native_.next_, self.job)
        self.assertEqual(out.strip(), f'STARTED h1 (t9) under {LEAD}')
        self.assertEqual((len(self.runs()), self.waiting()), (before, []))

    def test_core_silent_after_a_failed_run_keeps_the_request(self):
        self.started()
        (self.job / 'max-helpers').write_text('1\n')
        self.start('h0')
        self.start('h1')
        self.start('h2')
        self.terminal('t2', status={'state': 'done'}, turn=1)
        self.shape(run_error={'h1': 'timeout'}, lookup_error='timeout')
        code, out = self.quiet(native_.next_, self.job)
        self.assertEqual(code, 1)
        self.assertIn('UNKNOWN h1: ', out)
        self.assertIn('run stampede next once Herdr Core answers', out)
        self.assertNotIn('h2', out)
        self.assertEqual(self.waiting(), ['h1', 'h2'])


class Close(NativeCase):
    def setUp(self):
        super().setUp()
        self.shape(on_run={'build-api': {'leaves': 1}, 'deep': {'status': {'state': 'working'}}})
        patch = mock.patch.object(native_, 'LEAVE_FOR', 3)   # the lead stays idle: it is killed after this long
        patch.start()
        self.addCleanup(patch.stop)
        self.started()
        self.start('build-api')                                    # t2, idle, leaves 1 s after /exit
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't2'}):
            self.start('deep', kind='codex')                       # t3, working
        self.add_terminal('t4', name='ci-wait', parent='t3', labels={}, status=None, die_with_parent=True)

    def test_the_whole_job_closes_deepest_first_politely_when_idle(self):
        code, out = self.quiet(native_.close, self.job)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines(), ['CLOSED ci-wait (t4)', 'CLOSED deep (t3)', 'CLOSED build-api (t2)', f'CLOSED {LEAD} (t1)'])
        self.assertEqual([c[-1] for c in self.calls('rm')], ['t4', 't3', 't2', 't1'])
        killed = [c[-1] for c in self.calls('kill')]
        self.assertNotIn('t2', killed)                             # it was given its time and left on /exit
        self.assertEqual((self.state()['terminals'].get('t2'), [c for c in self.calls('get') if c[-1] == 't2'] != []), (None, True))
        self.assertIn('t3', killed)                                # working: killed
        self.assertIn('t1', killed)                                # idle but stayed: killed after the wait
        self.assertEqual(self.calls('keys')[0][2:], ['t2', '/', 'e', 'x', 'i', 't', 'enter'])
        self.assertTrue((self.job / 'closed').is_file())
        nodes = json.loads((self.job / 'tree.json').read_text())['nodes']
        self.assertFalse({nodes[n]['state'] for n in (LEAD, 'build-api', 'deep')} & {'closed'})   # put away, not closed for good

    def test_an_idle_agent_leaves_by_itself_with_exit_0(self):
        self.terminal('t3', status={'state': 'idle'}, leaves=1)
        self.quiet(native_.close, self.job, 'deep')
        self.assertNotIn('t3', [c[-1] for c in self.calls('kill')])

    def test_a_helper_closed_by_name_stays_closed_at_reopen_and_a_whole_close_does_not(self):
        self.quiet(native_.close, self.job, 'build-api')
        nodes = json.loads((self.job / 'tree.json').read_text())['nodes']
        self.assertEqual((nodes['build-api']['state'], nodes['deep']['state']), ('closed', 'closed'))
        hcapi_.hc('kill', 't1')
        before = len(self.calls('run'))
        code, out = self.quiet(native_.reopen, self.job)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines(), [f'STARTED {LEAD} (t5)', 'DONE build-api (closed)', 'DONE deep (closed)'])
        self.assertEqual(len(self.calls('run')), before + 1)
        self.quiet(native_.close, self.job)
        _, out = self.quiet(native_.reopen, self.job)
        self.assertIn(f'STARTED {LEAD}', out)
        self.assertIn('DONE build-api (closed)', out)

    def test_a_helper_s_subtree_and_the_refusal_from_inside(self):
        with mock.patch.dict(os.environ, {'HC_TERMINAL_ID': 't3'}), self.assertRaises(ValueError):
            native_.close(self.job, 'build-api')
        result = self.cli('close', self.job, 'lead', env={'HC_TERMINAL_ID': 't1'})
        self.assertEqual((result.returncode, len(result.stderr.strip().splitlines())), (2, 1))
        _, out = self.quiet(native_.close, self.job, 'build-api')
        self.assertEqual(out.splitlines(), ['CLOSED ci-wait (t4)', 'CLOSED deep (t3)', 'CLOSED build-api (t2)'])
        self.assertFalse((self.job / 'closed').exists())
        self.assertEqual(self.state()['terminals']['t1']['state'], 'live')

    def test_a_whole_job_close_from_any_of_its_own_terminals_is_refused(self):
        for terminal in ('t1', 't2', 't3', 't4'):
            result = self.cli('close', self.job, env={'HC_TERMINAL_ID': terminal})
            self.assertEqual(result.returncode, 2, terminal)
            self.assertIn('close lead-fix-login-bug from outside its tree', result.stderr)
        self.assertEqual(self.calls('rm') + self.calls('kill'), [])

    def test_a_terminal_without_the_job_s_key_is_never_closed(self):
        self.add_terminal('t8', name='owner-shell', labels={})                                           # nobody's
        self.add_terminal('t9', labels={'stampede.job': 'hc-000000000000', 'stampede.agent': 'build-api',
                                        'stampede.role': 'helper'})                                   # another job's build-api
        self.quiet(native_.close, self.job, 'build-api')
        self.quiet(native_.close, self.job)
        touched = {c[-1] for c in self.calls('rm') + self.calls('kill') + self.calls('keys')} | \
                  {c[2] for c in self.calls('keys')}
        self.assertFalse({'t8', 't9'} & touched)
        self.assertEqual([self.state()['terminals'][t]['state'] for t in ('t8', 't9')], ['live', 'live'])

    def test_r7_another_job_s_terminal_under_this_job_stays_with_its_branch_and_its_ancestors(self):
        self.add_terminal('t9', parent='t2', labels={'stampede.job': 'hc-000000000000', 'stampede.agent': 'build-api',
                                                     'stampede.role': 'helper'})  # another job's, under build-api
        self.add_terminal('t10', name='its-log', parent='t9', labels={})
        code, out = self.quiet(native_.close, self.job, 'build-api')
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines(), ["SKIPPED build-api (t9): it carries another job's key (hc-000000000000); this job "
                                            'closes only its own terminals, so it and its branch stay',
                                            'SKIPPED build-api (t2): a terminal of another job runs under it',
                                            'CLOSED ci-wait (t4)', 'CLOSED deep (t3)'])
        touched = {c[-1] for c in self.calls('rm') + self.calls('kill')} | {c[2] for c in self.calls('keys')}
        self.assertEqual(touched & {'t2', 't9', 't10'}, set())
        code, out = self.quiet(native_.close, self.job)
        self.assertEqual(code, 1)
        self.assertIn(f'SKIPPED {LEAD} (t1): a terminal of another job runs under it', out)
        self.assertFalse((self.job / 'closed').exists(), 'a job still running is not put away')
        self.assertEqual({self.state()['terminals'][t]['state'] for t in ('t1', 't2', 't9', 't10')}, {'live'})

    def test_a_terminal_core_refuses_is_failed_and_the_rest_go_on(self):
        self.shape(get_error={'t3': 'unavailable'})
        code, out = self.quiet(native_.close, self.job)
        self.assertEqual(code, 1)
        self.assertIn('FAILED deep (', out)
        self.assertIn(f'CLOSED {LEAD} (t1)', out)



class Outlived(NativeCase):
    """A terminal that outlived a dead lead (Core sets parent once) is still the job's."""

    def setUp(self):
        super().setUp()
        self.started()
        self.start('keeper', 'sleep', '900', outlive=True)        # t2, under t1, outlives it
        self.add_terminal('t3', name='keeper-log', parent='t2', labels={}, status=None)
        hcapi_.hc('kill', 't1')
        self.quiet(native_.reopen, self.job)                  # the lead is t4; keeper still names t1

    def test_tree_snapshot_the_cap_and_close_take_it(self):
        self.assertEqual(self.state()['terminals']['t2']['parent'], 't1')
        _, out = self.quiet(native_.tree, self.job)
        self.assertIn(f'    keeper (t2) helper program idle tab main pane 2 outlived {LEAD}', out.splitlines())
        self.assertIn('      keeper-log (t3) plain - live tab -', out.splitlines())
        shown = json.loads(self.quiet(native_.tree, self.job, True)[1])
        self.assertEqual([(n['name'], n['depth'], n['outlived']) for n in shown['nodes']][1:],
                         [('keeper', 1, LEAD), ('keeper-log', 2, None)])
        self.quiet(native_.snapshot, self.job)
        nodes = json.loads((self.job / 'tree.json').read_text())['nodes']
        self.assertEqual((nodes['keeper']['state'], nodes['keeper']['address']), ('live', 't2'))
        (self.job / 'max-helpers').write_text('1\n')
        self.assertIn('QUEUED more (1 running, cap 1)', self.start('more', 'sleep', '1')[1])
        (self.job / 'queue').joinpath('dropped').mkdir(exist_ok=True)
        for path in (self.job / 'queue').glob('*.json'):
            path.unlink()
        _, out = self.quiet(native_.close, self.job)
        self.assertEqual(out.splitlines(), ['CLOSED keeper-log (t3)', 'CLOSED keeper (t2)', f'CLOSED {LEAD} (t4)'])


class AnyLead(NativeCase):
    """A lead of any CLI on a native job (docs/CORE-NATIVE.md, A lead of any CLI): its row's flags and its first prompt,
    its brief pointer typed when its CLI takes none, STARTED with one line when Core shows it no status, no Esc but
    Claude's, and tell, reopen and close for it."""
    MCP = (Path(__file__).resolve().parent / 'fixtures/claude-2.1.352/mcp-one-w120.txt').read_text()

    def setUp(self):
        super().setUp()
        (self.bin / 'kimi').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'kimi').chmod(0o755)
        for patch in (mock.patch.dict(leads_.ROWS, {'kimi': leads_.Lead('kimi', ('-y',), '-m', leave=('/', 'e', 'x', 'i', 't', 'enter'))}),
                      mock.patch.object(hcapi_, 'STILL', 0)):
            patch.start()
            self.addCleanup(patch.stop)

    def silent(self, **kw):
        """new with a Kimi lead (no first prompt) whose terminal reports no status and shows a still screen."""
        self.shape(on_run={LEAD: {'status': None, 'screen': 'kimi> \n', **kw}})
        return self.new(kind='kimi')

    def test_a_lead_with_no_first_prompt_and_no_status_is_started_and_typed_its_pointer(self):
        from stampede import settings as settings_
        with mock.patch.object(settings_, 'SETS', ['lead.kimi.args=["--thinking"]']):
            code, out = self.silent()
        self.assertEqual(code, 0, out)
        first, said, last = out.strip().splitlines()[-3:]
        self.assertEqual((first, last), (f'STARTED {LEAD} (t1)', f'{LEAD} {self.job}'))
        self.assertEqual(said, native_.blind('kimi'))
        (run,) = self.runs()
        program = self.program(run)
        self.assertEqual(program[program.index(str(self.bin / 'kimi')) + 1:], ['-y', '--thinking'], 'no pointer, nothing of Claude\'s')
        self.assertEqual(self.state()['terminals']['t1']['sent'], [f'You are {LEAD}. Read {self.job / "briefs" / LEAD}.md and do everything it says.'])
        self.assertNotIn('keys', self.state()['terminals']['t1'])
        node = json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD]
        self.assertEqual((node['kind'], node['typed'], node['argv'], node['session']), ('kimi', True, program, ''))
        brief = (self.job / 'briefs' / (LEAD + '.md')).read_text()
        self.assertIn('Core types no child\'s note into this terminal: to wait, run hc wait --children any --timeout 600', brief)
        self.assertFalse({chr(0x2013), chr(0x2014)} & set(brief))

    def test_json_carries_whether_core_sees_its_status(self):
        from stampede import out as out_
        ask = self.root / 'ask.md'
        ask.write_text('Fix the login bug\n')
        self.shape(on_run={LEAD: {'status': None, 'screen': 'kimi> \n'}})
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(io.StringIO()):
            out_.as_json('new', lambda: cli_.new(str(ask), None, core=True, cwd=str(self.repo), kind='kimi'))
        result = json.loads(shown.getvalue())
        self.assertEqual((result['status'], result['reports_status']), ('STARTED', False), result)

    def test_a_lead_core_shows_idle_gets_its_pointer_and_the_usual_lines(self):
        self.shape(on_run={LEAD: {'screen': 'kimi> \n'}})
        code, out = self.new(kind='kimi')
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().splitlines()[-2:], [f'STARTED {LEAD} (t1)', f'{LEAD} {self.job}'])
        self.assertEqual(len(self.state()['terminals']['t1']['sent']), 1)

    def test_no_lead_but_claude_gets_the_esc_whatever_its_screen_reads(self):
        for kind, row in (('kimi', None), ('grok', leads_.Lead('grok', first=()))):
            with self.subTest(kind=kind), mock.patch.dict(leads_.ROWS, {kind: row} if row else {}):
                self.setUp()
                (self.bin / 'grok').write_text('#!/bin/sh\nexit 0\n')
                (self.bin / 'grok').chmod(0o755)
                self.shape(on_run={LEAD: {'screen': self.MCP}})
                code, out = self.new(kind=kind)
                self.assertEqual(code, 0, out)
                self.assertNotIn('keys', self.state()['terminals']['t1'])
                self.assertNotIn('MCP', out)
        self.setUp()
        self.shape(on_run={LEAD: {'screen': self.MCP}})
        self.assertEqual(self.new(kind='codex')[0], 0)
        self.assertNotIn('keys', self.state()['terminals']['t1'])
        self.assertFalse(self.calls('read'), 'a Codex screen is never read')

    def test_a_blocked_lead_is_blocked_and_keeps_its_pointer_for_later(self):
        self.shape(on_run={LEAD: {'status': {'state': 'blocked', 'kind': 'permission'}}})
        code, out = self.new(kind='kimi')
        self.assertEqual(code, 1, out)
        self.assertIn(f'BLOCKED {LEAD}: permission', out)
        self.assertIn('once it is ready: its CLI takes no first prompt, and it has not had it', out)
        self.assertEqual(self.state()['terminals']['t1']['sent'], [])

    def test_a_screen_that_never_stands_still_is_not_ready_and_a_working_lead_gets_no_line(self):
        reads = iter(range(10 ** 6))

        def hc(verb, *args, **kw):
            return {'state': 'live', 'status': None} if verb == 'get' else {'text': f'loading {next(reads)}'}
        with mock.patch.object(hcapi_, 'hc', side_effect=hc):
            self.assertFalse(hcapi_.ready(None, 't1', seconds=1))
            self.assertFalse(hcapi_.ready(None, 't1', seconds=0))
        self.shape(on_run={LEAD: {'status': {'state': 'working'}}})
        with mock.patch.object(hcapi_.time, 'sleep'):  # it works for all 30 s
            code, out = self.new(kind='kimi')
        self.assertEqual(code, 1, out)
        self.assertIn(f'NOT READY {LEAD}: working', out)
        self.assertEqual(self.state()['terminals']['t1']['sent'], [])

    def test_a_lead_with_its_first_prompt_and_no_status_is_started_while_its_screen_moves(self):
        row = leads_.Lead('kimi', ('-y',), '-m', first=('-i',))
        self.shape(on_run={LEAD: {'status': None, 'screen': 'kimi> \n'}})
        with mock.patch.dict(leads_.ROWS, {'kimi': row}), mock.patch.object(hcapi_, 'ready', return_value=False) as ready:
            code, out = self.new(kind='kimi')  # ready False: its screen never stood still in 30 s
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().splitlines()[-3:], [f'STARTED {LEAD} (t1)', native_.blind('kimi'), f'{LEAD} {self.job}'])
        self.assertEqual(ready.call_args.kwargs, {'working': True})
        self.assertEqual(self.state()['terminals']['t1']['sent'], [], 'its pointer is in its command')
        self.assertEqual(self.program(self.runs()[0])[-2:], ['-i', f'You are {LEAD}. Read {self.job / "briefs" / LEAD}.md and do everything it says.'])

    def test_a_lead_with_its_first_prompt_and_a_still_screen_is_started_with_a_word_on_a_dialog(self):
        self.shape(on_run={LEAD: {'status': None, 'screen': 'Trust this folder?\n'}})
        with mock.patch.dict(leads_.ROWS, {'kimi': leads_.Lead('kimi', first=('-i',))}):
            code, out = self.new(kind='kimi')
        self.assertEqual(code, 0, out)
        said = out.strip().splitlines()[-2]
        self.assertEqual(said, native_.blind('kimi', 't1'))
        self.assertTrue(said.endswith('it may sit at a dialog, so read it with hc read t1'), said)
        self.assertNotIn('dialog, so read', native_.blind('kimi'), 'a typed or moving lead keeps the plain line')

    def test_a_working_lead_with_its_first_prompt_is_started_at_once(self):
        with mock.patch.object(hcapi_, 'hc', return_value={'state': 'live', 'status': {'state': 'working'}}):
            self.assertTrue(hcapi_.ready(None, 't1', working=True))
            self.assertFalse(hcapi_.ready(None, 't1', seconds=0.6), 'a typed lead still waits for idle')
        self.shape(on_run={LEAD: {'status': {'state': 'working'}}})
        with mock.patch.dict(leads_.ROWS, {'kimi': leads_.Lead('kimi', first=())}), mock.patch.object(hcapi_.time, 'sleep') as slept:
            code, out = self.new(kind='kimi')
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip().splitlines()[-2:], [f'STARTED {LEAD} (t1)', f'{LEAD} {self.job}'])
        self.assertFalse(slept.called, 'no wait past the first look')

    def test_tell_alive_blocked_and_wait_for_a_lead_with_no_status(self):
        self.assertEqual(self.silent()[0], 0)
        code, out = self.quiet(native_.tell, self.job, 'lead', 'Hello')
        self.assertEqual((code, out.strip()), (0, f'SUBMITTED {LEAD} (t1)'))
        self.assertEqual(self.state()['terminals']['t1']['sent'][-1], 'Hello')
        self.assertTrue(native_.lead_alive(self.job))
        self.assertIsNone(native_.lead_blocked(self.job), 'Core cannot see a dialog of a lead that reports no status')
        self.assertEqual(self.quiet(native_.notify_lead, self.job, 'A note')[0], 0)

    def test_reopen_starts_it_fresh_and_types_its_pointer_with_the_reopen_note(self):
        self.assertEqual(self.silent()[0], 0)
        argv = json.loads((self.job / 'tree.json').read_text())['nodes'][LEAD]['argv']
        self.terminal('t1', state='finished', reason='killed', status=None)
        self.shape(on_run={LEAD: {'status': None, 'screen': 'kimi> \n'}})
        code, out = self.quiet(native_.reopen, self.job, False, False, False)
        self.assertEqual(code, 0, out)
        self.assertIn(f'STARTED {LEAD} (t2)', out)
        self.assertEqual(self.program(self.runs()[-1]), argv)
        (said,) = self.state()['terminals']['t2']['sent']
        self.assertTrue(said.startswith(f'You are {LEAD}. Read {self.job / "briefs" / LEAD}.md and do everything it says. [stampede] You were reopened'), said)

    def test_reopen_types_nothing_into_a_typed_lead_that_is_not_ready(self):
        self.assertEqual(self.silent()[0], 0)
        self.terminal('t1', state='finished', reason='killed', status=None)
        self.shape(on_run={LEAD: {'status': None, 'screen': 'kimi> \n'}})
        with mock.patch.object(hcapi_, 'ready', return_value=False):  # its screen never stood still in 30 s
            code, out = self.quiet(native_.reopen, self.job, False, False, False)
        self.assertEqual(code, 1, out)
        self.assertIn(f'STARTED {LEAD} (t2)', out)
        self.assertIn(f'NOT READY {LEAD}: its brief pointer was not typed', out)
        self.assertIn(f'stampede tell {self.job} lead "Read {self.job / "briefs" / LEAD}.md"', out)
        self.assertEqual(self.state()['terminals']['t2']['sent'], [], 'neither the pointer nor the reopen line')

    def test_reopen_types_nothing_into_a_typed_lead_core_shows_in_error_or_at_a_dialog(self):
        """The review's R5, at the recheck: hcapi.ready says only that it stopped starting, which blocked and error do too."""
        for state in ('error', 'blocked'):
            with self.subTest(state):
                self.setUp()
                self.assertEqual(self.silent()[0], 0)
                self.terminal('t1', state='finished', reason='killed', status=None)
                self.shape(on_run={LEAD: {'status': {'state': state}}})
                code, out = self.quiet(native_.reopen, self.job, False, False, False)
                self.assertEqual(code, 1, out)
                self.assertIn(f'NOT READY {LEAD}: its brief pointer was not typed', out)
                self.assertEqual(self.state()['terminals']['t2']['sent'], [], 'neither the pointer nor the reopen line')

    def test_close_asks_it_to_leave_with_its_row_s_keys_only_when_core_shows_it_idle(self):
        self.shape(on_run={LEAD: {'screen': 'kimi> \n', 'leaves': True}})
        self.assertEqual(self.new(kind='kimi')[0], 0)
        with mock.patch.object(native_, 'LEAVE_FOR', 3):
            code, out = self.quiet(native_.close, self.job)
        self.assertEqual((code, out.strip()), (0, f'CLOSED {LEAD} (t1)'))
        self.assertEqual(self.calls('keys')[0][2:], ['t1', '/', 'e', 'x', 'i', 't', 'enter'])
        self.assertFalse(self.calls('kill'))
        self.setUp()
        self.assertEqual(self.silent(leaves=True)[0], 0)
        with mock.patch.object(native_, 'LEAVE_FOR', 0):
            self.assertEqual(self.quiet(native_.close, self.job)[0], 0)
        self.assertFalse(self.calls('keys'), 'no keys into a lead whose status Core does not show')
        self.assertEqual([c[-1] for c in self.calls('kill')], ['t1'])


class Wording(NativeCase):
    def setUp(self):
        super().setUp()
        self.started()

    def test_a_helper_named_lead_is_refused_with_its_reason(self):
        with self.assertRaises(ValueError) as refused:
            self.start('lead')
        self.assertIn("lead names the job's lead", str(refused.exception))

    def test_ask_says_core_types_the_answer_into_the_terminal(self):
        with mock.patch.object(subprocess, 'Popen') as spawned, mock.patch.object(owner_, 'ASK_CMD', 'true'):
            spawned.return_value.pid = 1
            _, out = self.quiet(owner_.ask, self.job, 'Which db?', [])
        self.assertNotIn('inbox', out)
        self.assertIn("Core types the answer into the lead's terminal", out)
        (self.job / 'owner').write_text('alpha\n')
        _, out = self.quiet(owner_.ask, self.job, 'Which db?', [])
        self.assertNotIn('inbox', out)
        self.assertIn('Core types the answer into your terminal', out)


if __name__ == '__main__':
    unittest.main()
