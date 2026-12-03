"""The Rex backend (docs/REX.md, the spec in docs/superpowers/specs/2026-12-02-rex-backend-design.md): every rex call goes
to tests/fake_rex.py; nothing here starts a program or touches a real Rex."""
import argparse, contextlib, io, json, os, subprocess, sys, time, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_core import CoreCase, ROOT, SHA, git  # noqa: E402
from quiet import setUpModule, tearDownModule  # noqa: E402,F401
from stampede import cli as cli_, gates as gates_, herdrapi as herdrapi_, job as job_, rex as rex_, settings as settings_  # noqa: E402

FAKE_REX = ROOT / 'tests/fake_rex.py'
CODEX_EMPTY = '› Ask Codex to do anything\n\n  ? for shortcuts'
CODEX_DRAFT = '› my half-written draft\n\n  GPT model · ~/code\n            ⚠ 2 warnings · f2 to view'
CLAUDE_EMPTY_VT = '\x1b[2m──────\x1b[0m\n❯\x1b[1C\x1b[2mTry\x1b[1C"fix\x1b[1Clint"\x1b[0m\n\x1b[2m──────\x1b[0m'  # as Rex's vt capture
CLAUDE_DRAFT_VT = '\x1b[2m──────\x1b[0m\n❯\x1b[1Chalf\x1b[1Ctyped\n\x1b[2m──────\x1b[0m'


class RexCase(CoreCase):
    """CoreCase's scratch trust root, with a fake Rex on REX and every Rex marker of the real pane this may run in gone."""

    def setUp(self):
        super().setUp()
        self.rexdir = self.root / 'rex'
        (self.bin / 'rex').symlink_to(FAKE_REX)
        patch = mock.patch.dict(os.environ, {'REX': str(self.bin / 'rex'), 'FAKE_REX': str(self.rexdir)})
        patch.start()
        self.addCleanup(patch.stop)
        for name, value in (('START_WAIT', 1), ('SEND_WAIT', 1)):
            patch = mock.patch.object(rex_, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def rex_state(self):
        path = self.rexdir / 'state.json'
        return json.loads(path.read_text()) if path.is_file() else {'sessions': {}, 'blocks': {}}

    def rex_shape(self, **fields):
        self.rexdir.mkdir(exist_ok=True)
        (self.rexdir / 'state.json').write_text(json.dumps({**self.rex_state(), **fields}))

    def block(self, block, **fields):
        state = self.rex_state()
        state['blocks'][block].update(fields)
        self.rex_shape(**state)

    def rex_calls(self, verb=None):
        """Each call's argv after --autostart=false and the server it names (-S), if any."""
        rows = [row[2:] if row[:1] == ['-S'] else row for row in self.rex_argv()]
        return [row for row in rows if verb is None or row[0] == verb]

    def rex_argv(self):
        path = self.rexdir / 'calls'
        return [json.loads(row)[1:] for row in path.read_text().splitlines()] if path.is_file() else []

    def rex_servers(self):
        """(the server -S names, or '', and the verb) of each call."""
        return [(row[1], row[2]) if row[:1] == ['-S'] else ('', row[0]) for row in self.rex_argv()]

    def fake(self, *argv):
        return subprocess.run([str(self.bin / 'rex'), '--autostart=false', *argv], capture_output=True, text=True)

    def paned_job(self, kind='codex', screen=CODEX_EMPTY, records=({'state': 'idle', 'updated_at': 't1'},)):
        """A scratch job folder whose rex.json names a session with the lead and one worker, build-x, in tab main."""
        job = self.root / 'job'
        job.mkdir(exist_ok=True)
        lead = json.loads(self.fake('new', 'stampede-x', '-c', str(self.repo), '--window', 'lead', '--keep-open', '--json', '--',
                                    'claude').stdout)
        session = lead['session_id']
        made = json.loads(self.fake('run', '-s', session, '--label', 'build-x', '-c', str(self.repo), '--focus=false', '--json',
                                    '--', kind).stdout)
        worker = made['block_ids'][0]
        (job / 'rex.json').write_text(json.dumps({'session': session, 'tabs': {'lead': '', 'main': made['window_id']}, 'agents': {
            'lead-x': {'block': lead['initial_windows'][0]['block_ids'][0], 'tab': 'lead'}, 'build-x': {'block': worker, 'tab': 'main'}}}))
        self.block(worker, screen=screen, records=list(records))
        return job, session, worker


class FakeRex(RexCase):
    def test_a_lookup_is_scoped_to_its_session_and_no_server_is_exit_4(self):
        job, session, worker = self.paned_job()
        other = json.loads(self.fake('new', 'other', '-c', str(self.repo), '--json', '--', 'sh').stdout)['session_id']
        self.assertEqual(self.fake('do', rex_.STATUS, '-s', session, '-b', worker).returncode, 0)
        refused = self.fake('do', rex_.STATUS, '-s', other, '-b', worker)
        self.assertEqual((refused.returncode, refused.stderr.strip()), (3, 'Error: block target not found'))
        self.rex_shape(server=False)
        self.assertEqual(self.fake('ls').returncode, 4)
        with self.assertRaises(rex_.RexError) as raised:
            rex_.rex('ls')
        self.assertEqual((raised.exception.code, str(raised.exception)),
                         (4, 'Rex is not running: open the Rex app (stampede never starts its server)'))

    def test_a_named_server_is_passed_as_s_and_one_that_does_not_answer_is_named(self):
        self.rex_shape(servers={'ssh://box': 'host:box'})
        rex_.rex('ls', server='ssh://box')
        self.assertEqual(self.rex_servers()[-1], ('ssh://box', 'ls'))
        with self.assertRaises(rex_.RexError) as raised:
            rex_.rex('ls', server='ssh://elsewhere')
        self.assertEqual(raised.exception.code, 4)
        self.assertEqual(str(raised.exception), 'the Rex server at ssh://elsewhere does not answer (connecting to Rex server '
                                                'ssh://elsewhere: nothing answered); stampede never starts a server')
        with mock.patch.dict(os.environ, {'REX_SERVER': 'ssh://elsewhere'}):
            rex_.rex('ls', server='')  # this computer's own: a REX_SERVER in the environment is not read
            self.assertEqual(self.rex_servers()[-1], ('', 'ls'))
            with self.assertRaises(rex_.RexError, msg='no server recorded: Rex\'s own choice, as before') as raised:
                rex_.rex('ls')
            self.assertIn('connecting to Rex server ssh://elsewhere', str(raised.exception))

    def test_a_job_recorded_before_its_server_was_keeps_rexs_own_choice(self):
        job, session, worker = self.paned_job()  # a rex.json with no server key
        self.rex_shape(servers={'unix:///run/rex/other.sock': 'host:here'})
        with mock.patch.dict(os.environ, {'REX_SERVER': 'unix:///run/rex/other.sock'}):
            self.assertEqual(rex_.status(rex_.where(job, 'build-x')).get('state'), 'idle')
        record = json.loads((job / 'rex.json').read_text())
        (job / 'rex.json').write_text(json.dumps({**record, 'server': ''}))
        with mock.patch.dict(os.environ, {'REX_SERVER': 'ssh://elsewhere'}):
            self.assertEqual(rex_.status(rex_.where(job, 'build-x')).get('state'), 'idle', 'recorded: this computer\'s own')

    def test_a_missing_cli_names_rex(self):
        with mock.patch.dict(os.environ, {'REX': str(self.root / 'nowhere/rex')}), self.assertRaises(rex_.RexError) as raised:
            rex_.rex('ls')
        self.assertIn('set REX to it', str(raised.exception))


class Send(RexCase):
    """rex.send keeps every rule of herdr-send (spec: Telling an agent)."""

    def sent(self, worker):
        state = self.rex_state()['blocks'][worker]
        return state['sent'], state['keys']

    def test_an_idle_agent_with_an_empty_prompt_takes_the_line_and_it_counts_once_the_status_moves(self):
        job, session, worker = self.paned_job()
        self.rex_shape(on_enter={worker: [{'records': [{'state': 'working'}]}]})
        self.assertEqual(rex_.send(job, 'build-x', 'Check the path\nand the\x07 error', 'codex'), (True, 'SUBMITTED build-x'))
        self.assertEqual(self.sent(worker), (['Check the path and the  error'], ['enter']))
        self.assertTrue(all(session in call for call in self.rex_calls() if call[0] != 'new'), 'every call names the session')

    def test_a_new_done_counts_as_moved_and_a_status_that_never_moves_is_failed(self):
        job, session, worker = self.paned_job(records=({'state': 'done', 'updated_at': 't1'},))
        self.rex_shape(on_enter={worker: [{'records': [{'state': 'done', 'updated_at': 't2'}]}]})
        self.assertEqual(rex_.send(job, 'build-x', 'go', 'codex'), (True, 'SUBMITTED build-x'))
        self.assertEqual(rex_.send(job, 'build-x', 'again', 'codex'), (False, 'FAILED build-x (status before: done, now: done)'))

    def test_never_into_a_pane_with_no_agent_the_owners_focus_a_working_or_blocked_agent(self):
        job, session, worker = self.paned_job(records=())
        self.assertEqual(rex_.send(job, 'build-x', 'go', 'codex'),
                         (False, 'FAILED build-x (not a live agent: nothing in its pane reports a status)'))
        for record, why in (({'state': 'working'}, 'working: tell it after its turn'),
                            ({'state': 'blocked', 'kind': 'permission'}, 'blocked at a dialog: the owner answers it in Rex')):
            self.block(worker, records=[record])
            self.assertEqual(rex_.send(job, 'build-x', 'go', 'codex'), (False, f'FAILED build-x ({why})'))
        self.block(worker, records=[{'state': 'idle'}])
        state = self.rex_state()
        state['sessions'][session]['active_window'] = state['blocks'][worker]['window']
        state['sessions'][session]['windows'][state['blocks'][worker]['window']]['focused'] = worker
        self.rex_shape(**state)
        self.assertEqual(rex_.send(job, 'build-x', 'go', 'codex'), (False, 'FAILED build-x (the owner is focused on its pane)'))
        self.assertEqual(self.sent(worker), ([], []), 'nothing typed, no key')

    def test_a_draft_is_refused_and_never_cleared(self):
        for kind, draft in (('codex', CODEX_DRAFT), ('claude', CLAUDE_DRAFT_VT)):
            job, session, worker = self.paned_job(kind, draft)
            ok, line = rex_.send(job, 'build-x', 'go', kind)
            self.assertEqual((ok, line), (False, 'FAILED build-x (a draft is in its prompt, or a prompt stampede does not know: '
                                                 'stampede never clears one)'), kind)
            self.assertEqual(self.sent(worker), ([], []), 'no ctrl+c, nothing typed')

    def test_rex_vt_spaces_read_back_as_an_empty_claude_prompt(self):
        job, session, worker = self.paned_job('claude', CLAUDE_EMPTY_VT)
        self.rex_shape(on_enter={worker: [{'records': [{'state': 'working'}]}]})
        self.assertEqual(rex_.send(job, 'build-x', 'go', 'claude'), (True, 'SUBMITTED build-x'))

    def test_a_dropped_enter_is_pressed_once_more(self):
        job, session, worker = self.paned_job()
        self.rex_shape(on_send={worker: {'screen': '› Check the path\n\n  ? for shortcuts'}},
                       on_enter={worker: [{}, {'records': [{'state': 'working'}]}]})  # the first Enter is lost
        self.assertEqual(rex_.send(job, 'build-x', 'Check the path', 'codex'), (True, 'SUBMITTED build-x'))
        self.assertEqual(self.sent(worker)[1], ['enter', 'enter'])

    def test_a_dropped_enter_is_never_pressed_once_the_owner_looks_or_the_prompt_changed(self):
        for screen, change in (('› Check the path\n\n  ? for shortcuts', {'focused': True}),
                               ('› Check the path and my own words\n\n  ? for shortcuts', {})):
            job, session, worker = self.paned_job()
            self.rex_shape(on_send={worker: {'screen': screen}}, on_enter={worker: [change, {'records': [{'state': 'working'}]}]})
            ok, line = rex_.send(job, 'build-x', 'Check the path', 'codex')
            self.assertFalse(ok, line)
            self.assertEqual(self.sent(worker)[1], ['enter'], 'one Enter: the second would submit the owner\'s words')

    def test_exit_counts_once_the_record_is_gone(self):
        job, session, worker = self.paned_job()
        self.rex_shape(on_enter={worker: [{'records': []}]})
        self.assertEqual(rex_.send(job, 'build-x', '/exit', 'codex'), (True, 'SUBMITTED build-x (the agent exited)'))


class Inside(RexCase):
    """An agent in a Rex pane is inside, as one in a Herdr pane is: it can never approve its own gate."""

    def test_rex_block_is_an_agents_command_and_rex_server_alone_is_not(self):
        self.assertTrue(herdrapi_.inside_herdr({'REX_BLOCK': 'block:x'}, 1))
        self.assertFalse(herdrapi_.inside_herdr({'REX_SERVER': 'unix:///x.sock'}, 1), 'the CLI reads it anywhere')

    def test_a_rex_ancestor_is_an_agents_command(self):
        for n, name in enumerate(('rex', 'Rex')):
            box = self.root / f'ancestor{n}'  # apart: a Mac's disk may not tell rex from Rex
            box.mkdir()
            fake = box / name
            fake.symlink_to('/bin/bash')
            server = int(subprocess.run(['/bin/bash', '-c', '"$0" -c "sleep 30; true" >/dev/null 2>&1 & echo $!', str(fake)],
                                        capture_output=True, text=True, check=True).stdout)
            self.addCleanup(lambda p=server: subprocess.run(['pkill', '-P', str(p)], capture_output=True))
            self.addCleanup(lambda p=server: subprocess.run(['kill', str(p)], capture_output=True))
            deadline = time.time() + 10
            while not subprocess.run(['pgrep', '-P', str(server)], capture_output=True, text=True).stdout.strip():
                self.assertLess(time.time(), deadline, 'the fake server never started its child')
                time.sleep(0.05)
            child = int(subprocess.run(['pgrep', '-P', str(server)], capture_output=True, text=True).stdout.split()[0])
            self.assertTrue(herdrapi_.inside_herdr({}, child), name)


class JobCase(RexCase):
    """A job made by stampede new --rex, through the real command line in this process."""

    def cli(self, *argv, **env):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli_.main([str(a) for a in argv]) or 0
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def new(self, *flags, name='demo', **env):
        ask = self.root / 'ask.md'
        ask.write_text('Fix the login bug\n')
        return self.cli('new', '--rex', '--file', ask, '--cwd', self.repo, '--name', name, *flags, **env)

    def job_of(self, name='demo'):
        found = sorted((job_.jobs_root() / 'jobs').glob('*-' + name))
        return found[0] if found else None

    def made(self, *flags, name='demo', **env):
        code, out, err = self.new(*flags, name=name, **env)
        self.assertEqual(code, 0, out + err)
        return self.job_of(name)

    def agent_block(self, job, name):
        return rex_.load(job)['agents'][name]['block']


class New(JobCase):
    def test_from_outside_and_from_a_rex_pane_the_lead_starts_in_a_new_session_of_its_own(self):
        for n, env in enumerate(({}, {'REX_BLOCK': 'block:the-owners-own-pane'})):
            name = f'demo{n}'
            code, out, err = self.new(name=name, **env)
            self.assertEqual(code, 0, out + err)
            job = self.job_of(name)
            lines = out.strip().splitlines()
            self.assertEqual(lines[0], f'on Rex (--rex), repo {self.repo}')
            self.assertEqual(lines[-1], f'lead-{name} {job}')
            self.assertEqual((job / 'backend').read_text(), 'rex\n')
            (new,) = [c for c in self.rex_calls('new') if c[1] == f'stampede-{name}']
            self.assertEqual(new[:new.index('--') + 1], ['new', f'stampede-{name}', '-c', str(self.repo), '--window', 'lead',
                                                         '--keep-open', '--json', '--'])
            program = new[new.index('--') + 1:]
            cli = program.index(str(self.bin / 'claude'))
            self.assertEqual(program[0], '/usr/bin/env')
            for value in ('STAMPEDE_JOB_KEY=' + rex_.key(job), 'HERDR_EVENTS_DIR=' + str(job_.events_dir()), 'PATH=' + os.environ['PATH']):
                self.assertIn(value, program[:cli], 'as on Core: the push hook finds the job\'s marker where new wrote it')
            self.assertEqual((job_.events_dir() / 'jobs' / rex_.key(job)).read_text(), f'{job}\n', 'open until finish')
            self.assertEqual(program[-1], f'You are lead-{name}. Read {job / "briefs" / f"lead-{name}.md"} and do everything it says.')
            self.assertIn('--settings', program, 'its hooks')
            record = rex_.load(job)
            block = record['agents'][f'lead-{name}']['block']
            self.assertEqual(self.rex_state()['blocks'][block]['label'], f'lead-{name}')
            self.assertEqual((record['label'], record['agents'][f'lead-{name}']['tab']), (f'stampede-{name}', 'lead'))
            self.assertEqual(job_.roster(job), ({f'lead-{name}': 'claude'}, f'lead-{name}'))
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'nothing is typed')
        self.assertTrue(all(c[0] in ('whoami', 'new', 'block', 'do') for c in self.rex_calls()), self.rex_calls())

    def test_the_lead_brief_is_in_rex_terms(self):
        brief = (self.made() / 'briefs/lead-demo.md').read_text()
        for text in ('This job runs on Rex, in the session stampede-demo', 'references/rex.md', '--tab <workstream>',
                     'has no phone, so fleet-job ask refuses', "Act only on the owner's yes typed in your pane",
                     'which a Rex job started locally cannot get'):
            self.assertIn(text, brief)
        self.assertNotIn('herdr ', brief.replace('herdr fleet', '').replace('herdr-fleet', ''))
        self.assertNotIn('types any line they miss', brief, 'no deliverer on Rex')

    def test_only_when_asked_and_never_beside_another_backends_flag(self):
        a = argparse.Namespace(rex=False, core=False, relay=False, pane=None, workspace=None, app_space=False, space=None,
                               max_helpers=None, cwd=str(self.repo))
        self.assertEqual(cli_.rex_for(a), (False, ''))
        settings_.user_file().parent.mkdir(parents=True)
        settings_.user_file().write_text('backend = "rex"\n')
        self.assertEqual(cli_.rex_for(a), (True, 'backend rex'))
        self.assertEqual(cli_.rex_for(argparse.Namespace(**{**vars(a), 'core': True})), (False, ''), 'a flag beats the setting')
        settings_.user_file().write_text('backend = "auto"\n')
        self.assertEqual(cli_.rex_for(a), (False, ''), 'auto never picks Rex')
        for flag in (('--core',), ('--relay',), ('--pane', 'w1:p1'), ('--workspace', 'w1'), ('--app-space',), ('--space', 's'),
                     ('--max-helpers', '2')):
            code, out, err = self.new(*flag)
            self.assertEqual(code, 2, flag)
            self.assertIn(f'--rex runs the job on Rex, and {flag[0]} is for another backend', err)
        self.assertIsNone(self.job_of())

    def test_a_codex_lead_a_bots_job_and_a_rex_that_is_not_running_are_refused_before_anything_is_made(self):
        code, out, err = self.new('--lead', 'codex')
        self.assertEqual(code, 2)
        self.assertIn('a Rex job runs a Claude lead', err)
        code, out, err = self.new(HERDR_EVENTS_OWNER='grokbot')
        self.assertEqual(code, 2)
        self.assertIn("a bot's job is not built for Rex", err)
        self.rex_shape(server=False)
        code, out, err = self.new()
        self.assertEqual(code, 1)
        self.assertIn('Rex is not running: open the Rex app (stampede never starts its server)', err)
        self.assertIsNone(self.job_of())
        self.assertEqual(self.rex_calls('new'), [])

    def test_a_fork_resumes_the_planning_chat_and_a_silent_start_is_blocked(self):
        fork = '0123abcd-0000-4000-8000-000000000000'
        self.rex_shape(on_start={'': []})  # nothing reports a status: a dialog, or Codex at its trust prompt
        code, out, err = self.new('--fork', fork)
        self.assertEqual(code, 0, out + err)
        program = self.rex_calls('new')[0][self.rex_calls('new')[0].index('--') + 1:]
        cli = program.index(str(self.bin / 'claude'))
        self.assertEqual(program[cli + 1:cli + 4], ['--resume', fork, '--fork-session'])
        self.assertIn('BLOCKED lead-demo: no status from it yet: clear the startup dialog in the Rex session stampede-demo', out)

    def test_inside_rex_without_the_flag_the_tui_refusal_names_it(self):
        ask = self.root / 'ask.md'
        ask.write_text('x\n')
        code, out, err = self.cli('new', '--file', ask, REX_BLOCK='block:x')
        self.assertEqual(code, 2)
        self.assertTrue(err.strip().endswith('; inside Rex, add --rex'), err)


class Start(JobCase):
    def setUp(self):
        super().setUp()
        self.jobdir = self.made()

    def start(self, agent, *flags, kind='codex'):
        brief = self.brief(self.jobdir, agent)
        return self.cli('start', self.jobdir, agent, '--kind', kind, '--brief', brief, *flags)

    def test_the_first_agent_of_a_tab_opens_it_and_the_next_splits_beside_it(self):
        code, out, err = self.start('build-api')
        api = self.agent_block(self.jobdir, 'build-api')
        self.assertEqual((code, out.strip()), (0, f'STARTED build-api (Rex pane {api}, tab main)'), err)
        (run,) = self.rex_calls('run')
        self.assertEqual(run[run.index('--label') + 1], 'build-api')
        self.assertIn('--focus=false', run)
        program = run[run.index('--') + 1:]
        self.assertEqual(program[0], '/usr/bin/env')
        self.assertIn('STAMPEDE_JOB_KEY=' + rex_.key(self.jobdir), program)
        self.assertEqual(run[-1], f'You are build-api in a herdr fleet. Read {self.jobdir / "briefs/build-api.md"} and do everything it says.')
        window = self.rex_state()['blocks'][api]['window']
        self.assertEqual(self.rex_state()['sessions'][rex_.load(self.jobdir)['session']]['windows'][window]['label'], 'main')
        code, out, err = self.start('build-web', kind='claude')
        self.assertEqual(code, 0, out + err)
        (split,) = self.rex_calls('split')
        self.assertEqual(split[split.index('-b') + 1], api, 'beside the tab\'s last agent')
        self.assertIn('--focus=false', split)
        code, out, err = self.start('docs-api', '--tab', 'docs', '--cwd', self.root)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.rex_calls('run')[-1][self.rex_calls('run')[-1].index('-c') + 1], str(self.root))
        self.assertEqual(self.rex_calls('window')[-1][-1], 'docs')
        self.assertEqual(sorted(job_.roster(self.jobdir)[0]), ['build-api', 'build-web', 'docs-api', 'lead-demo'])
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'nothing is typed')

    def test_yolo_only_in_a_linked_worktree(self):
        git('init', '-q', cwd=self.repo)
        git('commit', '-q', '--allow-empty', '-m', 'x', cwd=self.repo)
        tree = self.root / 'code/tree'
        git('worktree', 'add', '-q', str(tree), cwd=self.repo)
        code, out, err = self.start('build-api', '--yolo-in', tree)
        self.assertEqual(code, 0, out + err)
        run = self.rex_calls('run')[-1]
        self.assertEqual(run[run.index('-c') + 1], str(tree.resolve()))
        self.assertIn('--yolo', run)
        code, out, err = self.start('build-b', '--yolo-in', self.repo)
        self.assertEqual(code, 2)
        self.assertIn('yolo is only for a worker in its own git worktree', err)

    def test_what_a_rex_job_does_not_take_is_refused_and_nothing_opens(self):
        for kind in ('cursor', 'hermes', 'kimi'):
            code, out, err = self.start('build-' + kind, kind=kind)
            self.assertEqual(code, 2)
            self.assertIn(f'{kind} is not built for Rex jobs yet: start claude or codex', err)
        code, out, err = self.start('build-x', '--pane', 'w1:p1')
        self.assertIn('--pane is for the Herdr TUI', err)
        code, out, err = self.start('build-x', '--parent', 'lead-demo')
        self.assertIn('on a Rex job, --tab and --cwd place an agent', err)
        self.assertEqual(self.rex_calls('run') + self.rex_calls('split'), [])

    def test_a_name_whose_pane_is_still_there_is_refused_before_its_hooks_change(self):
        self.assertEqual(self.start('build-x', '--report', self.root / 'x.md')[0], 0)
        block = self.agent_block(self.jobdir, 'build-x')
        hooks = {p.name: p.read_text() for p in (self.jobdir / 'hooks').iterdir()}
        for records in ([{'state': 'idle'}], []):  # live; or at a startup dialog, or ended, reporting nothing
            self.block(block, records=records)
            code, out, err = self.start('build-x')
            self.assertEqual(code, 2)
            self.assertIn(f'build-x has a Rex pane already ({block})', err)
        self.assertEqual({p.name: p.read_text() for p in (self.jobdir / 'hooks').iterdir()}, hooks, 'a refused start changes no hook')
        self.assertEqual(len(self.rex_calls('run') + self.rex_calls('split')), 1, 'nothing more opened')
        state = self.rex_state()
        del state['blocks'][block]  # the owner closed the pane: its name is free, and the split falls back to a new tab
        self.rex_shape(**state)
        code, out, err = self.start('build-x')
        self.assertEqual(code, 0, out + err)
        self.assertNotEqual(self.agent_block(self.jobdir, 'build-x'), block)
        self.assertEqual(len(self.rex_calls('run')), 2)

    def test_a_silent_start_is_blocked(self):
        self.rex_shape(on_start={'build-api': []})
        code, out, err = self.start('build-api')
        self.assertEqual(code, 0, err)
        self.assertIn('BLOCKED build-api: no status from it yet: clear the startup dialog in its Rex pane (tab main)', out)


class Owner(JobCase):
    def worker(self, job, agent='build-x', kind='codex', screen=CODEX_EMPTY):
        code, out, err = self.cli('start', job, agent, '--kind', kind, '--brief', self.brief(job, agent))
        self.assertEqual(code, 0, out + err)
        self.block(self.agent_block(job, agent), screen=screen)
        return self.agent_block(job, agent)

    def test_tell_the_lead_by_its_inbox_and_a_codex_worker_by_the_send_rules(self):
        job = self.made()
        code, out, err = self.cli('tell', job, 'lead', 'Use the repo root')
        self.assertEqual((code, out.strip()), (0, 'DELIVERED lead-demo (inbox file)'))
        self.assertIn('Use the repo root', (job / 'inbox/lead-demo.md').read_text())
        self.block(self.agent_block(job, 'lead-demo'), screen='Which db?\n> 1. Postgres\nEnter to select')
        code, out, err = self.cli('tell', job, 'lead', 'And the docs')
        self.assertEqual(code, 3)
        self.assertIn('BLOCKED_ON_CARD lead-demo: queued in its inbox', out)
        block = self.worker(job)
        self.rex_shape(on_enter={block: [{'records': [{'state': 'working'}]}]})
        self.assertEqual(self.cli('tell', job, 'build-x', 'Check the path')[:2], (0, 'SUBMITTED build-x\n'))
        code, out, err = self.cli('tell', job, 'build-x', 'And again')
        self.assertEqual((code, out.strip()), (2, 'FAILED build-x (working: tell it after its turn)'))
        self.assertEqual(self.rex_state()['blocks'][self.agent_block(job, 'lead-demo')]['sent'], [], 'never typed into the lead')

    def test_a_local_rex_job_has_no_phone(self):
        job = self.made()
        code, out, err = self.cli('ask', job, 'Which db?', '--option', 'pg')
        self.assertEqual(code, 2)
        self.assertIn('a Rex job started locally has no phone yet: ask the owner with your own question card', err)
        code, out, err = self.cli('ask', job, '--gate', '--sha', SHA, 'merge PR 3')
        self.assertEqual(code, 2)
        self.assertIn('ask the owner in your own pane: their yes typed there counts', err)
        self.assertFalse((job / 'gates').is_dir() and list((job / 'gates').glob('*.json')), 'no gate is left')

    def test_a_front_door_gate_takes_a_yes_only_from_outside_rex(self):
        job = self.made('--front-door')
        code, out, err = self.cli('ask', job, '--gate', '--sha', SHA, 'merge PR 3')
        self.assertEqual(code, 0, err)
        ident = out.split()[1]
        self.assertIn(f'GATE {ident} posted to the front door as outbox 001', out)
        self.assertIn("or on the owner's yes typed in your pane", out, 'a Claude lead on Rex: typed yes counts, as on the TUI')
        line = (job / 'outbox/001.md').read_text().split('Answer with: ', 1)[1].split('   (a no:')[0]
        argv = line.split()
        digest = argv[argv.index('--digest') + 1]
        approve = ('approve-gate', job, ident, '--sha', SHA, '--digest', digest, '--by', 'owner in chat: yes')
        code, out, err = self.cli(*approve, REX_BLOCK='block:the-front-doors-pane')
        self.assertEqual(code, 2)
        self.assertIn("approve-gate runs only outside Rex and Herdr (a plain terminal, or over ssh)", err)
        self.assertIn("an agent's own say-so never counts", err)
        self.assertFalse((job / 'gates' / (ident + '.approved')).exists())
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            code, out, err = self.cli(*approve)
        self.assertEqual((code, out.strip().splitlines()[-1]), (0, f'APPROVED {ident} at {SHA}'), err)
        self.assertEqual(self.cli('gate-ok', job, ident, '--sha', SHA)[0], 0)

    def test_wait_names_a_card_and_a_lead_that_is_gone(self):
        job = self.made('--front-door')
        lead = self.agent_block(job, 'lead-demo')
        self.block(lead, screen='Which db?\nEnter to select')
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertEqual(code, 0, err)
        self.assertIn('BLOCKED_ON_CARD lead-demo', out)
        self.block(lead, records=[], screen='')
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('LEAD_GONE lead-demo: its Rex pane is gone or its CLI ended', out)

    def test_finish_sends_no_relay_event_and_says_how_to_close_the_session(self):
        job = self.made()
        session = rex_.load(job)['session']
        code, out, err = self.cli('finish', job, 'hello written')
        self.assertEqual(code, 0, err)
        self.assertIn(f'the Rex session stampede-demo stays open for reading: env -u REX_SERVER rex kill {session} closes it', out)
        self.assertIn(f'FINISHED {job}', out)
        self.assertFalse((self.root / 'queue').exists(), 'no relay event')
        self.assertEqual(self.rex_calls('kill'), [], 'finish closes nothing')

    def test_the_push_hook_stops_a_rex_jobs_agent_until_finish(self):
        job = self.made()
        lead = self.rex_state()['blocks'][self.agent_block(job, 'lead-demo')]['argv']
        cli = lead.index(str(self.bin / 'claude'))
        env = dict(arg.split('=', 1) for arg in lead[1:cli] if '=' in arg)  # what the agent's environment holds
        lines = [f'refs/heads/main {"a" * 40} refs/heads/main {"0" * 40}']
        with mock.patch('sys.stderr'), mock.patch.dict(os.environ, {'GIT_DIR': str(self.repo / '.git')}):
            os.environ.pop('HERDR_EVENTS_DIR')
            os.environ.update(env)  # the hook runs with the agent's own environment: it finds the marker only by what launch carried
            self.assertEqual(gates_.prepush('origin', lines, env), gates_.REFUSED, 'no yes for this push')
            self.assertEqual(self.cli('finish', job, 'done')[0], 0)
            self.assertEqual(gates_.prepush('origin', lines, env), 0, 'a finished job is no longer open')

    def test_reopen_and_the_native_commands_are_refused(self):
        job = self.made()
        for argv in (('next', job), ('tree', job), ('snapshot', job), ('reopen', job), ('close', job)):
            code, out, err = self.cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn('is a rex job', err)


if __name__ == '__main__':
    unittest.main()


class Server(JobCase):
    """A job's Rex server (docs/REX.md#a-job-on-another-computer): --rex-server, else REX_SERVER, recorded with the job and
    named on every rex call; refused before anything is made when it runs on another computer."""
    OTHER = 'unix:///run/rex/other.sock'

    def test_a_server_on_this_computer_is_the_jobs_and_every_call_of_the_job_names_it(self):
        self.rex_shape(servers={self.OTHER: 'host:here'})
        job = self.made('--rex-server', self.OTHER)
        self.assertEqual(rex_.load(job)['server'], self.OTHER)
        code, out, err = self.cli('start', job, 'build-x', '--kind', 'codex', '--brief', self.brief(job, 'build-x'))
        self.assertEqual(code, 0, out + err)
        worker = self.agent_block(job, 'build-x')
        self.block(worker, screen=CODEX_EMPTY)
        self.rex_shape(on_enter={worker: [{'records': [{'state': 'working'}]}]})
        self.assertEqual(self.cli('tell', job, 'build-x', 'Check the path')[:2], (0, 'SUBMITTED build-x\n'))
        self.block(self.agent_block(job, 'lead-demo'), screen='Which db?\nEnter to select')
        self.assertEqual(self.cli('tell', job, 'lead', 'And the docs')[0], 3, 'the card is read from the job\'s server')
        code, out, err = self.cli('finish', job, 'done')
        self.assertIn(f'rex -S {self.OTHER} kill {rex_.load(job)["session"]} closes it', out)
        mine = [verb for server, verb in self.rex_servers() if not server]
        self.assertEqual(mine, ['whoami'], 'only the host check asks this computer\'s own server')
        self.assertEqual({server for server, _ in self.rex_servers() if server}, {self.OTHER})
        for verb in ('new', 'run', 'do', 'capture', 'send', 'send-key', 'session'):
            self.assertIn((self.OTHER, verb), self.rex_servers(), verb)

    def test_a_rex_panes_own_server_is_the_jobs_and_the_flag_wins(self):
        job = self.made(name='pane', REX_SERVER='unix:///fake/server.sock', REX_BLOCK='block:the-owners-own-pane')
        self.assertEqual(rex_.load(job)['server'], 'unix:///fake/server.sock')
        self.assertTrue(all(server == 'unix:///fake/server.sock' for server, verb in self.rex_servers() if verb == 'new'))
        self.rex_shape(servers={self.OTHER: 'host:here'})
        job = self.made('--rex-server', self.OTHER, name='flag', REX_SERVER='unix:///fake/server.sock')
        self.assertEqual(rex_.load(job)['server'], self.OTHER)
        self.assertEqual(rex_.load(self.made(name='none'))['server'], '', 'none named: this computer\'s own')

    def test_a_server_on_another_computer_is_refused_before_anything_is_made(self):
        self.rex_shape(servers={'ssh://box': 'host:box', 'ssh://twin': 'host:here'})
        for flags, env in ((('--rex-server', 'ssh://box'), {}), ((), {'REX_SERVER': 'ssh://box'})):
            code, out, err = self.new(*flags, **env)
            self.assertEqual(code, 2, out + err)
            self.assertIn('the Rex server at ssh://box runs on another computer: its panes would start there, without this '
                          "job's folder. Run stampede on that computer (docs/REX.md#a-job-on-another-computer)", err)
        self.rex_shape(server=False)
        code, out, err = self.new('--rex-server', 'ssh://twin')
        self.assertEqual(code, 2, out + err)
        self.assertIn("the Rex server at ssh://twin may run on another computer: this computer's own Rex server does not "
                      'answer, so stampede cannot compare them', err)
        self.assertIsNone(self.job_of())
        self.assertEqual(self.rex_calls('new'), [])

    def test_rex_server_is_for_a_rex_job(self):
        ask = self.root / 'ask.md'
        ask.write_text('x\n')
        code, out, err = self.cli('new', '--core', '--file', ask, '--cwd', self.repo, '--rex-server', 'ssh://box')
        self.assertEqual(code, 2)
        self.assertIn('--rex-server names the Rex server of a Rex job: add --rex', err)
        self.assertIsNone(self.job_of('x'))
