"""The Rex backend (docs/REX.md, the spec in docs/superpowers/specs/2026-12-02-rex-backend-design.md): every rex call goes
to tests/fake_rex.py; nothing here starts a program or touches a real Rex."""
import argparse, contextlib, fcntl, io, json, os, subprocess, sys, threading, time, unittest
from pathlib import Path
from unittest import mock
os.environ['STAMPEDE_NO_UPDATE_CHECK'] = '1'  # new checks for a newer release first: never from a test

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_core import CoreCase, ROOT, SHA, git  # noqa: E402
from quiet import setUpModule, tearDownModule  # noqa: E402,F401
from test_core_relay import Shell  # noqa: E402
from stampede import agents as agents_, cli as cli_, gates as gates_, herdrapi as herdrapi_, hooks as hooks_, job as job_, owner as owner_, rex as rex_, \
    settings as settings_, tui as tui_, leads as leads_  # noqa: E402

FAKE_REX = ROOT / 'tests/fake_rex.py'
CODEX_EMPTY = '› Ask Codex to do anything\n\n  ? for shortcuts'
CODEX_DRAFT = '› my half-written draft\n\n  GPT model · ~/code\n            ⚠ 2 warnings · f2 to view'
CLAUDE_EMPTY_VT = '\x1b[2m──────\x1b[0m\n❯\x1b[1C\x1b[2mTry\x1b[1C"fix\x1b[1Clint"\x1b[0m\n\x1b[2m──────\x1b[0m'  # as Rex's vt capture
CLAUDE_DRAFT_VT = '\x1b[2m──────\x1b[0m\n❯\x1b[1Chalf\x1b[1Ctyped\n\x1b[2m──────\x1b[0m'


@contextlib.contextmanager
def rex_poll_clock():
    """Advance Rex polling time only when Rex sleeps."""
    def advance(seconds):
        clock.monotonic.return_value += seconds

    with mock.patch.object(rex_, 'time', wraps=time) as clock:
        clock.monotonic.return_value = 0.0
        clock.sleep.side_effect = advance
        yield


class RexCase(CoreCase):
    """CoreCase's scratch trust root, with a fake Rex on REX and every Rex marker of the real pane this may run in gone."""

    def setUp(self):
        super().setUp()
        self.rexdir = self.root / 'rex'
        (self.bin / 'rex').symlink_to(FAKE_REX)
        patch = mock.patch.dict(os.environ, {'REX': str(self.bin / 'rex'), 'FAKE_REX': str(self.rexdir)})
        patch.start()
        self.addCleanup(patch.stop)
        for name, value in (('START_WAIT', 1), ('SEND_WAIT', 1), ('STILL', 0.05), ('QUIET', 0.3), ('SHOWN_WAIT', 0.5)):
            patch = mock.patch.object(rex_, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.kicked = mock.patch.object(tui_, 'deliver_soon').start()  # a deliverer runs detached: tests play it themselves
        self.addCleanup(mock.patch.stopall)

    @contextlib.contextmanager
    def rex_file(self):
        """The fake's state file, under the fake's own lock: every fake call reads the whole file and writes it back under
        that lock, so a test that reads or changes it while a thread calls the fake would otherwise read half a file, or
        have its change written over."""
        self.rexdir.mkdir(exist_ok=True)
        with (self.rexdir / 'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield self.rexdir / 'state.json'

    def rex_state(self, path=None):
        if path is None:
            with self.rex_file() as path:
                return self.rex_state(path)
        return json.loads(path.read_text()) if path.is_file() else {'sessions': {}, 'blocks': {}}

    def rex_shape(self, **fields):
        with self.rex_file() as path:
            path.write_text(json.dumps({**self.rex_state(path), **fields}))

    def block(self, block, **fields):
        with self.rex_file() as path:
            state = self.rex_state(path)
            state['blocks'][block].update(fields)
            path.write_text(json.dumps(state))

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
        lead = json.loads(self.fake('new', 'x', '-c', str(self.repo), '--window', 'lead', '--keep-open', '--json', '--',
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
        self.assertEqual(str(raised.exception), f'{self.root}/nowhere/rex not found: REX in the environment names no program; set it '
                                                "to the Rex CLI's full path, or remove it to look on PATH and where Rex installs it")


SYSTEM_REX = ('/usr/local/bin/rex', '/usr/bin/rex')  # Rex's Linux tarball and package: a test cannot place or hide them
MAC_APP = 'Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex'


class FindsTheCli(CoreCase):
    """rex.cli(): herdr_rex_cli in herdr-platform, the one resolver of the Rex CLI (docs/REX.md#the-rex-cli). Its order:
    REX (the environment, else the settings file), rex on PATH, $REX_BIN_DIR/rex, the macOS app, Rex's Linux installs."""

    def setUp(self):
        super().setUp()
        self.home = Path(os.environ['HOME'])
        self.settings = self.home / '.config/stampede/config'

    def place(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(FAKE_REX)
        return path

    def found(self, **env):
        with mock.patch.dict(os.environ, env):
            return rex_.cli()

    def test_rex_from_the_environment_wins_over_the_settings_file_and_path(self):
        mine, saved = self.place(self.root / 'mine/rex'), self.place(self.root / 'saved dir/rex')
        self.place(self.bin / 'rex')
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text(f"REX='{saved}'  # the Rex CLI\n")
        self.assertEqual(self.found(REX=str(mine)), (str(mine), 'REX in the environment'))
        self.assertEqual(self.found(), (str(saved), f'REX in {self.settings}'))

    def test_a_rex_path_with_a_newline_in_it_still_runs(self):
        odd = self.place(self.root / 'two\nlines/rex')   # 0.3.0 ran it; nothing saves such a REX, but one exported works
        self.assertEqual(self.found(REX=str(odd)), (str(odd), 'REX in the environment'))

    def test_a_rex_that_names_no_program_is_an_error_and_never_falls_through(self):
        self.place(self.bin / 'rex')
        for value in (str(self.root / 'gone/rex'), 'no-such-rex'):
            with self.subTest(value), self.assertRaises(rex_.RexError) as raised:
                self.found(REX=value)
            self.assertTrue(str(raised.exception).startswith(f'{value} not found: REX in the environment names no program'))

    def test_then_rex_on_path_then_rex_bin_dir_then_the_macos_app_then_the_linux_user_install(self):
        linux = self.place(self.home / '.local/bin/rex')
        self.assertEqual(self.found(), (str(linux), "Rex's user install on Linux"))
        mac = self.place(self.home / MAC_APP)
        self.assertEqual(self.found(), (str(mac), "the Rex app's place on macOS"))
        pane = self.place(self.root / 'pane-bin/rex')
        self.assertEqual(self.found(REX_BIN_DIR=str(pane.parent)), (str(pane), 'REX_BIN_DIR'))
        on_path = self.place(self.bin / 'rex')
        self.assertEqual(self.found(REX_BIN_DIR=str(pane.parent)), (str(on_path), 'PATH'))

    def test_a_file_that_is_not_executable_is_passed_over(self):
        mac = self.home / MAC_APP
        mac.parent.mkdir(parents=True)
        mac.write_text('not a program')
        linux = self.place(self.home / '.local/bin/rex')
        self.assertEqual(self.found(), (str(linux), "Rex's user install on Linux"))

    @unittest.skipIf(any(os.path.exists(p) for p in SYSTEM_REX), 'Rex is installed here for Linux: a lookup finds it')
    def test_none_found_names_every_place_it_looked_and_runs_nothing(self):
        with self.assertRaises(rex_.RexError) as raised:
            self.found(REX_BIN_DIR=str(self.root / 'pane-bin'))
        self.assertEqual(str(raised.exception), (
            f'no Rex CLI found: not on PATH, nor at {self.root}/pane-bin/rex, {self.home}/{MAC_APP}, {self.home}/.local/bin/rex, '
            f'/usr/local/bin/rex or /usr/bin/rex; install Rex, or set REX in {self.settings} to its full path'))

    def test_rex_runs_the_cli_it_found_and_the_lookup_never_runs_it(self):
        mac = self.place(self.home / MAC_APP)
        fake = self.root / 'fake-rex'
        with mock.patch.dict(os.environ, {'FAKE_REX': str(fake)}):
            self.assertEqual(rex_.cli(), (str(mac), "the Rex app's place on macOS"))
            self.assertFalse((fake / 'calls').exists(), 'the lookup runs nothing')
            rex_.rex('ls')
        self.assertEqual([json.loads(row)[1:] for row in (fake / 'calls').read_text().splitlines()], [['ls']])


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
    def test_codex_lead_and_reviewer_share_the_home_chosen_at_new(self):
        home = str(self.root / 'work profile')
        job = self.made('--lead', 'codex', CODEX_HOME=home)
        code, out, err = self.cli('start', job, 'review-api', '--kind', 'codex', '--brief', self.brief(job, 'review-api'),
                                  CODEX_HOME=str(self.root / 'personal'))
        self.assertEqual(code, 0, out + err)
        for verb in ('new', 'split'):
            (launch,) = self.rex_calls(verb)
            env = launch[launch.index('--') + 1:launch.index(str(self.bin / 'codex'))]
            self.assertEqual([part for part in env if part.startswith('CODEX_HOME=')], ['CODEX_HOME=' + home], verb)

    def test_only_new_can_pick_the_profile_and_the_job_keeps_it(self):
        user = settings_.user_file()
        user.parent.mkdir(parents=True, exist_ok=True)
        user.write_text('[profile]\ncodex = "~/default"\nclaude = "~/team"\n')
        job = self.made('--set', 'profile.codex=~/work', CODEX_HOME='/shell')
        user.write_text('[profile]\ncodex = "/later"\n')
        path = job / 'settings.json'
        saved = json.loads(path.read_text())
        self.assertNotIn('profile.codex', saved['values'])
        saved['values']['profile.codex'], saved['sources']['profile.codex'] = '/edited', 'user'
        path.write_text(json.dumps(saved))
        code, out, err = self.cli('config', 'show', '--job', job, '--json')
        self.assertEqual(code, 0, err)
        values = json.loads(out)['values']
        self.assertEqual(values['profile.codex'], str(Path.home() / 'work'))
        self.assertEqual(values['profile.claude'], str(Path.home() / 'team'))
        start = ('start', job, 'test-api', '--brief', self.brief(job, 'test-api'))
        self.assertEqual(self.cli(*start, '--set', 'profile.codex=/other')[0], 2)
        self.assertEqual(self.cli(*start, HERDR_EVENTS_DIR=str(self.root / 'wrong'))[0], 2)
        record = job_.owner_record(job)
        for broken in ({}, {'CODEX_HOME': 'relative'}, {'OTHER': '/wrong'}):
            job_.record_path(job).write_text(json.dumps({**record, 'profile': broken}))
            self.assertEqual(self.cli(*start)[0], 2)
        job_.record_path(job).write_text(json.dumps(record))
        self.assertEqual(self.rex_calls('split'), [])
        code, out, err = self.cli(*start)
        self.assertEqual(code, 0, out + err)
        (launch,) = self.rex_calls('split')
        self.assertIn('CODEX_HOME=' + str(Path.home() / 'work'), launch)
        self.assertIn('CLAUDE_CONFIG_DIR=' + str(Path.home() / 'team'), launch)

    def test_an_unset_profile_stays_unset_on_later_launches(self):
        job = self.made()
        code, out, err = self.cli('start', job, 'test-api', '--brief', self.brief(job, 'test-api'), CODEX_HOME='/later')
        self.assertEqual(code, 0, out + err)
        (launch,) = self.rex_calls('split')
        self.assertFalse(any(arg.startswith(('CLAUDE_CONFIG_DIR=', 'CODEX_HOME=')) for arg in launch))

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
            (new,) = [c for c in self.rex_calls('new') if c[1] == name]
            self.assertEqual(new[:new.index('--') + 1], ['new', name, '-c', str(self.repo), '--window', 'lead',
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
            self.assertEqual((record['label'], record['agents'][f'lead-{name}']['tab']), (name, 'lead'))
            self.assertEqual(job_.roster(job), ({f'lead-{name}': 'claude'}, f'lead-{name}'))
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'nothing is typed')
        self.assertTrue(all(c[0] in ('whoami', 'new', 'block', 'do', 'capture') for c in self.rex_calls()), self.rex_calls())

    def test_session_label_appends_only_a_missing_bot_suffix(self):
        for name, owner, label in (('hello', '', 'hello'),
                                   ('build', 'alpha', 'build-alpha'),
                                   ('check-alpha', 'alpha', 'check-alpha'),
                                   ('prealpha', 'alpha', 'prealpha-alpha')):
            with self.subTest(name=name, owner=owner):
                job = self.made(name=name, HERDR_EVENTS_OWNER=owner)
                record = rex_.load(job)
                self.assertEqual(self.rex_state()['sessions'][record['session']]['label'], label)
                self.assertEqual(record['label'], label)

    def test_the_lead_brief_is_in_rex_terms(self):
        brief = (self.made() / 'briefs/lead-demo.md').read_text()
        for text in ('This job runs on Rex, in the session demo:', 'references/rex.md', '--tab <workstream>',
                     'has no phone, so fleet-job ask refuses', "Act only on the owner's yes typed in your pane",
                     'which a Rex job started locally cannot get'):
            self.assertIn(text, brief)
        self.assertNotIn('herdr ', brief)
        self.assertIn('when they miss a line fleet-job writes an UNREAD line to', brief, 'nothing is typed into the lead')

    def test_a_bots_job_is_tagged_with_its_owner_and_routes_questions_and_gates_to_it(self):
        job = self.made(HERDR_EVENTS_OWNER='grokbot')
        self.assertTrue(job.name.endswith('-grokbot-demo'), job)
        self.assertEqual((job / 'owner').read_text(), 'grokbot\n')
        self.assertEqual((job_.events_dir() / 'owners' / rex_.key(job)).read_text(), 'owner=grokbot\n', 'routes its events')
        brief = (job / 'briefs/lead-demo.md').read_text()
        for text in ('it goes back to grokbot, which asks the owner in chat', 'Reach the owner with: fleet-job post',
                     'Ask the owner with: fleet-job ask', 'or after fleet-job gate-ok'):
            self.assertIn(text, brief)
        self.assertNotIn('has no phone', brief)
        argv = self.rex_state()['blocks'][self.agent_block(job, 'lead-demo')]['argv']
        self.assertIn('HERDR_EVENTS_OWNER=grokbot', argv[:argv.index(str(self.bin / 'claude'))], "its agents' hooks are the bot's")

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

    def test_a_bots_front_door_and_a_rex_that_is_not_running_are_refused_before_anything_is_made(self):
        code, out, err = self.new('--front-door', HERDR_EVENTS_OWNER='grokbot')
        self.assertEqual(code, 2)
        self.assertIn("this job is the bot grokbot's (HERDR_EVENTS_OWNER): a bot relays its own jobs, so drop --front-door", err)
        code, out, err = self.new(HERDR_EVENTS_OWNER='Not A Slug')
        self.assertEqual(code, 2)
        self.assertIn('HERDR_EVENTS_OWNER holds no bot slug', err)
        self.rex_shape(server=False)
        code, out, err = self.new()
        self.assertEqual(code, 1)
        self.assertIn('Rex is not running: open the Rex app (stampede never starts its server)', err)
        self.assertIsNone(self.job_of())
        self.assertEqual(self.rex_calls('new'), [])

    def test_a_fork_resumes_the_planning_chat_and_a_silent_start_is_no_status_yet(self):
        fork = '0123abcd-0000-4000-8000-000000000000'
        self.rex_shape(on_start={'': []})  # nothing reports a status: a dialog, or Codex at its trust prompt
        code, out, err = self.new('--fork', fork)
        self.assertEqual(code, 0, out + err)
        program = self.rex_calls('new')[0][self.rex_calls('new')[0].index('--') + 1:]
        cli = program.index(str(self.bin / 'claude'))
        self.assertEqual(program[cli + 1:cli + 4], ['--resume', fork, '--fork-session'])
        self.assertIn(f'NO_STATUS lead-demo: no status yet after {rex_.START_WAIT}s, which is no proof of a dialog: it may still be starting, '
                      'or wait at a startup dialog that reports none (Codex at its trust screen): look at the Rex session demo, '
                      'tab lead', out)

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
        self.assertEqual((code, out.strip()), (0, f'STARTED build-api (Rex pane {api}, tab lead)'), err)
        (run,) = self.rex_calls('split')
        self.assertEqual(run[run.index('-b') + 1], self.agent_block(self.jobdir, 'lead-demo'))
        self.assertEqual(run[run.index('--label') + 1], 'build-api')
        self.assertIn('--focus=false', run)
        program = run[run.index('--') + 1:]
        self.assertEqual(program[0], '/usr/bin/env')
        self.assertIn('STAMPEDE_JOB_KEY=' + rex_.key(self.jobdir), program)
        self.assertEqual(run[-1], f'You are build-api in a stampede fleet. Read {self.jobdir / "briefs/build-api.md"} and do everything it says.')
        window = self.rex_state()['blocks'][api]['window']
        self.assertEqual(self.rex_state()['sessions'][rex_.load(self.jobdir)['session']]['windows'][window]['label'], 'lead')
        code, out, err = self.start('build-web', kind='claude')
        self.assertEqual(code, 0, out + err)
        _, split = self.rex_calls('split')
        self.assertEqual(split[split.index('-b') + 1], api, 'beside the tab\'s last agent')
        self.assertIn('--focus=false', split)
        code, out, err = self.start('docs-api', '--tab', 'docs', '--cwd', self.root)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.rex_calls('run')[-1][self.rex_calls('run')[-1].index('-c') + 1], str(self.root))
        self.assertEqual(self.rex_calls('window')[-1][-1], 'docs')
        self.assertEqual(sorted(job_.roster(self.jobdir)[0]), ['build-api', 'build-web', 'docs-api', 'lead-demo'])
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'nothing is typed')

    def test_a_clean_room_worker_starts_in_its_empty_folder_with_only_its_brief(self):
        room = self.root / 'rethink/a'
        code, out, err = self.start('design-a', '--clean-room', room, kind='claude')
        self.assertEqual(code, 0, out + err)
        run = self.rex_calls('split')[-1]
        self.assertEqual(run[run.index('-c') + 1], str(room.resolve()), 'the pane opens in the room')
        program = run[run.index('--') + 1:]
        self.assertNotIn('--add-dir', program, 'a room does not get the job folder')
        self.assertEqual((room / 'BRIEF.md').read_text(), (self.jobdir / 'briefs/design-a.md').read_text())
        self.assertEqual(run[-1], f'You are design-a in a stampede fleet. Read {room.resolve() / "BRIEF.md"} and do everything it says.')
        self.assertEqual(json.loads((self.jobdir / 'hooks/design-a.json').read_text())['reports'], [str(room.resolve() / 'REPORT.md')])
        git('init', '-q', cwd=self.repo)
        code, out, err = self.start('design-b', '--clean-room', self.repo / 'rethink/b', kind='claude')
        self.assertEqual(code, 2)
        self.assertIn('git', err)
        self.assertFalse((self.repo / 'rethink').exists(), 'a refused room is not made')

    def test_a_clean_room_starts_again_in_its_own_room_or_from_its_own_copy(self):
        room = self.root / 'rethink/a'
        self.assertEqual(self.start('design-a', '--clean-room', room)[0], 0)
        program = self.rex_calls('split')[-1]
        self.assertNotIn('--add-dir', program[program.index('--') + 1:], 'codex: no job folder either')
        (room / 'REPORT.md').write_text('Status: DONE\n')
        state = self.rex_state()
        del state['blocks'][self.agent_block(self.jobdir, 'design-a')]  # the owner closed its pane: the name is free
        self.rex_shape(**state)
        code, out, err = self.start('design-a', '--clean-room', room)
        self.assertEqual(code, 0, out + err + ': the same room, its BRIEF.md this very brief')
        code, out, err = self.cli('start', self.jobdir, 'design-b', '--kind', 'claude', '--brief', room / 'BRIEF.md', '--clean-room', room)
        self.assertEqual(code, 0, out + err + ': the brief is the room\'s own copy')
        self.assertEqual(json.loads((self.jobdir / 'rooms.json').read_text()),
                         {'design-a': str(room.resolve()), 'design-b': str(room.resolve())})
        self.assertEqual(job_.agent_rows(self.jobdir)['design-a']['brief'], str(room.resolve() / 'BRIEF.md'))
        state = self.rex_state()
        del state['blocks'][self.agent_block(self.jobdir, 'design-a')]
        self.rex_shape(**state)
        code, out, err = self.start('design-a')
        self.assertEqual(code, 0, out + err + ': the name again, without the flag')
        program = self.rex_calls('split')[-1]
        self.assertIn('--add-dir', program[program.index('--') + 1:], 'an ordinary worker again: it gets the job folder')
        self.assertEqual(json.loads((self.jobdir / 'rooms.json').read_text()), {'design-b': str(room.resolve())})

    def test_f8_a_missing_cli_is_refused_before_the_room_is_entered(self):
        (self.bin / 'claude').unlink()
        room = self.root / 'rethink/a'
        code, out, err = self.start('design-a', '--clean-room', room, kind='claude')
        self.assertEqual(code, 2, out + err)
        self.assertFalse(room.exists())
        self.assertFalse((self.jobdir / 'rooms.json').exists())
        self.assertFalse((self.jobdir / 'hooks/design-a.json').exists())

    def test_f10_a_brief_from_home_is_read_where_it_was_checked(self):
        brief = Path(os.environ['HOME']) / 'design-a.md'
        brief.write_text(self.brief(self.jobdir, 'design-a').read_text())
        room = self.root / 'rethink/a'
        code, out, err = self.cli('start', self.jobdir, 'design-a', '--kind', 'claude', '--brief', '~/design-a.md', '--clean-room', room)
        self.assertEqual(code, 0, out + err)
        self.assertEqual((room / 'BRIEF.md').read_text(), brief.read_text())

    def test_a_clean_room_is_refused_before_anything_is_made_or_opened(self):
        room, before = self.root / 'rethink/x', len(self.rex_calls('split'))
        brief = self.brief(self.jobdir, 'design-x')
        refused = [('--kind', 'claude', '--clean-room', room, 'lead-demo', 'never the lead'),
                   ('--kind', 'cursor', '--clean-room', room, 'design-x', 'claude or codex'),
                   ('--kind', 'codex', '--clean-room', room, '--cwd', self.root, 'design-x', 'drop --cwd'),
                   ('--kind', 'codex', '--clean-room', room, '--yolo-in', self.root, 'design-x', 'drop --cwd'),
                   ('--kind', 'codex', '--clean-room', room, '--pane', 'w1:p1', 'design-x', '--pane is for the Herdr TUI'),
                   ('--kind', 'codex', '--clean-room', self.jobdir / 'room', 'design-x', 'inside the job folder'),
                   ('--kind', 'codex', '--clean-room', self.repo / 'room', 'design-x', 'inside the job\'s repo')]
        for *flags, agent, said in refused:
            code, out, err = self.cli('start', self.jobdir, agent, '--brief', brief, *flags)
            self.assertEqual(code, 2, out + err)
            self.assertIn(said, err)
        brief.write_text(brief.read_text() + f'\nSee {self.repo}/src/app.py.\n')
        code, out, err = self.cli('start', self.jobdir, 'design-x', '--kind', 'codex', '--brief', brief, '--clean-room', room)
        self.assertEqual(code, 2)
        self.assertIn('the brief names a path inside the job\'s repo', err)
        self.brief(self.jobdir, 'design-x').write_text('## Goal\nonly a goal\n')
        code, out, err = self.cli('start', self.jobdir, 'design-x', '--kind', 'codex', '--brief', brief, '--clean-room', room)
        self.assertEqual(code, 2)
        self.assertIn('is missing', err, 'the brief\'s sections are checked before the room is made')
        self.assertFalse(room.exists(), 'a refused room is never made')
        self.assertEqual(len(self.rex_calls('split')), before, 'nothing is opened')
        self.assertFalse((self.jobdir / 'rooms.json').exists())
        relay, _ = self.core_job()
        brief = self.brief(relay, 'design-x')
        for flags in ((), ('--pane', 'w1:p1')):
            code, out, err = self.cli('start', relay, 'design-x', '--kind', 'claude', '--brief', brief, '--clean-room', room, *flags)
            self.assertEqual(code, 2, out + err)
            self.assertIn('a --core --relay job takes no clean room', err)
        self.assertFalse(room.exists())

    def test_yolo_only_in_a_linked_worktree(self):
        git('init', '-q', cwd=self.repo)
        git('commit', '-q', '--allow-empty', '-m', 'x', cwd=self.repo)
        tree = self.root / 'code/tree'
        git('worktree', 'add', '-q', str(tree), cwd=self.repo)
        code, out, err = self.start('build-api', '--yolo-in', tree)
        self.assertEqual(code, 0, out + err)
        run = self.rex_calls('split')[-1]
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
        del state['blocks'][block]  # the owner closed the pane: its name is free, and the lead can anchor its replacement
        self.rex_shape(**state)
        code, out, err = self.start('build-x')
        self.assertEqual(code, 0, out + err)
        self.assertNotEqual(self.agent_block(self.jobdir, 'build-x'), block)
        self.assertEqual(self.rex_calls('run'), [])
        split = self.rex_calls('split')[-1]
        self.assertEqual(split[split.index('-b') + 1], self.agent_block(self.jobdir, 'lead-demo'))

    def test_a_silent_start_is_no_status_yet_and_a_reported_dialog_is_blocked(self):
        self.rex_shape(on_start={'build-api': [], 'build-db': [{'state': 'blocked', 'kind': 'permission'}]})
        code, out, err = self.start('build-api')
        self.assertEqual(code, 0, err)
        self.assertIn(f'NO_STATUS build-api: no status yet after {rex_.START_WAIT}s, which is no proof of a dialog', out)
        self.assertIn('look at its Rex pane (tab lead), and clear a startup dialog if one shows', out)
        self.assertNotIn('BLOCKED', out)
        code, out, err = self.start('build-db')
        self.assertEqual(code, 0, err)
        self.assertIn('BLOCKED build-db: Rex shows it at a dialog: clear it in its Rex pane (tab lead)', out)


class Grid(JobCase):
    """Where a pane goes: helpers.layout grid splits the tab's largest pane, right when it is wide, else below."""

    def start(self, job, agent, tab='g'):
        code, out, err = self.cli('start', job, agent, '--kind', 'codex', '--brief', self.brief(job, agent), '--tab', tab)
        self.assertEqual(code, 0, out + err)
        return self.agent_block(job, agent)

    def splits(self):
        """(anchor, direction) of each split so far; every one keeps the owner's focus where it is."""
        rows = self.rex_calls('split')
        for row in rows:
            self.assertIn('--focus=false', row)
        return [(row[row.index('-b') + 1], row[row.index('--split') + 1]) for row in rows]

    def window(self, job, tab='g'):
        data = rex_.load(job)
        return self.rex_state()['sessions'][data['session']]['windows'][data['tabs'][tab]]

    def test_four_agents_make_a_two_by_two_grid_and_a_fifth_splits_a_quarter_right(self):
        job = self.made()
        one = self.start(job, 'build-1')
        self.assertEqual(len(self.rex_calls('run')), 1, 'a tab\'s first agent opens it')
        self.assertEqual(self.splits(), [])
        two = self.start(job, 'build-2')
        three = self.start(job, 'build-3')
        four = self.start(job, 'build-4')
        self.start(job, 'build-5')
        self.assertEqual(self.splits(), [(one, 'right'), (two, 'below'), (one, 'below'), (four, 'right')])
        self.assertEqual(len(self.rex_calls('session')), 4, 'one look at the layout per pane split, none for a new tab')
        self.assertEqual(len(self.rex_calls('run')), 1)
        self.assertEqual(rex_.load(job)['agents']['build-3'], {'block': three, 'tab': 'g'}, 'the record keeps its shape')

    def test_the_layout_as_it_is_decides_after_the_owner_resized_or_closed_a_pane(self):
        job = self.made()
        one, two = self.start(job, 'build-1'), self.start(job, 'build-2')
        state = self.rex_state()
        data = rex_.load(job)
        state['sessions'][data['session']]['windows'][data['tabs']['g']]['tree']['ratio'] = 0.7  # the owner widened build-1
        self.rex_shape(**state)
        self.start(job, 'build-3')
        self.assertEqual(self.splits()[-1], (one, 'right'), 'build-1 is the largest, and wide')
        job2 = self.made(name='closed')
        one = self.start(job2, 'build-1')
        two, three, four = (self.start(job2, f'build-{n}') for n in (2, 3, 4))
        state = self.rex_state()
        del state['blocks'][two]  # the owner closed the top right pane: build-3 takes the whole right half
        self.rex_shape(**state)
        self.start(job2, 'build-5')
        self.assertEqual(self.splits()[-1], (three, 'below'))

    def test_a_layout_that_cannot_be_read_splits_right_of_the_newest_agent_still_there(self):
        for how in ('fail', 'bare'):
            job = self.made(name='demo-' + how)
            one, two = self.start(job, 'build-1'), self.start(job, 'build-2')
            state = self.rex_state()
            del state['blocks'][two]
            state['sessions'][rex_.load(job)['session']]['inspect'] = how
            self.rex_shape(**state)
            self.start(job, 'build-3')
            self.assertEqual(self.splits()[-2:], [(two, 'right'), (one, 'right')], how)

    def test_columns_and_rows_split_the_tabs_last_agent_and_never_read_the_layout(self):
        for layout, how in (('columns', 'right'), ('rows', 'below')):
            job = self.made('--set', 'helpers.layout=' + layout, name='demo-' + layout)
            before = len(self.rex_calls('session'))
            one = self.start(job, 'build-1')
            two, three = self.start(job, 'build-2'), self.start(job, 'build-3')
            self.assertEqual(self.splits()[-2:], [(one, how), (two, how)], layout)
            self.assertEqual(len(self.rex_calls('session')), before, layout)

    def test_the_reader_takes_rexs_own_layout_json(self):
        seen = json.loads((ROOT / 'tests/fixtures/rex-session-inspect.json').read_text())
        window = seen['windows'][0]['window_id']
        rects = rex_.rects(seen, window)
        self.assertEqual(len(rects), 4)
        self.assertEqual(rects['block:2'], [0.25, 0, 0.25, 1])
        self.assertEqual(rex_.rects(seen, 'window:none'), {})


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

    def test_a_bots_lead_cannot_approve_its_own_plan_and_the_bot_approves_only_the_delivered_item_it_was_sent(self):
        job = self.made('--review', HERDR_EVENTS_OWNER='alpha')
        plan = job / 'plan.md'
        plan.write_text('# Plan A\nOne pane.\n')
        code, out, err = self.cli('approve', job, '--item', '1', '--by', 'lead says the owner said yes',
                                  REX_BLOCK=self.agent_block(job, 'lead-demo'))
        self.assertEqual(code, 2)
        self.assertIn('in a job the bot alpha relays, approve runs only from the bot outside Herdr and Rex', err)
        self.assertFalse((job / 'approved').exists(), 'the lead wrote no approval record')

        def post():
            self.assertEqual(self.cli('post', job, 'PLAN READY', '--file', plan)[0], 0)
            return max(p.stem for p in (job / 'outbox').glob('[0-9]*.md'))
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            self.assertIn('add --item <its number>', self.cli('approve', job, '--by', 'owner in Grok Bot chat')[2])
            self.assertIn('outbox 001 sent no plan.md', self.cli('approve', job, '--item', '1', '--by', 'owner')[2])
            a = post()
            plan.write_text('# Plan B\nTwo panes.\n')
            b = post()
            code, out, err = self.cli('approve', job, '--item', a, '--by', "owner in Grok Bot chat: 'yes to A'")
            self.assertEqual(code, 2)
            self.assertIn(f'the plan changed since outbox {a}', err)
            self.assertFalse((job / 'approved').exists(), 'a yes to Plan A never stamps Plan B')
            routes = Path(os.environ['HERDR_EVENTS_ROUTES_DIR'])
            kept = (routes / 'alpha').read_text()
            (routes / 'alpha').unlink()
            plan.write_text('# Plan C\nThree panes.\n')
            self.assertEqual(self.cli('post', job, 'PLAN READY', '--file', plan)[0], 2, 'the relay refused it')
            c = max(p.stem for p in (job / 'outbox').glob('[0-9]*.md'))
            code, out, err = self.cli('approve', job, '--item', c, '--by', 'owner')
            self.assertEqual(code, 2)
            self.assertIn(f'outbox {c} never reached the bot alpha: its post was not queued', err)
            (routes / 'alpha').write_text(kept)
            plan.write_text('# Plan B\nTwo panes.\n')
            code, out, err = self.cli('approve', job, '--item', b, '--by', 'owner in Grok Bot chat')
        self.assertEqual(code, 0, err)
        record = (job / 'approved').read_text()
        self.assertIn('by owner in Grok Bot chat', record)
        self.assertTrue(record.rstrip().endswith(f'outbox {b}, plan {owner_.plan_digest(job)}'), record)
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            plan.write_text('# Plan D\nOne pane.\n')
            d = post()   # D reaches the bot
            for path in (plan, job / 'outbox' / d / 'plan.md'):   # then the plan and its outbox copy both become E
                path.chmod(0o644)
                path.write_text('# Plan E\nFour panes.\n')
            code, out, err = self.cli('approve', job, '--item', d, '--by', "owner in Grok Bot chat: 'yes to D'")
        self.assertEqual(code, 2)
        self.assertIn(f'outbox {d} changed since it reached the bot alpha', err)
        self.assertEqual((job / 'approved').read_text(), record, 'a yes to D never stamps E')

    def test_a_receipt_keeps_the_plan_as_it_was_posted_though_its_copy_changes_the_moment_it_is_handed_on(self):
        for where in ('bot', 'front'):
            job = self.made(*(('--front-door',) if where == 'front' else ()), name=where,
                            **({'HERDR_EVENTS_OWNER': 'alpha'} if where == 'bot' else {}))
            plan = job / 'plan.md'
            plan.write_text('# Plan A\nOne pane.\n')
            posted = owner_.plan_digest(job)

            def edit(n):   # the copy is edited right after it is handed on, before its receipt is written
                copy = job / 'outbox' / n / 'plan.md'
                self.assertFalse(os.access(copy, os.W_OK), 'read-only: an ordinary edit fails')
                copy.chmod(0o644)  # an agent that made it writable on purpose
                copy.write_text('# Plan B\nTwo panes.\n')
            if where == 'bot':
                real = owner_.post_event

                def handed_on(j, owner, fields, **options):
                    real(j, owner, fields, **options)
                    edit(fields['outbox'])
                with mock.patch.object(owner_, 'post_event', side_effect=handed_on):
                    self.assertEqual(self.cli('post', job, 'PLAN READY', '--file', plan)[0], 0)
            else:
                self.assertEqual(self.cli('post', job, 'PLAN READY', '--file', plan)[0], 0)
                real = owner_.out_.emit

                def handed_on(name, *args, **fields):
                    real(name, *args, **fields)
                    if name == 'ITEM':
                        edit(fields['outbox'])
                with mock.patch.object(owner_.out_, 'emit', side_effect=handed_on):
                    self.assertEqual(self.cli('wait', job, '--timeout', '0')[0], 0)
            n = max(p.stem for p in (job / 'outbox').glob('[0-9]*.md'))
            self.assertEqual(owner_.delivered(job, n), posted, f'{where}: the plan as posted, not as it was read later')
            plan.write_text('# Plan B\nTwo panes.\n')
            with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
                code, out, err = self.cli('approve', job, '--item', n, '--by', 'owner')
            self.assertEqual(code, 2, where)
            self.assertIn(f'outbox {n} changed since it reached', err)
            self.assertFalse((job / 'approved').exists())

    def test_a_plan_posted_before_receipts_were_kept_is_posted_again_and_never_fingerprinted_later(self):
        job = self.made('--front-door', name='upgraded')
        plan = job / 'plan.md'
        plan.write_text('# Plan A\nOne pane.\n')
        self.assertEqual(self.cli('post', job, 'PLAN READY', '--file', plan)[0], 0)
        (job / 'outbox/.staged').unlink()  # as an older stampede posted it: no fingerprint kept when it was posted
        self.assertEqual(self.cli('wait', job, '--timeout', '0')[0], 0)
        self.assertEqual(owner_.delivered(job, '001'), '-', 'never read from the copy after the fact')
        with mock.patch.object(herdrapi_, 'inside_herdr', return_value=False):
            code, out, err = self.cli('approve', job, '--item', '1', '--by', 'owner')
        self.assertEqual(code, 2)
        self.assertIn('outbox 001 was posted by an older stampede', err)
        self.assertIn('the lead posts it again', err)

    def test_wait_names_a_card_and_a_lead_that_is_gone(self):
        job = self.made('--front-door')
        lead = self.agent_block(job, 'lead-demo')
        self.block(lead, screen='Which db?\nEnter to select')
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertEqual(code, 0, err)
        self.assertIn('BLOCKED_ON_CARD lead-demo', out)
        self.block(lead, records=[])  # no status at all is no proof of anything: its card still counts
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('BLOCKED_ON_CARD lead-demo', out)
        self.block(lead, screen='')
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('TIMEOUT', out, 'a lead with no status yet is waited for, not gone')
        self.assertNotIn('LEAD_GONE', out)
        with rex_.panes(job) as seen:
            seen.setdefault(lead, {'turn': 0, 'seq': 0})['ended'] = True  # the watcher heard its CLI exit
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('LEAD_GONE lead-demo: its Rex pane is gone or its CLI ended', out)
        (job / 'rex-events.json').unlink()
        state = self.rex_state()
        del state['blocks'][lead]  # its pane is gone
        self.rex_shape(**state)
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('LEAD_GONE lead-demo', out)

    def test_finish_relays_one_done_and_says_how_to_close_the_session(self):
        for owner, label in (('', 'demo'), ('alpha', 'demoalpha-alpha')):
            job = self.made(name='demo' + owner, HERDR_EVENTS_OWNER=owner)
            session = rex_.load(job)['session']
            code, out, err = self.cli('finish', job, 'hello written')
            self.assertEqual(code, 0, err)
            self.assertIn(f'the Rex session {label} stays open for reading: env -u REX_SERVER rex kill {session} closes it', out)
            self.assertIn(f'FINISHED {job}', out)
            self.assertEqual(self.rex_calls('kill'), [], 'finish closes nothing')
        (done,) = queued(self.root)  # the local job had no default route: logged only
        self.assertEqual({k: done[k] for k in ('source', 'state', 'summary', 'owner', 'route', 'workspace', 'session', 'lead_pane')},
                         {'source': 'stampede', 'state': 'done', 'summary': 'hello written', 'owner': 'alpha', 'route': 'alpha',
                          'workspace': rex_.key(job), 'session': session, 'lead_pane': self.agent_block(job, 'lead-demoalpha')})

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



def queued(root):
    """Every event queued for a bot, oldest first: its payload."""
    folder = root / 'queue' / 'queue'
    return [json.loads(f.read_text())['payload'] for f in sorted(folder.glob('*.json'))] if folder.is_dir() else []


def relay_log(root):
    path = root / 'home/Library/Logs/herdr-events.log' if sys.platform == 'darwin' else root / 'home/.local/state/herdr-events.log'
    return path.read_text() if path.is_file() else ''


class Heard(JobCase):
    """What the watcher hears (rex-watch.lua hands each event to fleet-job _rex-event): docs/REX.md, Status heard from Rex."""

    def setUp(self):
        super().setUp()
        mock.patch.object(rex_, 'HOOK_WAIT', 0.3).start()
        self.made_job = self.made(HERDR_EVENTS_OWNER='alpha')
        self.worker = self.started('build-x')
        self.session, self.lead = rex_.load(self.made_job)['session'], self.agent_block(self.made_job, 'lead-demo')
        self.watching()

    def watching(self, live=True):
        """The watcher's heartbeat, now: the job watched (Rex numbers each pane's turns), or not there."""
        rex_.watch_dir().mkdir(parents=True, exist_ok=True)
        rows = [f'{rex_.key(self.made_job)} watched {self.session}'] if live else []
        (rex_.watch_dir() / 'heartbeat').write_text('\n'.join([str(int(time.time()))] + rows) + '\n')

    def started(self, agent, job=None):
        job = job or self.made_job
        code, out, err = self.cli('start', job, agent, '--kind', 'codex', '--brief', self.brief(job, agent))
        self.assertEqual(code, 0, out + err)
        block = self.agent_block(job, agent)
        self.block(block, screen='line one\nthe last line')
        return block

    def hear(self, block=None, session=None, **event):
        """One event, as rex-watch.lua hands it, heard now."""
        event = {'session': session or self.session, 'block': self.worker if block is None else block, 'at': time.time(), **event}
        with mock.patch.object(sys, 'stdin', io.StringIO(json.dumps(event))):
            return self.cli('_rex-event')

    def held(self, state, **event):
        """A state that held: its transition, then its notice."""
        self.hear(event='status', state=state, **event)
        return self.hear(event='notice', state=state, **event)

    def hook(self, action, block=None, **payload):
        """The worker's own hook, through the real hook entry point, in its pane (REX_BLOCK, as Rex sets it)."""
        return self.cli('hook', '--agent', 'build-x', action, self.made_job, json.dumps(payload),  # as agents.py writes it
                        REX_BLOCK=block or self.worker)

    def inbox(self):
        path = self.made_job / 'inbox.log'
        return path.read_text().splitlines() if path.is_file() else []

    def test_each_turn_gets_one_line_whoever_writes_it_first(self):
        fallback = 'TURN build-x (heard from Rex: done)'
        self.hear(event='status', state='working')
        self.assertEqual(self.hear(event='status', state='done')[:2], (0, fallback + '\n'), 'no hook in time: the watcher writes it')
        self.hook('claude-stop', hook_event_name='StopFailure')
        self.assertEqual(self.inbox(), [fallback], 'the hook after the wait writes no second line')
        self.hear(event='status', state='working')
        self.hook('claude-stop', hook_event_name='StopFailure')
        self.hear(event='status', state='done')
        self.assertEqual(len(self.inbox()), 2, 'the hook before the turn end: its line only')
        self.assertTrue(self.inbox()[1].startswith('TURN build-x'), self.inbox())
        self.hear(event='status', state='working')
        later = threading.Timer(0.1, hooks_.claude_stop, (self.made_job, 'build-x', {'hook_event_name': 'StopFailure'}))
        with mock.patch.dict(os.environ, {'REX_BLOCK': self.worker}):
            later.start()
            self.hear(event='status', state='done')  # the hook comes while the watcher waits for it
            later.join()
        self.assertEqual(len(self.inbox()), 3)
        self.hear(event='status', state='idle')  # idle after done: no turn end
        self.hear(event='status', state='done')  # a short turn whose working Rex never reported: a turn of its own
        self.assertEqual(self.inbox()[3:], [fallback])
        self.hear(event='status', state='working')
        self.hear(event='status', state='idle')  # a fast working to idle is a turn end too
        self.assertEqual(self.inbox()[4:], ['TURN build-x (heard from Rex: idle)'])

    def test_a_hook_twice_for_one_turn_writes_one_line_and_a_fast_turn_whose_start_rex_missed_writes_its_own(self):
        self.hear(event='status', state='working')
        self.hook('claude-stop', hook_event_name='StopFailure')
        self.hook('claude-stop', hook_event_name='StopFailure')  # one turn, its hook twice
        self.hear(event='status', state='done')
        self.assertEqual(len(self.inbox()), 1, self.inbox())
        self.hear(event='status', state='idle')
        self.hear(event='status', state='done')  # at once, no working between: Rex's own turn, not the hook's
        self.assertEqual(self.inbox()[1:], ['TURN build-x (heard from Rex: done)'])
        self.hear(event='status', state='idle')
        self.hear(event='status', state='done')
        self.hook('claude-stop', hook_event_name='Stop', stop_hook_active=True)  # its hook after the watcher's line: no second
        self.assertEqual(len(self.inbox()), 3, self.inbox())

    def test_two_turns_that_block_then_go_idle_with_no_working_between_are_two_lines(self):
        for _ in range(2):
            self.hear(event='status', state='blocked', kind='permission')
            self.hear(event='status', state='idle')
        self.assertEqual(self.inbox(), ['TURN build-x (heard from Rex: idle)'] * 2)

    def test_a_turn_whose_report_is_unchanged_gets_a_line_of_its_own(self):
        report = self.made_job / 'reports' / 'build-x.md'
        report.parent.mkdir(exist_ok=True)
        report.write_text('Status: DONE\nAll of it.\n')
        record = self.made_job / 'hooks' / 'build-x.json'
        record.parent.mkdir(exist_ok=True)
        record.write_text(json.dumps({**(json.loads(record.read_text()) if record.is_file() else {}), 'reports': ['reports/build-x.md']}))
        for _ in range(2):
            self.hear(event='status', state='working')
            self.hook('claude-stop', hook_event_name='Stop', stop_hook_active=True)
            self.hear(event='status', state='done')
        self.assertEqual(self.inbox(), ['REPORT reports/build-x.md', 'TURN build-x (its report is unchanged)'],
                         'the report stands for the turn that wrote it, and only that one')

    def test_a_line_the_watcher_could_not_write_is_written_at_the_jobs_next_event_once(self):
        inbox = self.made_job / 'inbox.log'
        kept = inbox.read_text() if inbox.is_file() else ''
        inbox.unlink(missing_ok=True)
        inbox.mkdir()  # every append fails
        self.hear(event='status', state='working')
        code, out, err = self.hear(event='status', state='done')
        self.assertEqual(code, 0, err)
        self.assertIn('NOT WRITTEN TURN build-x (heard from Rex: done)', out)
        code, out, err = self.hear(event='exited', exit_code=1)
        self.assertEqual(code, 0, err)
        self.assertIn('NOT WRITTEN TURN build-x (heard from Rex: done)', out, 'tried again at the next event')
        self.assertNotIn('GONE', out, 'its GONE waits behind its TURN, so the lines keep their order')
        inbox.rmdir()
        inbox.write_text(kept)
        self.hear(event='closed')  # nothing of the ended pane counts, but its lines still due are written
        self.hear(block='', event='attach')
        self.assertEqual(self.inbox(), ['TURN build-x (heard from Rex: done)', 'GONE build-x (heard from Rex: exited exit 1)'])

    def test_with_no_watch_live_each_hook_is_its_own_turn(self):
        self.watching(live=False)
        for _ in range(3):
            self.hook('claude-stop', hook_event_name='Stop', stop_hook_active=True)
        self.assertEqual(len(self.inbox()), 3, self.inbox())
        self.watching()
        self.hear(block='', event='attach')  # Rex's state now is no turn of its own: the hooks told each one
        self.assertEqual(len(self.inbox()), 3, self.inbox())

    def test_a_line_whose_append_failed_leaves_no_claim(self):
        self.hear(event='status', state='working')
        with mock.patch.object(rex_.job_.base_, 'append', side_effect=OSError('disk full')):
            self.hook('claude-stop', hook_event_name='StopFailure')
            self.assertEqual(self.hook('session-end', reason='other')[0] != 0, True)
        self.assertEqual(self.inbox(), [])
        self.hear(event='status', state='done')
        self.hear(event='exited', exit_code=1)
        self.assertEqual(self.inbox(), ['TURN build-x (heard from Rex: done)', 'GONE build-x (heard from Rex: exited exit 1)'])

    def test_an_old_panes_late_hook_says_nothing_of_the_new_pane_of_its_name(self):
        old = self.worker
        state = self.rex_state()
        del state['blocks'][old]  # its pane closed while the watch was down: no closed heard
        self.rex_shape(**state)
        self.worker = self.started('build-x')
        self.hook('session-end', block=old, reason='other')
        self.hook('claude-stop', block=old, hook_event_name='Stop', stop_hook_active=True)
        self.assertEqual(self.inbox(), [], 'the old pane is no longer build-x')
        self.hear(event='exited', exit_code=1)
        self.assertEqual(self.inbox(), ['GONE build-x (heard from Rex: exited exit 1)'], "the new pane's own end")

    def test_each_end_gets_one_gone_line_and_a_reused_name_is_a_new_pane(self):
        self.hook('session-end', reason='other')
        self.hear(event='closed')
        self.assertEqual(self.inbox(), ['GONE build-x other'], 'its hook said it')
        state = self.rex_state()
        del state['blocks'][self.worker]
        self.rex_shape(**state)
        self.worker = self.started('build-x')  # the same name in a new pane: its old GONE line is not this pane's
        self.assertEqual(self.hear(event='exited', exit_code=-1)[1], 'GONE build-x (heard from Rex: exited exit -)\n')
        self.hook('session-end', reason='other')
        self.hear(event='closed')
        self.hear(event='status', state='done')
        self.assertEqual(self.inbox(), ['GONE build-x other', 'GONE build-x (heard from Rex: exited exit -)'],
                         'the late hook and the later events of a gone pane add nothing')

    def test_only_a_pane_stampede_opened_in_an_open_jobs_own_session_counts(self):
        other = json.loads(self.fake('new', 'other', '-c', str(self.repo), '--json', '--', 'sh').stdout)
        for event in ({'session': other['session_id'], 'block': other['initial_windows'][0]['block_ids'][0]},
                      {'block': 'block:00000000-0000-7000-8000-000000000000'},  # a pane the owner opened in the job's session
                      {'session': other['session_id']}):  # the job's pane named with another session
            self.assertEqual(self.hear(event='status', state='done', **event)[:2], (0, ''))
        self.assertEqual((self.inbox(), queued(self.root)), ([], []))
        self.assertEqual(self.cli('finish', self.made_job, 'done')[0], 0)
        self.assertEqual(self.hear(event='exited', exit_code=1)[:2], (0, ''), 'a finished job is no longer heard')
        self.assertEqual(self.inbox(), [])

    def test_the_bot_hears_each_blocked_and_dead_once_from_its_recorded_owner_and_a_turn_end_stays_home(self):
        self.hear(event='status', state='working', app='codex')
        self.held('done', app='codex')
        self.assertEqual(queued(self.root), [])
        self.assertIn('job-skip (turn end while a job is open): rex', relay_log(self.root))
        (job_.events_dir() / 'owners' / rex_.key(self.made_job)).write_text('owner=beta\n')  # retagged: the job is still alpha's
        code, out, err = self.held('blocked', kind='permission', app='codex')
        self.assertRegex(out, r'^RELAY blocked build-x: queued \S+: rex pane=\S+ state=blocked owner=alpha route=alpha\n$')
        self.assertEqual(self.hear(event='notice', state='blocked')[1], '', 'the same notice again is one event')
        self.hear(event='status', state='working')
        self.held('blocked', kind='permission')  # a second dialog within two minutes is its own event
        self.hear(event='exited', exit_code=1)
        events = queued(self.root)
        self.assertEqual([(e['state'], e['previous_state'], e['owner'], e['route']) for e in events],
                         [('blocked', 'done', 'alpha', 'alpha'), ('blocked', 'working', 'alpha', 'alpha'),
                          ('dead', 'blocked', 'alpha', 'alpha')])
        self.assertEqual(len({e['event_id'] for e in events}), 3)
        self.assertEqual(events[2]['event_id'], self.worker + ':gone')
        self.assertEqual({k: events[0][k] for k in ('source', 'pane', 'session', 'workspace', 'workspace_label', 'tab', 'agent',
                                                    'app', 'kind', 'job', 'output_tail')},
                         {'source': 'rex', 'pane': self.worker, 'session': self.session, 'workspace': rex_.key(self.made_job),
                          'workspace_label': 'demo-alpha', 'tab': 'lead', 'agent': 'build-x', 'app': 'codex', 'kind': 'permission',
                          'job': str(self.made_job), 'output_tail': 'line one\nthe last line'})
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'it never types')
        self.assertTrue(all(self.session in c for c in self.rex_calls() if c[0] not in ('new', 'whoami')), 'every call names the session')

    def test_an_alert_whose_owner_has_no_route_is_held_here_and_never_sent_elsewhere(self):
        routes = Path(os.environ['HERDR_EVENTS_ROUTES_DIR'])
        (routes / 'alpha').unlink()
        (routes / 'default').write_text('URL=http://127.0.0.1:9/default\n')
        with mock.patch.dict(os.environ, {'HERDR_EVENTS_FALLBACK_ROUTE': 'default'}):
            code, out, err = self.held('blocked', kind='permission')
        self.assertIn('RELAY blocked build-x: held (no route of its own for owner alpha', out)
        self.assertEqual(queued(self.root), [], 'neither the fallback nor the default route')
        (letter,) = (self.root / 'queue/dead').glob('*.json')
        self.assertEqual({k: v for k, v in json.loads(letter.read_text())['payload'].items() if k in ('state', 'owner')},
                         {'state': 'blocked', 'owner': 'alpha'})

    def test_a_notice_the_queue_did_not_take_is_logged_as_failed_and_sent_at_the_next_attach_once(self):
        blocker = self.root / 'queue/queue'
        blocker.parent.mkdir(parents=True, exist_ok=True)
        if blocker.is_dir():
            blocker.rmdir()
        blocker.write_text('not a folder\n')  # a queue write that fails, as on a full disk
        code, out, err = self.held('blocked', kind='permission')
        self.assertIn('RELAY blocked build-x: queue-write-failed: rex pane=', out)
        blocker.unlink()
        self.block(self.worker, records=[{'state': 'blocked', 'kind': 'permission'}])
        self.hear(block='', event='attach')
        self.hear(block='', event='attach')
        self.assertEqual([(e['agent'], e['state']) for e in queued(self.root)], [('build-x', 'blocked')])

    def test_a_separate_blocked_record_keeps_the_pane_blocked_and_its_notice_goes(self):
        self.hear(event='status', state='working', record='')
        self.hear(event='status', state='blocked', record='perm', kind='permission')
        self.hear(event='notice', state='blocked', record='perm', kind='permission')
        self.hear(event='status', state='idle', record='')  # the program's own record: blocked still wins
        self.hear(event='notice', state='idle', record='')
        self.assertEqual(self.inbox(), [], 'no turn end while a record is blocked')
        self.assertEqual([(e['state'], e.get('kind')) for e in queued(self.root)], [('blocked', 'permission')])
        self.hear(event='removed', record='perm')  # its dialog is gone: the pane is what its other record says
        self.assertEqual(self.inbox(), ['TURN build-x (heard from Rex: idle)'])
        self.hear(event='removed', record='')  # no record left: the last state stands
        self.hear(event='exited', exit_code=1)
        self.assertEqual(len(queued(self.root)), 1, 'idle at its end: not dead')

    def test_a_program_that_exits_while_blocked_is_dead_though_its_record_goes_first(self):
        for event in ({'event': 'status', 'state': 'working', 'record': ''}, {'event': 'status', 'state': 'blocked', 'record': ''},
                      {'event': 'notice', 'state': 'blocked', 'record': ''}, {'event': 'removed', 'record': ''},
                      {'event': 'exited', 'exit_code': 1}, {'event': 'closed'}):  # the order Rex 1.0.2 sent on 6 Dec 2026
            self.hear(**event)
        self.assertEqual([e['state'] for e in queued(self.root)], ['blocked', 'dead'])

    def test_what_a_new_pane_reported_before_it_was_on_record_is_heard_once_it_is(self):
        self.rex_shape(**{**self.rex_state(), 'on_start': {'build-y': [{'state': 'blocked', 'kind': 'permission', 'app': 'codex'}],
                                                         'build-z': []}})
        code, out, err = self.cli('start', self.made_job, 'build-y', '--kind', 'codex', '--brief', self.brief(self.made_job, 'build-y'))
        self.assertTrue(out.startswith('BLOCKED build-y: Rex shows it at a dialog'), out)
        self.assertNotIn('RELAY', out, "the watcher's lines stay out of start's own")
        self.assertEqual([(e['agent'], e['state'], e.get('kind')) for e in queued(self.root)], [('build-y', 'blocked', 'permission')])
        self.hear(block='', event='attach')
        self.assertEqual(len(queued(self.root)), 1, 'once')
        code, out, err = self.cli('start', self.made_job, 'build-z', '--kind', 'codex', '--brief', self.brief(self.made_job, 'build-z'))
        self.assertTrue(out.startswith('NO_STATUS build-z'), out)
        self.hear(block='', event='attach')
        self.assertEqual(len(queued(self.root)), 1, 'no status is no proof of a dialog: no alert')

    def test_finish_waits_for_an_event_being_heard_so_its_alert_goes_before_the_summary_and_a_later_one_counts_for_nothing(self):
        self.hear(event='status', state='working')
        real, in_flight, go = rex_.heard, threading.Event(), threading.Event()

        def slow(event):  # the watcher handed the exit over just before finish: it is heard while finish starts
            in_flight.set()
            go.wait(10)
            return real(event)
        exited = {'session': self.session, 'block': self.worker, 'event': 'exited', 'exit_code': 1, 'at': time.time()}
        with mock.patch.object(rex_, 'heard', side_effect=slow), mock.patch.object(sys, 'stdin', io.StringIO(json.dumps(exited))), \
                contextlib.redirect_stdout(io.StringIO()):
            watcher = threading.Thread(target=cli_.main, args=(['_rex-event'],))
            watcher.start()
            self.assertTrue(in_flight.wait(10))
            finisher = threading.Thread(target=cli_.main, args=(['finish', str(self.made_job), 'End of job'],))
            finisher.start()
            time.sleep(1)
            self.assertEqual(queued(self.root), [], 'finish waits for the event already handed over')
            go.set()
            watcher.join(10)
            finisher.join(10)
        self.assertTrue((self.made_job / 'finished').is_file())
        self.assertEqual([e['state'] for e in queued(self.root)], ['dead', 'done'])
        self.assertEqual(self.hear(event='closed')[:2], (0, ''), 'after finish, an event of the job counts for nothing')
        self.assertEqual(len(queued(self.root)), 2)

    def test_finish_only_queues_under_its_lock_and_sends_once_the_lock_is_free(self):
        log, lock = self.root / 'flushes', self.made_job / 'rex-finish.lock'
        flusher = Path.home() / '.local/bin/herdr-event-flush'  # the one herdr-event-post's fast path runs: here, a probe
        flusher.parent.mkdir(parents=True, exist_ok=True)
        flusher.write_text(f'#!/usr/bin/env python3\nimport fcntl\nf = open({str(lock)!r}, "a")\ntry:\n'
                           f'    fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)\n    said = "free"\nexcept OSError:\n    said = "held"\n'
                           f'open({str(log)!r}, "a").write(said + "\\n")\n')
        flusher.chmod(0o755)
        self.hear(event='status', state='working')
        with mock.patch.object(rex_, 'relay', return_value=False):
            self.hear(event='exited', exit_code=1)  # its dead alert waits in the pane's record for finish
        self.assertEqual(self.cli('finish', self.made_job, 'End of job')[0], 0)
        self.assertEqual(log.read_text().splitlines(), ['free'], 'a slow send never holds the watcher off: one flush, after')
        self.assertEqual([e['state'] for e in queued(self.root)], ['dead', 'done'])

    def test_a_pane_registered_while_finish_runs_sends_nothing_after_the_summary(self):
        self.rex_shape(**{**self.rex_state(), 'on_start': {'build-y': [{'state': 'blocked', 'kind': 'permission', 'app': 'codex'}]}})
        real, posted, go = owner_.post_event, threading.Event(), threading.Event()

        def held(job, owner, fields, **options):  # finish has queued its done, and has not cleared the job yet
            real(job, owner, fields, **options)
            posted.set()
            go.wait(10)
        brief = self.brief(self.made_job, 'build-y')
        with mock.patch.object(owner_, 'post_event', side_effect=held), contextlib.redirect_stdout(io.StringIO()):
            finisher = threading.Thread(target=cli_.main, args=(['finish', str(self.made_job), 'End of job'],))
            finisher.start()
            self.assertTrue(posted.wait(10))
            starter = threading.Thread(target=cli_.main, args=(['start', str(self.made_job), 'build-y', '--kind', 'codex',
                                                                '--brief', str(brief)],))
            starter.start()
            time.sleep(1.5)
            go.set()
            finisher.join(10)
            starter.join(10)
        self.assertEqual([e['state'] for e in queued(self.root)], ['done'], 'no alert of its panes after its done')

    def test_a_dialog_a_new_pane_showed_before_it_was_on_record_is_heard_though_the_first_read_failed(self):
        self.rex_shape(**{**self.rex_state(), 'on_start': {'build-y': [{'state': 'blocked', 'kind': 'permission', 'app': 'codex'}]}})
        real, reads = rex_.records, []

        def once_slow(pane):
            reads.append(pane.block)
            if len(reads) == 1:  # the read at registration: Rex did not answer in time
                raise rex_.RexError('rex block call did not answer (timed out)')
            return real(pane)
        with mock.patch.object(rex_, 'records', side_effect=once_slow):
            code, out, err = self.cli('start', self.made_job, 'build-y', '--kind', 'codex', '--brief', self.brief(self.made_job, 'build-y'))
        self.assertTrue(out.startswith('BLOCKED build-y'), out + err)
        self.assertEqual(rex_.pane_record(self.made_job, self.agent_block(self.made_job, 'build-y')).get('state'), 'blocked')
        self.assertEqual([(e['agent'], e['state']) for e in queued(self.root)], [('build-y', 'blocked')], 'its dialog reaches the bot')

    def test_after_the_start_a_new_pane_is_read_again_until_rex_answers(self):
        self.rex_shape(**{**self.rex_state(), 'on_start': {'build-y': [{'state': 'blocked', 'kind': 'permission', 'app': 'codex'}]}})
        real, reads = rex_.records, []

        def flaky(pane):  # registration's read, start's own, then the first read after: two misses around a reply
            reads.append(pane.block)
            if len(reads) in (1, 3):
                raise rex_.RexError('rex block call did not answer (timed out)')
            return real(pane)
        with mock.patch.object(rex_, 'records', side_effect=flaky):
            code, out, err = self.cli('start', self.made_job, 'build-y', '--kind', 'codex', '--brief', self.brief(self.made_job, 'build-y'))
        self.assertTrue(out.startswith('BLOCKED build-y'), out + err)
        self.assertEqual([(e['agent'], e['state']) for e in queued(self.root)], [('build-y', 'blocked')], 'its dialog reaches the bot')

    def test_a_worker_whose_program_ended_in_a_pane_rex_keeps_open_is_read_at_an_attach(self):
        self.hear(event='status', state='working')
        self.hear(event='exited', exit_code=0)
        self.assertIn(self.worker, self.rex_state()['blocks'], 'its pane stays (--keep-open), with records Rex can read')
        rex_.keep(rex_.watch_dir() / 'listener' / rex_.key(self.made_job), 'after-a-restart')
        self.assertIn('ATTACH ok', self.hear(block='', event='attach', listener='after-a-restart')[1])
        self.assertEqual(rex_.acked(rex_.key(self.made_job)), 'after-a-restart', 'the job is watched again')

    def test_the_lua_attaches_again_unless_the_handler_said_ok_or_stale(self):
        """No Lua runs in the suite: rex-watch.lua's stop is checked against the two replies after which attach() is done."""
        lua = rex_.WATCH.read_text()
        self.assertIn('if not (said:find("ATTACH ok", 1, true) or said:find("ATTACH stale", 1, true)) then', lua)
        self.assertNotIn('said:find("ATTACH retry"', lua, 'a handler that timed out or said nothing tries again too')

    def test_records_removed_together_are_one_change_so_a_blocked_pane_that_exits_is_dead(self):
        self.hear(event='status', record='', state='idle')
        self.hear(event='status', record='perm', state='blocked', kind='permission')
        self.hear(event='removed', records=['perm', ''])  # one removal callback, its permission record listed first
        self.assertEqual(json.loads((self.made_job / 'rex-events.json').read_text())[self.worker]['records'], {}, 'both are gone')
        self.hear(event='exited', exit_code=1)
        self.assertEqual(self.inbox(), ['GONE build-x (heard from Rex: exited exit 1)'], 'no turn end: it was blocked when it went')
        self.assertEqual([(e['state'], e['previous_state']) for e in queued(self.root)], [('dead', 'blocked')])

    def test_a_snapshot_read_before_a_newer_event_of_its_pane_never_overwrites_it(self):
        real, raced = rex_.records, []

        def racing(pane):
            found = real(pane)
            if not raced:  # between this read and its snapshot, Rex moves on and the watcher hears it first
                raced.append(found)
                self.block(self.worker, records=[{'state': 'blocked', 'kind': 'permission'}])
                self.hear(event='status', record='', state='blocked', kind='permission')
            return found
        self.block(self.worker, records=[{'state': 'idle'}])
        with mock.patch.object(rex_, 'records', racing):
            rex_.registered(self.made_job, self.worker)
        self.assertEqual(raced, [[{'state': 'idle'}]])
        self.assertEqual(json.loads((self.made_job / 'rex-events.json').read_text())[self.worker]['state'], 'blocked')
        self.hear(event='notice', record='', state='blocked', kind='permission')
        self.assertEqual([e['state'] for e in queued(self.root)], ['blocked'], 'its dialog reaches the bot once')

    def test_an_attach_reads_every_record_of_a_pane(self):
        self.block(self.worker, records=[{'state': 'idle', 'app': 'codex'}, {'state': 'blocked', 'kind': 'permission', 'app': 'codex'}])
        self.hear(block='', event='attach')
        self.hear(block='', event='attach')
        self.assertEqual([(e['state'], e.get('kind')) for e in queued(self.root)], [('blocked', 'permission')])
        self.block(self.worker, records=[{'state': 'idle', 'app': 'codex'}])
        self.hear(block='', event='attach')  # its dialog ended while the watch was down, and no hook told that turn's end
        self.assertEqual(self.inbox(), ['TURN build-x (heard from Rex: idle)'])
        self.hear(event='status', state='working', record='')
        self.hear(event='status', state='done', record='')
        self.assertEqual(self.inbox()[1:], ['TURN build-x (heard from Rex: done)'])

    def queue_fails(self):
        """Every queue write fails from now, as on a full disk, until the file it returns is removed."""
        blocker = self.root / 'queue/queue'
        blocker.parent.mkdir(parents=True, exist_ok=True)
        if blocker.is_dir():
            for left in blocker.iterdir():
                left.unlink()
            blocker.rmdir()
        blocker.write_text('not a folder\n')
        return blocker

    def test_a_dead_alert_the_queue_did_not_take_is_kept_and_sent_once_after_its_pane_closed(self):
        self.hear(event='status', state='working')
        blocker = self.queue_fails()
        code, out, err = self.hear(event='exited', exit_code=1)
        self.assertIn('RELAY dead build-x: queue-write-failed: rex pane=', out)
        self.assertIn('GONE build-x (heard from Rex: exited exit 1)', self.inbox())
        blocker.unlink()
        self.hear(event='closed')  # an ended pane's later event counts for nothing, but its alert still waiting goes
        self.assertEqual([(e['agent'], e['state'], e['event_id']) for e in queued(self.root)], [('build-x', 'dead', self.worker + ':gone')])
        self.hear(block='', event='attach')
        self.hear(block='', event='attach')
        self.assertEqual(len(queued(self.root)), 1, 'sent once')
        self.assertEqual(self.inbox().count('GONE build-x (heard from Rex: exited exit 1)'), 1)

    def dead_letters(self):
        return [json.loads(f.read_text()) for f in sorted((self.root / 'queue/dead').glob('*.json'))]

    def test_finish_with_no_url_for_its_bot_holds_the_summary_here_and_still_finishes(self):
        (Path(os.environ['HERDR_EVENTS_ROUTES_DIR']) / 'alpha').write_text('KEY=\n')
        code, out, err = self.cli('finish', self.made_job, 'the summary')
        self.assertEqual(code, 0, out + err)
        self.assertTrue((self.made_job / 'finished').is_file())
        self.assertEqual(queued(self.root), [])
        self.assertEqual([(d['route'], d['payload']['state'], d['payload']['summary']) for d in self.dead_letters()],
                         [('alpha', 'done', 'the summary')])

    def test_a_summary_queued_for_a_route_that_then_loses_its_url_is_held_by_the_flusher(self):
        self.assertEqual(self.cli('finish', self.made_job, 'the summary')[0], 0)
        self.assertEqual([(e['state'], e['summary']) for e in queued(self.root)], [('done', 'the summary')])
        (Path(os.environ['HERDR_EVENTS_ROUTES_DIR']) / 'alpha').unlink()
        flushed = subprocess.run([str(ROOT / 'skills/grokbot-stampede/scripts/herdr-event-flush')], capture_output=True, text=True,
                                 timeout=60)
        self.assertEqual(flushed.returncode, 0, flushed.stderr)
        self.assertEqual(queued(self.root), [])
        self.assertEqual([(d['route'], d['payload']['summary']) for d in self.dead_letters()], [('alpha', 'the summary')])

    def test_finish_sends_an_alert_still_waiting_before_its_summary_and_refuses_while_the_queue_fails(self):
        self.hear(event='status', state='working')
        blocker = self.queue_fails()
        self.hear(event='exited', exit_code=1)
        code, out, err = self.cli('finish', self.made_job, 'the summary')
        self.assertEqual(code, 2, out + err)
        self.assertIn('1 alert of its panes is not queued for alpha', err)
        self.assertFalse((self.made_job / 'finished').exists(), 'not finished: a finish again sends both')
        blocker.unlink()
        code, out, err = self.cli('finish', self.made_job, 'the summary')
        self.assertEqual(code, 0, out + err)
        self.assertEqual([(e['source'], e['state']) for e in queued(self.root)], [('rex', 'dead'), ('stampede', 'done')])
        self.assertEqual(json.loads((self.made_job / 'rex-events.json').read_text())[self.worker].get('pending'), {})

    def test_a_notice_the_queue_did_not_take_goes_at_the_jobs_next_event_after_its_state_changed(self):
        blocker = self.queue_fails()
        self.assertIn('queue-write-failed', self.held('blocked', kind='permission')[1])
        self.hear(event='status', state='working')  # still failing: still kept
        blocker.unlink()
        self.hear(block=self.lead, event='status', state='working')  # any event of the job
        self.assertEqual([(e['agent'], e['state'], e.get('kind')) for e in queued(self.root)], [('build-x', 'blocked', 'permission')])
        self.hear(block='', event='attach')
        self.assertEqual(len(queued(self.root)), 1, 'sent once')

    def test_a_local_and_a_front_door_jobs_rex_events_stay_on_the_machine(self):
        (Path(os.environ['HERDR_EVENTS_ROUTES_DIR']) / 'default').write_text('URL=http://127.0.0.1:9/default\n')
        for flags in ((), ('--front-door',)):
            name = 'local' + str(len(flags))
            job = self.made(*flags, name=name)
            self.worker, self.session = self.started('build-x', job), rex_.load(job)['session']
            self.hear(event='status', state='working')
            self.assertEqual(self.held('blocked', kind='permission')[1], '')
            self.hear(event='exited', exit_code=1)
            self.assertEqual(self.cli('finish', job, 'the summary stays here')[0], 0)
        self.assertEqual(queued(self.root), [])
        self.assertNotIn('rex pane=', relay_log(self.root))
        self.assertNotIn('the summary stays here', relay_log(self.root))

    def test_an_agent_that_exits_0_by_itself_is_not_dead(self):
        self.hear(event='status', state='working')
        self.hear(event='exited', exit_code=0)
        self.assertEqual(queued(self.root), [])

    def test_the_leads_turn_end_starts_a_deliverer_only_for_lines_its_hook_did_not_take(self):
        self.hear(block=self.lead, event='status', state='working')
        self.hear(block=self.lead, event='status', state='done')
        self.kicked.assert_not_called()
        self.assertEqual(self.inbox(), [], 'no TURN line for the lead itself')
        rex_.job_.base_.append(self.made_job / 'inbox.log', 'REPORT reports/build-x.md')
        self.hear(block=self.lead, event='status', state='working')
        self.hear(block=self.lead, event='status', state='idle')
        self.kicked.assert_called_once_with(self.made_job)
        self.assertTrue(rex_.lead_alive(self.made_job))
        self.hear(block=self.lead, event='exited', exit_code=0)
        self.assertFalse(rex_.lead_alive(self.made_job), 'Rex keeps its last status after an exit: the watcher heard it end')
        self.assertNotIn('GONE lead-demo', '\n'.join(self.inbox()))

    def test_attach_reads_each_panes_state_once_so_a_lead_already_at_a_dialog_is_reported(self):
        self.block(self.lead, records=[{'state': 'blocked', 'kind': 'permission', 'app': 'claude-code'}])
        self.hear(block='', event='attach')
        self.hear(block='', event='attach')  # attached again: nothing new
        self.assertEqual([(e['agent'], e['state'], e['kind']) for e in queued(self.root)], [('lead-demo', 'blocked', 'permission')])
        state = self.rex_state()
        del state['blocks'][self.worker]
        self.rex_shape(**state)
        self.hear(block='', event='attach')  # its pane closed while nothing watched
        self.assertEqual(self.inbox(), ['GONE build-x (heard from Rex: pane closed)'])


class DeliverRex(JobCase):
    """The backstop for a Claude lead's file hook on Rex: an UNREAD line in each file the hook missed; nothing is typed."""

    def setUp(self):
        super().setUp()
        mock.patch.object(tui_, 'HOOK_GRACE', 0).start()
        self.made_job = self.made()
        rex_.job_.base_.append(self.made_job / 'inbox.log', 'TURN build-x')
        self.assertEqual(self.cli('tell', self.made_job, 'lead', 'yes, merge it')[0], 0)

    def wake(self, path):
        """The lead's file hook, through its real entry point: (exit, what it hands the lead)."""
        code, out, err = self.cli('hook', '--agent', 'lead-demo', 'wake', self.made_job, json.dumps({'file_path': str(path)}))
        return code, err.splitlines()

    def test_each_file_the_hook_missed_gets_one_unread_line_and_its_hook_then_takes_every_line_once(self):
        self.assertEqual(tui_.deliver(self.made_job), 0)
        reply, log = self.made_job / 'inbox/lead-demo.md', self.made_job / 'inbox.log'
        self.assertEqual(log.read_text().splitlines()[-1],
                         'UNREAD lead-demo: your file hook did not take the 1 line(s) before this one in inbox.log; they come with it')
        code, lines = self.wake(reply)
        self.assertEqual(code, 2)
        self.assertTrue(any('yes, merge it' in line for line in lines), lines)
        self.assertEqual(lines[-1], 'UNREAD lead-demo: your file hook did not take the 1 line(s) before this one in lead-demo.md; '
                                    'they come with it')
        self.assertEqual(self.wake(reply), (0, []), 'once')
        self.assertEqual(self.wake(log)[1][0], 'TURN build-x')
        self.assertEqual(self.wake(log), (0, []))
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'nothing typed into the lead')
        self.assertEqual(self.kicked.call_count, 1, 'only by tell: the UNREAD lines start no deliverer')

    def test_lines_the_hook_took_get_nothing(self):
        for path, lines, end in tui_.unread(self.made_job, 'lead-demo'):
            tui_.mark_read(self.made_job, 'lead-demo', path.resolve(), end, lines)
        self.assertEqual(tui_.deliver(self.made_job), 0)
        self.assertEqual((self.made_job / 'inbox.log').read_text().splitlines(), ['TURN build-x'])


class CodexLead(JobCase):
    """A Codex lead on Rex: a typed lead. Its pointer is its first prompt, each new inbox line is typed into its pane, the
    session's focused pane (rex.TYPE_INTO_FOCUSED_LEAD), once it is idle with an empty prompt, and only the recorded yes counts."""

    def setUp(self):
        super().setUp()
        for name, value in (('DELIVER_EVERY', 0.05), ('DELIVER_FOR', 0.5)):
            mock.patch.object(tui_, name, value).start()
        self.gave_up = mock.patch.object(tui_, 'gave_up').start()

    def codex_job(self, *flags, **env):
        job = self.made('--lead', 'codex', *flags, **env)
        self.lead_block = self.agent_block(job, 'lead-demo')
        self.block(self.lead_block, screen=CODEX_EMPTY, records=[{'state': 'idle', 'updated_at': 't1'}])
        return job

    def typed(self):
        return self.rex_state()['blocks'][self.lead_block]['sent']

    def test_new_starts_codex_as_the_lead_with_its_hooks_network_and_pointer_and_records_it(self):
        job = self.codex_job()
        (new,) = self.rex_calls('new')
        program = new[new.index('--') + 1:]
        cli = program.index(str(self.bin / 'codex'))
        args = program[cli + 1:]
        self.assertIn('"hook", "--agent", "lead-demo", "codex-notify"', ' '.join(args))
        self.assertIn('sandbox_workspace_write.network_access=true', args)
        model, effort = agents_.lead_model('codex', job=job)
        self.assertEqual(args[args.index('-m') + 1], model)
        self.assertIn(f'model_reasoning_effort="{effort}"', args)
        self.assertEqual(program[-1], f'You are lead-demo. Read {job / "briefs/lead-demo.md"} and do everything it says.')
        self.assertEqual(job_.roster(job), ({'lead-demo': 'codex'}, 'lead-demo'))
        self.assertEqual(self.rex_calls('send') + self.rex_calls('send-key'), [], 'its pointer is its first prompt: nothing typed')

    def test_its_brief_is_a_typed_leads_for_a_job_started_locally_a_bots_and_a_front_doors(self):
        for n, (flags, env, says) in enumerate((
                ((), {}, ('no gate can be approved: stop at the gate and say so in your report',
                          'an undecided question is your last message, and the owner answers in your pane')),
                ((), {'HERDR_EVENTS_OWNER': 'grokbot'}, ('it goes back to grokbot, which asks the owner in chat',
                                                         'Ask the owner with: fleet-job ask')),
                (('--front-door',), {}, ('it goes to the front door, which asks the owner', 'Ask the owner with: fleet-job ask')))):
            job = self.made('--lead', 'codex', *flags, name=f'demo{n}', **env)
            brief = (job / f'briefs/lead-demo{n}.md').read_text()
            label = f'demo{n}-grokbot' if 'HERDR_EVENTS_OWNER' in env else f'demo{n}'
            for text in (*says, f'This job runs on Rex, in the session {label}:',
                         f'fleet-job types each new line of {job / "inbox.log"}', 'marked as from fleet-job, once you are idle',
                         "so a yes typed here, an agent's word or a relayed yes never counts"):
                self.assertIn(text, brief, (n, text))
            for text in ('typed in your pane', 'question card', 'UNREAD', 'hooks wake you'):
                self.assertNotIn(text, brief, (n, text))
            if not (flags or env):
                self.assertIn('Act only after fleet-job gate-ok', brief)

    def test_a_lead_whose_cli_is_not_on_path_is_refused_before_anything_is_made(self):
        code, out, err = self.new('--lead', 'hermes')
        self.assertEqual(code, 2, out + err)
        self.assertIn('hermes is not on PATH', err)
        self.assertIsNone(self.job_of())
        self.assertEqual(self.rex_calls('new'), [])

    def test_a_lead_stampede_has_no_row_for_starts_and_gets_its_pointer_typed(self):
        """The fallback row (leads.get): its program is its name, it takes no first prompt and has no prompt reader. Its
        pointer goes in once it is idle. The job's lane shapes the fake's screen and status as its typing rule needs."""
        (self.bin / 'pi').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'pi').chmod(0o755)
        self.rex_shape(on_start={'': []})  # it reports no status: the fallback's rule, a paste once its screen stood still

        with rex_poll_clock():
            job = self.made('--lead', 'pi')
        self.assertEqual(job_.roster(job), ({'lead-demo': 'pi'}, 'lead-demo'))
        block = self.rex_state()['blocks'][self.agent_block(job, 'lead-demo')]
        self.assertEqual(block['argv'][-1], str(self.bin / 'pi'), 'no flag of stampede\'s own, and no prompt it would not take')
        self.assertEqual(block['sent'], [f'You are lead-demo. Read {job / "briefs/lead-demo.md"} and do everything it says.'])

    def test_a_lead_with_no_first_prompt_at_a_dialog_is_told_its_brief_is_still_to_go_in(self):
        (self.bin / 'pi').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'pi').chmod(0o755)
        self.rex_shape(on_start={'': [{'state': 'blocked', 'kind': 'permission'}]})
        code, out, err = self.new('--lead', 'pi')
        job = self.job_of()
        self.assertIn(f'its CLI takes no first prompt, so its brief has not reached it: then stampede tell {job} lead', out)
        self.assertNotIn('is its first prompt', out)
        self.assertEqual(self.rex_state()['blocks'][self.agent_block(job, 'lead-demo')]['sent'], [], 'nothing typed at a dialog')

    def test_its_inbox_is_typed_into_its_focused_pane_once_idle_with_an_empty_prompt_and_the_offsets_move(self):
        job = self.codex_job()
        self.assertTrue(rex_.focused(rex_.Pane(rex_.load(job).get('server'), rex_.load(job)['session'], self.lead_block)), 'the lead is its session\'s focused pane')
        code, out, err = self.cli('tell', job, 'lead', 'GATE 1 yes')
        self.assertEqual((code, out), (0, 'DELIVERED lead-demo (inbox file; typed into its pane once it is idle)\n'))
        rex_.job_.base_.append(job / 'inbox.log', 'TURN build-x')
        self.rex_shape(on_enter={self.lead_block: [{'records': [{'state': 'working'}]}]})
        self.assertEqual(tui_.deliver(job), 0)
        self.assertEqual(self.typed(), ['[fleet-job inbox for lead-demo, not typed by the owner] lead-demo.md: GATE 1 yes '
                                        'inbox.log: TURN build-x'])
        self.assertEqual(tui_.unread(job, 'lead-demo'), [], 'the offsets moved')
        self.assertEqual(tui_.deliver(job), 0)
        self.assertEqual(len(self.typed()), 1, 'once')

    def test_nothing_is_typed_while_it_works_is_blocked_or_holds_a_draft_and_it_is_delivered_once_that_clears(self):
        job = self.codex_job()
        rex_.job_.base_.append(job / 'inbox.log', 'TURN build-x')
        for fields in ({'records': [{'state': 'working'}]}, {'records': [{'state': 'blocked', 'kind': 'permission'}]},
                       {'screen': CODEX_DRAFT}):
            self.block(self.lead_block, **{'screen': CODEX_EMPTY, 'records': [{'state': 'idle'}], **fields})
            self.assertEqual(tui_.deliver(job), 3, fields)
            self.assertEqual((self.typed(), self.rex_state()['blocks'][self.lead_block]['keys']), ([], []), 'no key, no clear')
        self.assertEqual(self.gave_up.call_count, 3)
        self.assertEqual(len(tui_.unread(job, 'lead-demo')), 1, 'still unread')
        self.block(self.lead_block, records=[{'state': 'working'}])
        mock.patch.object(tui_, 'DELIVER_FOR', 10).start()
        waiting = threading.Thread(target=tui_.deliver, args=(job,))
        waiting.start()
        time.sleep(0.3)
        self.assertEqual(self.typed(), [])
        self.rex_shape(on_enter={self.lead_block: [{'records': [{'state': 'working'}]}]})
        self.block(self.lead_block, screen=CODEX_EMPTY, records=[{'state': 'idle', 'updated_at': 't2'}])  # its turn ended, the draft sent
        waiting.join(10)
        self.assertFalse(waiting.is_alive())
        self.assertEqual(self.typed(), ['[fleet-job inbox for lead-demo, not typed by the owner] inbox.log: TURN build-x'])

    def test_the_focus_exception_is_the_leads_only_and_can_be_switched_off(self):
        job = self.codex_job()
        session = rex_.load(job)['session']
        self.assertEqual(rex_.send(job, 'lead-demo', 'go', 'codex'), (False, 'FAILED lead-demo (the owner is focused on its pane)'))
        code, out, err = self.cli('start', job, 'build-x', '--kind', 'codex', '--brief', self.brief(job, 'build-x'))
        self.assertEqual(code, 0, out + err)
        worker = self.agent_block(job, 'build-x')
        state = self.rex_state()
        state['sessions'][session]['windows'][state['blocks'][worker]['window']]['focused'] = worker
        self.rex_shape(**state)
        self.block(worker, screen=CODEX_EMPTY, records=[{'state': 'idle'}])
        self.assertEqual(self.cli('tell', job, 'build-x', 'go')[1], 'FAILED build-x (the owner is focused on its pane)\n')
        self.block(worker, records=[{'state': 'idle'}])
        rex_.job_.base_.append(job / 'inbox.log', 'TURN build-x')
        state = self.rex_state()
        state['sessions'][session]['windows'][state['blocks'][self.lead_block]['window']]['focused'] = self.lead_block
        self.rex_shape(**state)
        with mock.patch.object(rex_, 'TYPE_INTO_FOCUSED_LEAD', False):
            self.assertEqual(tui_.deliver(job), 3)
        self.assertEqual(self.typed(), [])

    def test_a_restarted_lead_on_the_other_cli_gets_its_brief_rewritten_for_rex(self):
        job = self.codex_job()
        brief = job / 'briefs/lead-demo.md'
        for kind, says, never in (('claude', 'when they miss a line fleet-job writes an UNREAD line', 'fleet-job types each new line'),
                                  ('codex', 'fleet-job types each new line', 'UNREAD')):
            state = self.rex_state()
            del state['blocks'][self.agent_block(job, 'lead-demo')]  # the owner closed the old lead's pane
            self.rex_shape(**state)
            code, out, err = self.cli('start', job, 'lead-demo', '--kind', kind, '--brief', brief)
            self.assertEqual(code, 0, out + err)
            text = brief.read_text()
            self.assertIn(says, text, kind)
            self.assertNotIn(never, text, kind)
            self.assertIn('This job runs on Rex, in the session demo:', text, kind)
            self.assertEqual(job_.roster(job)[0]['lead-demo'], kind)


class AnyLead(JobCase):
    """A lead of any kind on Rex (docs/REX.md, A lead of any kind): typed into under the strictest rule its pane allows,
    chosen by what it reports now. acme is a CLI stampede has no row for; it has no prompt reader."""

    def setUp(self):
        super().setUp()
        for name, value in (('DELIVER_EVERY', 0.05), ('DELIVER_FOR', 0.5)):
            mock.patch.object(tui_, name, value).start()
        self.gave_up = mock.patch.object(tui_, 'gave_up').start()
        (self.bin / 'acme').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'acme').chmod(0o755)

    def acme(self, *flags, records=None, on_enter=None):
        """new --rex --lead acme: (exit, output, job, the lead's block)."""
        if records is not None:
            self.rex_shape(on_start={'': records})
        if on_enter is not None:
            self.rex_shape(on_enter={'lead-demo': on_enter})
        code, out, err = self.new('--lead', 'acme', *flags)
        job = self.job_of()
        self.lead_block = self.agent_block(job, 'lead-demo')
        return code, out + err, job

    def pane(self):
        return self.rex_state()['blocks'][self.lead_block]

    def send(self, job, text='TURN build-x'):
        return rex_.send(job, 'lead-demo', text, 'acme', lead=True)

    def test_a_lead_without_a_prompt_reader_pastes_on_the_saved_server(self):
        server = 'unix:///run/rex/other.sock'
        self.rex_shape(servers={server: 'host:here'})
        code, out, job = self.acme('--rex-server', server, on_enter=[{'records': [{'state': 'working'}]}])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.pane()['keys'], ['enter'])
        self.assertEqual([verb for target, verb in self.rex_servers() if target != server], ['whoami'])
        self.assertTrue(any(call[1] == 'call' and 'input' in call for call in self.rex_calls('block')))

    def test_with_a_status_and_no_reader_its_pointer_is_pasted_entered_once_it_shows_and_counts_once_the_status_moves(self):
        code, out, job = self.acme(on_enter=[{'records': [{'state': 'working'}]}])
        self.assertEqual(code, 0, out)
        pointer = f'You are lead-demo. Read {job / "briefs/lead-demo.md"} and do everything it says.'
        self.assertEqual((self.pane()['sent'], self.pane()['keys']), ([pointer], ['enter']))
        self.assertEqual(self.rex_calls('send'), [], 'a paste, never keys')
        self.assertIn(['block', 'call', '-s', rex_.load(job)['session'], '-b', self.lead_block, 'input',
                       json.dumps({'parts': [{'paste': pointer}]})], self.rex_calls('block'))
        lines = out.strip().splitlines()
        self.assertEqual(lines[-2], "stampede cannot read lead-demo's prompt: it pastes a line only while Rex shows lead-demo idle "
                                    'or done, presses Enter only once the paste shows, and a draft left in its prompt goes with that line')
        self.assertEqual(lines[-1], f'lead-demo {job}')
        code, out, err = self.cli('new', '--rex', '--json', '--lead', 'acme', '--file', self.root / 'ask.md', '--cwd', self.repo,
                                  '--name', 'demo2')
        self.assertEqual(code, 1, out + err)  # the status never moved for this one: its pointer did not count
        self.assertIn('status before: idle, now: idle; the line may sit in its prompt', out)

    def test_json_carries_what_stampede_cannot_see(self):
        self.rex_shape(on_start={'': []})
        (self.root / 'ask.md').write_text('Fix the login bug\n')
        code, out, err = self.cli('new', '--rex', '--json', '--lead', 'acme', '--file', self.root / 'ask.md', '--cwd', self.repo)
        self.assertEqual(code, 0, out + err)
        self.assertIn('lead-', out)
        self.assertIn('"unseen": "lead-', out)
        self.assertIn('reports no status to Rex', out)

    def test_nothing_is_pasted_while_it_works_is_blocked_or_has_no_bracketed_paste(self):
        code, out, job = self.acme(on_enter=[{'records': [{'state': 'working'}]}])
        sent = self.pane()['sent'][:]
        for fields, why in (({'records': [{'state': 'working'}]}, 'working: tell it after its turn'),
                            ({'records': [{'state': 'blocked'}]}, 'blocked at a dialog: the owner answers it in Rex'),
                            ({'paste': False}, 'its program has not turned on bracketed paste, so a paste would arrive as keys: '
                                               'stampede types nothing')):
            self.block(self.lead_block, **{'records': [{'state': 'idle'}], 'paste': True, **fields})
            self.assertEqual(self.send(job), (False, f'FAILED lead-demo ({why})'), why)
            self.assertEqual((self.pane()['sent'], self.pane()['keys']), (sent, ['enter']), 'nothing pasted, no key')

    def test_a_paste_that_does_not_show_gets_no_enter_and_nothing_more_is_typed_until_the_screen_changes(self):
        code, out, job = self.acme(on_enter=[{'records': [{'state': 'working'}]}, {'records': [{'state': 'working'}]}])
        self.block(self.lead_block, records=[{'state': 'idle', 'updated_at': 't2'}], echo=False, screen='> ')
        ok, line = self.send(job)
        self.assertEqual((ok, line), (False, 'FAILED lead-demo (the paste did not show on its screen, so no Enter was pressed; it may '
                                             'sit in its prompt: nothing more is typed there until its screen changes)'))
        self.assertEqual((len(self.pane()['sent']), self.pane()['keys']), (2, ['enter']), 'pasted once, no Enter')
        self.assertEqual(self.send(job), (False, 'FAILED lead-demo (a line stampede pasted may still sit in its prompt: nothing more '
                                                 'is typed there until its screen changes)'))
        self.assertEqual(len(self.pane()['sent']), 2, 'no second paste over it')
        self.block(self.lead_block, echo=True, screen='> \n(the owner cleared it)')
        self.assertEqual(self.send(job), (True, 'SUBMITTED lead-demo'))
        self.assertEqual(self.pane()['keys'], ['enter', 'enter'])

    def test_review_r3_a_screen_rex_does_not_give_after_the_paste_still_holds_the_pane(self):
        code, out, job = self.acme(on_enter=[{'records': [{'state': 'working'}]}, {'records': [{'state': 'working'}]}])
        self.block(self.lead_block, records=[{'state': 'idle', 'updated_at': 't2'}], screen='> ')
        real, pasted = rex_.screen, []

        def screen(*args, **kwargs):
            if pasted:
                raise rex_.RexError('rex capture did not answer')
            return real(*args, **kwargs)
        calls = rex_.call
        with mock.patch.object(rex_, 'screen', side_effect=screen), \
                mock.patch.object(rex_, 'call', side_effect=lambda pane, m, a=None: (pasted.append(m) if m == 'input' else None)
                                  or calls(pane, m, a)):
            ok, line = self.send(job)
        self.assertEqual((ok, line), (False, 'FAILED lead-demo (rex capture did not answer)'))
        self.assertEqual(len(self.pane()['sent']), 2, 'its pointer, then this one paste')
        for _ in range(2):
            self.assertEqual(self.send(job), (False, 'FAILED lead-demo (a line stampede pasted may still sit in its prompt: nothing '
                                                     'more is typed there until its screen changes)'))
        self.assertEqual(len(self.pane()['sent']), 2, 'no second paste while its screen is the one first seen after it')
        self.block(self.lead_block, screen='> \n(the owner sent or cleared it)')
        self.assertEqual(self.send(job)[0], True)

    def test_with_no_status_it_is_pasted_only_while_its_program_runs_and_its_screen_stands_still(self):
        with rex_poll_clock():
            code, out, job = self.acme(records=[])
        self.assertEqual(code, 0, out)
        self.assertIn('lead-demo reports no status to Rex, so stampede cannot see whether it works, waits at a dialog or holds a '
                      'draft: it pastes a line only while its program runs and its screen stands still, presses Enter only once the '
                      'paste shows, and a draft left in its prompt goes with that line', out)
        self.assertNotIn('NO_STATUS', out)
        self.assertEqual(len(self.pane()['sent']), 1, 'its pointer')
        frames = iter(range(1000))
        with mock.patch.object(rex_, 'screen', side_effect=lambda *a, **k: f'frame {next(frames)}'):
            self.assertEqual(self.send(job), (False, 'FAILED lead-demo (it reports no status and its screen is moving: tell it once it '
                                                     'stands still)'))
        self.block(self.lead_block, exit={'exit_code': 0})
        self.assertEqual(self.send(job), (False, 'FAILED lead-demo (its program is not running)'))
        self.assertEqual(len(self.pane()['sent']), 1, 'nothing pasted')
        self.block(self.lead_block, exit=None)
        self.assertEqual(self.send(job), (True, 'SUBMITTED lead-demo'), 'pasted, shown, entered, and its screen moved')
        self.assertEqual((len(self.pane()['sent']), self.pane()['keys']), (2, ['enter', 'enter']))

    def test_with_no_status_a_line_its_screen_did_not_take_is_held(self):
        with rex_poll_clock():
            code, out, job = self.acme(records=[])
        self.rex_shape(on_enter={self.lead_block: [{}]})  # the Enter changed nothing on its screen
        self.assertEqual(self.send(job), (False, 'FAILED lead-demo (its screen did not move after the Enter; the line may sit in its '
                                                 'prompt: nothing more is typed there until its screen changes)'))
        self.assertIn('a line stampede pasted may still sit in its prompt', self.send(job)[1])
        self.assertEqual(len(self.pane()['sent']), 2, 'its pointer and one line, no second paste')

    def test_a_lead_with_a_reader_and_no_status_is_typed_only_into_a_prompt_that_reads_empty(self):
        self.rex_shape(on_start={'': []})
        job = self.made('--lead', 'codex')
        block = self.agent_block(job, 'lead-demo')
        self.block(block, screen=CODEX_DRAFT, records=[])
        self.assertEqual(rex_.send(job, 'lead-demo', 'go', 'codex', lead=True),
                         (False, 'FAILED lead-demo (a draft is in its prompt, or a prompt stampede does not know: stampede never clears one)'))
        self.assertEqual(rex_.send(job, 'lead-demo', 'go', 'codex'),
                         (False, 'FAILED lead-demo (not a live agent: nothing in its pane reports a status)'), 'only the lead')
        self.assertEqual(self.rex_state()['blocks'][block]['sent'], [])

    def test_its_inbox_is_delivered_by_its_rule_and_the_offsets_move_only_once_it_counts(self):
        code, out, job = self.acme(records=[])
        rex_.job_.base_.append(job / 'inbox.log', 'TURN build-x')
        self.rex_shape(on_enter={self.lead_block: [{}]})
        self.assertEqual(tui_.deliver(job), 3)
        self.assertEqual(len(tui_.unread(job, 'lead-demo')), 1, 'its screen did not move: still unread')
        self.block(self.lead_block, screen='(its screen changed)')
        self.assertEqual(tui_.deliver(job), 0)
        self.assertEqual(tui_.unread(job, 'lead-demo'), [])
        self.assertEqual(self.pane()['sent'][-1], '[fleet-job inbox for lead-demo, not typed by the owner] inbox.log: TURN build-x')

    def test_a_restarted_lead_of_any_kind_starts_and_says_what_stampede_cannot_see(self):
        with rex_poll_clock():
            code, out, job = self.acme(records=[])
        state = self.rex_state()
        del state['blocks'][self.lead_block]  # the owner closed the old lead's pane
        self.rex_shape(**{**state, 'on_start': {'lead-demo': []}})
        with rex_poll_clock():
            code, out, err = self.cli('start', job, 'lead-demo', '--kind', 'acme', '--brief', job / 'briefs/lead-demo.md')
        self.assertEqual(code, 0, out + err)
        self.assertIn('lead-demo reports no status to Rex', out)
        self.assertIn('STARTED lead-demo (Rex pane', out)

    def test_a_lead_with_no_status_is_waited_for_and_gone_only_once_its_program_ended(self):
        code, out, job = self.acme('--front-door', records=[])
        self.assertTrue(rex_.lead_alive(job))
        code, out, err = self.cli('wait', job, '--timeout', '1')
        self.assertIn('TIMEOUT', out)
        self.assertNotIn('LEAD_GONE', out)
        with contextlib.redirect_stdout(io.StringIO()):
            rex_.heard({'event': 'exited', 'session': rex_.load(job)['session'], 'block': self.lead_block, 'exit_code': 0,
                        'at': time.time()})
        self.assertFalse(rex_.lead_alive(job))
        self.assertEqual(rex_.pane_record(job, self.lead_block).get('pending'), None, 'an exit 0 is no dead alert')


class StartWait(RexCase):
    """rex.wait_started for a lead of any kind: Claude's MCP Esc is Claude's alone, and a quiet lead counts as started."""

    def wait(self, kind, screen='', records=()):
        job, session, worker = self.paned_job(kind, screen, records)
        out = io.StringIO()
        began = time.monotonic()
        with contextlib.redirect_stdout(out):
            started = rex_.wait_started(rex_.Pane(rex_.load(job).get('server'), session, worker), kind)
        return started, time.monotonic() - began, self.rex_state()['blocks'][worker]['keys'], worker

    def test_only_a_claude_agent_gets_the_esc_whatever_another_agents_screen_reads(self):
        mcp = (ROOT / 'tests/fixtures/claude-2.1.352/mcp-one-w120.txt').read_text()
        for kind, records, then in (('codex', [{'state': 'idle'}], 'started'), ('acme', [{'state': 'blocked'}], 'blocked'),
                                    ('codex', [], '')):
            started, _, keys, _ = self.wait(kind, mcp, records)
            self.assertEqual((started, keys), (then, []), kind)
        self.assertEqual(self.wait('claude', mcp, [{'state': 'idle'}])[2], ['esc'])

    def test_a_kind_with_no_reader_and_no_status_is_quiet_once_its_screen_stood_still_and_only_while_it_runs(self):
        mock.patch.object(rex_, 'START_WAIT', 5).start()
        started, took, keys, _ = self.wait('acme', 'acme 1.0 ready')
        self.assertEqual((started, keys), ('quiet', []))
        self.assertLess(took, 2, 'well before START_WAIT')
        mock.patch.object(rex_, 'START_WAIT', 1).start()
        self.assertEqual(self.wait('codex')[0], '', 'a kind with a reader reports a status, or is not started yet')
        job, session, worker = self.paned_job('acme', '', ())
        self.block(worker, exit={'exit_code': 1})
        self.assertEqual(rex_.wait_started(rex_.Pane(rex_.load(job).get('server'), session, worker), 'acme'), '', 'a program that ended is not quiet')

    def test_review_r6_a_worker_is_never_quiet_and_waits_for_its_first_record(self):
        mock.patch.object(rex_, 'START_WAIT', 3).start()
        job, session, worker = self.paned_job('codex', CODEX_EMPTY, ())
        later = threading.Timer(1, lambda: self.block(worker, records=[{'state': 'idle'}]))
        later.start()
        self.addCleanup(later.cancel)
        self.assertEqual(rex_.wait_started(rex_.Pane(rex_.load(job).get('server'), session, worker), 'codex', worker=True), 'started', 'its first record came after QUIET')
        job, session, worker = self.paned_job('codex', CODEX_EMPTY, ())
        self.assertEqual(rex_.wait_started(rex_.Pane(rex_.load(job).get('server'), session, worker), 'codex'), 'quiet', 'a lead at the same screen is quiet')

    def test_a_kind_with_a_reader_and_no_status_is_quiet_only_at_a_prompt_that_reads_empty(self):
        mock.patch.dict(leads_.ROWS, {'gem': leads_.Lead('gem', empty=lambda shown: shown.endswith('> '))}).start()
        mock.patch.object(rex_, 'START_WAIT', 5).start()
        started, took, keys, _ = self.wait('gem', 'gem ready\n> ')
        self.assertEqual((started, keys), ('quiet', []))
        self.assertLess(took, 2)
        mock.patch.object(rex_, 'START_WAIT', 1).start()
        for screen in ('Do you trust the files in this folder?', '> my draft'):
            self.assertEqual(self.wait('gem', screen)[0], '', screen)


class ReaderNoStatusLead(JobCase):
    """A lead whose prompt stampede reads and that reports no status (Gemini with no hooks): STARTED, told the truth."""

    def setUp(self):
        super().setUp()
        (self.bin / 'gem').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'gem').chmod(0o755)
        mock.patch.dict(leads_.ROWS, {'gem': leads_.Lead('gem', (), first=(), empty=lambda shown: shown.rstrip('\n').endswith('> '))}).start()

    def test_review_r2_with_a_reader_a_line_counts_only_once_its_prompt_reads_empty_again(self):
        self.rex_shape(on_start={'': []})
        with mock.patch.object(rex_, 'screen', return_value='gem ready\n> '):
            self.assertEqual(self.new('--lead', 'gem')[0], 0)
        job = self.job_of()
        block = self.agent_block(job, 'lead-demo')
        self.block(block, screen='gem ready\n> ')
        self.rex_shape(on_enter={block: [{'screen': 'gem ready\n> \n> TURN build-x\nclock 10:01'}]})  # moved, line still in it
        ok, line = rex_.send(job, 'lead-demo', 'TURN build-x', 'gem', lead=True)
        self.assertEqual((ok, line), (False, 'FAILED lead-demo (its prompt still holds text after the Enter; the line may sit in '
                                             'its prompt: nothing more is typed there until its screen changes)'))
        self.block(block, screen='gem ready\n> ')  # the owner sent or cleared it
        self.assertEqual(rex_.send(job, 'lead-demo', 'TURN build-x', 'gem', lead=True), (True, 'SUBMITTED lead-demo'),
                         'the fake takes the line on Enter: its prompt reads empty again')

    def test_review_r2_on_geminis_own_screens_a_line_that_opens_its_dialog_at_once_counts(self):
        """At the recheck: the Enter is followed at once by Gemini's permission dialog, which stays. The sent line shows
        in a band there, but no prompt holds it, so it counts and is never typed again. A prompt that still holds the
        line while something else on the screen moved does not count, as before."""
        folder = ROOT / 'tests/fixtures/gemini-0.74.1'
        empty, line = (folder / 'empty-fresh.txt').read_text(), 'SHELL touch probe2.txt'
        pasted = (folder / 'draft-one-line.txt').read_text().replace('hello draft', line)
        for then, said in (((folder / 'draft-dialog.txt').read_text(), (True, 'SUBMITTED lead-demo')),
                           (pasted + '\nclock 10:01', (False, 'FAILED lead-demo (its prompt still holds text after the Enter; the line '
                                                      'may sit in its prompt: nothing more is typed there until its screen changes)'))):
            screens = iter([empty, empty, pasted])
            with self.subTest(said[0]), mock.patch.object(rex_, 'screen', side_effect=lambda *_: next(screens, then)), \
                    mock.patch.object(rex_, 'running', return_value=True), mock.patch.object(rex_, 'pastes', return_value=True), \
                    mock.patch.object(rex_, 'call'), mock.patch.object(rex_, 'rex'):
                self.assertEqual(rex_.paste('lead-demo', rex_.Pane('', 's', 'b'), line, leads_.gemini_prompt_empty, None, None), said)

    def test_it_starts_at_its_empty_prompt_with_a_line_that_sends_no_draft_and_a_dialog_is_no_status(self):
        self.rex_shape(on_start={'': []})
        with rex_poll_clock(), mock.patch.object(rex_, 'screen', return_value='gem ready\n> '):
            code, out, err = self.new('--lead', 'gem')
        self.assertEqual(code, 0, out + err)
        line = ('lead-demo reports no status to Rex, so stampede cannot see whether it works or waits at a dialog: it pastes a '
                'line only while its program runs, its screen stands still and its prompt reads empty, and presses Enter only '
                'once the paste shows')
        self.assertEqual(out.strip().splitlines()[-2:], [line, f'lead-demo {self.job_of()}'])
        self.assertNotIn('draft', line)
        with mock.patch.object(rex_, 'screen', return_value='Do you trust the files in this folder?'):
            code, out, err = self.new('--lead', 'gem', name='demo2')
        self.assertIn('NO_STATUS lead-demo2: no status yet after', out)


class Watch(JobCase):
    def stub(self, body):
        stub = self.root / 'stub-rex'
        stub.write_text('#!/bin/bash\nprintf "%s\\n" "$STAMPEDE_REX_LISTENER" >> "$0.tokens"\n'
                        'printf "%s|%s|%s\\n" "$*" "$STAMPEDE_REX_HANDLER" "$STAMPEDE_REX_SESSION" >> "$0.calls"\n' + body)
        stub.chmod(0o755)
        return stub, Path(str(stub) + '.calls')

    def watched(self, stub, looks, env=None):
        """rex_.watch() with REX=stub (or env instead); looks(n) runs at the n-th pause between looks, and may raise
        KeyboardInterrupt."""
        home, count, sleep = self.root / 'events-home', [], time.sleep

        def look(seconds):
            if seconds != rex_.WATCH_EVERY:
                return sleep(seconds)
            count.append(seconds)
            looks(len(count), home)
        with mock.patch.dict(os.environ, {**({'REX': str(stub)} if env is None else env), 'HERDR_EVENTS_HOME': str(home)}), \
                mock.patch.object(rex_.time, 'sleep', look), self.assertRaises(KeyboardInterrupt), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            rex_.watch()
        return [line.split(' ', 1)[1] for line in said.getvalue().splitlines()], home

    @staticmethod
    def until(check):
        for _ in range(200):
            if check():
                return True
            time.sleep(0.05)
        return False

    def test_a_missing_rex_cli_is_one_line_and_exit_1(self):
        self.made()
        with mock.patch.dict(os.environ, {'REX': str(self.root / 'no-rex'), 'HERDR_EVENTS_HOME': str(self.root / 'events-home')}), \
                contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rex_.watch(), 1)
        self.assertEqual(said.getvalue(), f'herdr-event-rex: {self.root / "no-rex"} not found: REX in the environment names no program; '
                                          "set it to the Rex CLI's full path, or remove it to look on PATH and where Rex installs it\n")

    def test_with_rex_unset_it_runs_the_cli_the_resolver_finds(self):
        job = self.made()
        stub, _ = self.stub('exec sleep 60\n')
        pane = self.root / 'pane-bin'
        pane.mkdir()
        (pane / 'rex').symlink_to(stub)
        calls = pane / 'rex.calls'   # the stub logs beside the name it ran as

        def looks(n, home):
            self.until(calls.is_file)
            raise KeyboardInterrupt
        (self.bin / 'rex').unlink()   # RexCase's fake, on PATH and named by REX
        with mock.patch.dict(os.environ):
            del os.environ['REX']
            self.watched(stub, looks, env={'REX_BIN_DIR': str(pane)})
        self.assertEqual(calls.read_text().split('|')[0], f'--autostart=false do -s {rex_.load(job)["session"]} {rex_.WATCH}')

    def test_listener_uses_each_jobs_server_and_ignores_the_watchers_environment(self):
        server = 'unix:///run/rex/other.sock'
        self.rex_shape(servers={server: 'host:here'})
        other = self.made('--rex-server', server, name='other')
        local = self.made(name='local')
        stub, calls = self.stub('echo "${REX_SERVER-unset}" >> "$0.servers"\nexec sleep 60\n')
        servers = Path(str(stub) + '.servers')

        def looks(n, home):
            self.assertTrue(self.until(lambda: servers.is_file() and len(servers.read_text().splitlines()) == 2))
            raise KeyboardInterrupt
        self.watched(stub, looks, env={'REX': str(stub), 'REX_SERVER': 'ssh://elsewhere'})
        self.assertEqual(servers.read_text().splitlines(), ['unset', 'unset'])
        self.assertCountEqual([row.split('|')[0] for row in calls.read_text().splitlines()],
                              [f'--autostart=false -S {server} do -s {rex_.load(other)["session"]} {rex_.WATCH}',
                               f'--autostart=false do -s {rex_.load(local)["session"]} {rex_.WATCH}'])

    def test_one_rex_do_per_open_job_naming_its_session_until_finish_and_a_heartbeat_per_job(self):
        job = self.made()
        stub, calls = self.stub('exec sleep 60\n')
        session, key = rex_.load(job)['session'], rex_.key(job)

        def looks(n, home):
            if n == 1:
                self.until(calls.is_file)
                self.assertEqual((home / 'rex/heartbeat').read_text().splitlines()[1:], [f'{key} attaching {session}'])
                (job_.events_dir() / 'jobs' / key).unlink()
            else:
                raise KeyboardInterrupt
        said, home = self.watched(stub, looks)
        self.assertEqual(calls.read_text().splitlines(),
                         [f'--autostart=false do -s {session} {rex_.WATCH}|{rex_.base_.SCRIPTS / "fleet-job"}|{session}'])
        self.assertEqual(said, [f'watching {session} for {job}', f'stopped watching {session}: its job is finished'])
        beat = (home / 'rex/heartbeat').read_text().splitlines()
        self.assertEqual(beat[1:], [], 'its watch stopped once the job was finished')
        self.assertLess(time.time() - int(beat[0]), 60)
        with (home / 'rex/watch.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            second = subprocess.run([str(ROOT / 'skills/fleet/scripts/fleet-job'), '_rex-watch'], capture_output=True,
                                    text=True, timeout=30, env={**os.environ, 'HERDR_EVENTS_HOME': str(home)})
        self.assertEqual((second.returncode, second.stdout.strip()), (0, 'herdr-event-rex is already running'))

    def test_a_watch_that_ends_starts_again_restart_after_seconds_after_it_ended_not_after_it_began(self):
        job = self.made()
        stub, calls = self.stub('while [ -f "$0.hold" ]; do sleep 0.05; done\nexit 3\n')
        Path(str(stub) + '.hold').touch()
        clock, key = [0.0], rex_.key(job)

        def beat(home):
            return (home / 'rex/heartbeat').read_text().splitlines()[1].split()[1]

        def looks(n, home):
            rows = calls.read_text().splitlines() if calls.is_file() else []
            if n == 1:
                self.assertTrue(self.until(calls.is_file))
                Path(str(stub) + '.hold').unlink()  # its rex do ends, long after it began
                clock[0] = 100.0
                time.sleep(0.5)
            elif n == 2:
                self.assertEqual((len(rows), beat(home)), (1, 'down'), 'not started again the moment it was seen ended')
                clock[0] = 100.0 + rex_.RESTART_AFTER - 1
            elif n == 3:
                self.assertEqual(len(rows), 1)
                Path(str(stub) + '.hold').touch()
                clock[0] = 100.0 + rex_.RESTART_AFTER
            elif n == 4:
                self.assertTrue(self.until(lambda: len(calls.read_text().splitlines()) == 2))
                clock[0] += rex_.WATCH_EVERY
            else:
                self.assertEqual(beat(home), 'attaching', 'running is not watched: only its attach says so')
                Path(str(stub) + '.hold').unlink()
                raise KeyboardInterrupt
        with mock.patch.object(rex_.time, 'monotonic', lambda: clock[0]):
            said, _ = self.watched(stub, looks)
        session = rex_.load(job)['session']
        self.assertIn(f'the watch of {session} ended (exit 3): again in {rex_.RESTART_AFTER}s', said)
        self.assertEqual(said.count(f'watching {session} for {job}'), 2)

    def test_a_job_is_watched_only_once_its_current_listener_read_every_pane_and_no_old_one_undoes_it(self):
        job = self.made()
        stub, calls = self.stub('exec sleep 60\n')
        session, key, tokens = rex_.load(job)['session'], rex_.key(job), Path(str(stub) + '.tokens')
        fake = os.environ['REX']  # the handler reads the fake Rex; the watch runs the stub

        def beat(home):
            return (home / 'rex/heartbeat').read_text().splitlines()[1].split()[1]

        def attach(listener, home):
            """The handler's attach for listener, as the Lua hands it: whether the job is watched then, and what it said."""
            with mock.patch.dict(os.environ, {'HERDR_EVENTS_HOME': str(home), 'REX': fake}), \
                    contextlib.redirect_stdout(io.StringIO()) as said:
                rex_.heard({'event': 'attach', 'session': session, 'block': '', 'listener': listener})
                return rex_.watched(job), said.getvalue()

        def looks(n, home):
            current = tokens.read_text().split()[0] if tokens.is_file() else ''
            if n == 1:
                self.assertTrue(self.until(tokens.is_file))
                current = tokens.read_text().split()[0]
                self.assertEqual((home / 'rex/listener' / key).read_text().strip(), current, 'the token it expects, before the child')
                self.assertEqual(beat(home), 'attaching')
                watched, said = attach('an-old-listener', home)
                self.assertFalse(watched, 'another listener says nothing of this one')
                self.assertIn('ATTACH stale', said)
            elif n == 2:
                self.assertEqual(beat(home), 'attaching')
                self.block(rex_.load(job)['agents']['lead-demo']['block'], fail=1)  # Rex does not answer: not every pane read
                watched, said = attach(current, home)
                self.assertFalse(watched)
                self.assertIn('ATTACH retry', said, 'the Lua tries again, later')
            elif n == 3:
                self.assertEqual(beat(home), 'attaching')
                self.block(rex_.load(job)['agents']['lead-demo']['block'], fail=None)
                self.assertIn('ATTACH ok', attach(current, home)[1])
            elif n == 4:
                self.assertEqual(beat(home), 'watched')
                watched, said = attach('an-old-listener', home)  # a late attach of an earlier watch
                self.assertTrue(watched, 'an older token never replaces the ack')
                self.assertIn('ATTACH stale', said)
                self.assertEqual((home / 'rex/ack' / key).read_text().strip(), current)
                (job_.events_dir() / 'jobs' / key).unlink()
            else:
                self.assertFalse((home / 'rex/ack' / key).exists(), 'a finished job keeps no acknowledgement')
                self.assertFalse((home / 'rex/listener' / key).exists())
                raise KeyboardInterrupt
        self.watched(stub, looks)

    def test_a_watch_that_will_not_stop_is_killed_and_the_others_go_on(self):
        job = self.made()
        stub, calls = self.stub("trap '' TERM\nwhile :; do sleep 0.05; done\n")
        mock.patch.object(rex_, 'STOP_WAIT', 0.3).start()
        began = time.monotonic()

        def looks(n, home):
            if n == 1:
                self.assertTrue(self.until(calls.is_file))
                time.sleep(0.2)  # its TERM trap is in place
                (job_.events_dir() / 'jobs' / rex_.key(job)).unlink()
            else:
                raise KeyboardInterrupt
        said, _ = self.watched(stub, looks)
        self.assertIn('stopped watching', said[-1])
        self.assertLess(time.monotonic() - began, 10)


class RexRelayScripts(Shell):
    """The relay's scripts take a Rex job's key, rex- and 12 hex, as they take a Core job's."""
    KEY = 'rex-0123456789ab'

    def setUp(self):
        super().setUp()
        (self.events / 'routes/alpha').write_text('URL=http://127.0.0.1:9/never\n')
        self.fake('herdr', f'echo "$*" >> "{self.home}/herdr-calls"\ncase "$1 $2" in\n'
                           '  "agent list") echo \'{"result":{"agents":[]}}\';;\n'
                           '  "workspace list") echo \'{"result":{"workspaces":[{"workspace_id":"w1"}]}}\';;\nesac\n')

    def post(self, *flags, **event):
        return self.run_script('herdr-event-post', *flags, json.dumps(event), HERDR_EVENTS_ROUTES_DIR=str(self.events / 'routes'))

    def queued(self):
        return [json.loads(p.read_text()) for p in sorted((self.home / 'queue/queue').glob('*.json'))] \
            if (self.home / 'queue/queue').is_dir() else []

    def job(self, owner=None):
        """A Rex job's folder as new leaves it: its workspace file names the key, its owner file the bot that started it."""
        job = self.home / 'jobs/demo'
        job.mkdir(parents=True)
        (job / 'workspace').write_text(self.KEY + '\n')
        if owner:
            (job / 'owner').write_text(owner + '\n')
        return job

    def dead(self):
        folder = self.home / 'queue/dead'
        return [json.loads(p.read_text()) for p in sorted(folder.glob('*.json'))] if folder.is_dir() else []

    def pane(self, job=None, **more):
        """The environment of an agent's Rex pane stampede started: its block, the job's key and the job's folder."""
        env = {'REX_BLOCK': 'block:01a2-77', 'STAMPEDE_JOB_KEY': self.KEY, 'HERDR_EVENTS_ROUTES_DIR': str(self.events / 'routes')}
        return {**env, **({'STAMPEDE_JOB_DIR': str(job)} if job else {}), **more}

    def claude(self, job=None, **event):
        return self.run_script('herdr-event-claude-hook', stdin=json.dumps(event), **self.pane(job, HERDR_EVENTS_FALLBACK_ROUTE='backup'))

    def routes(self, *names):
        for name in names:
            (self.events / 'routes' / name).write_text('URL=http://127.0.0.1:9/never\n')

    def test_a_rex_keys_events_go_only_to_the_bot_in_its_jobs_owner_file_never_by_its_tag(self):
        job = self.job('alpha')
        (self.events / 'owners' / self.KEY).write_text('owner=beta\n')  # the tag, which can change, is never read for it
        self.routes('beta')
        self.post(source='rex', state='blocked', pane='block:1', workspace=self.KEY, job=str(job))
        (self.events / 'jobs' / self.KEY).write_text(f'{job}\n')
        for state in ('done', 'idle'):
            self.post(source='rex', state=state, pane='block:2', workspace=self.KEY)
        self.post(source='rex', state='dead', pane='block:2', workspace=self.KEY)  # no job named: the open job's marker
        self.assertEqual([(q['route'], q['payload']['state'], q['payload']['owner']) for q in self.queued()],
                         [('alpha', 'blocked', 'alpha'), ('alpha', 'dead', 'alpha')])
        self.assertEqual(self.log().count('job-skip'), 2)
        other = self.home / 'other'
        other.mkdir()
        (other / 'workspace').write_text('rex-ba9876543210\n')
        (other / 'owner').write_text('beta\n')
        self.post(source='rex', state='dead', pane='block:3', workspace=self.KEY, job=str(other))  # another job's folder
        self.assertEqual(len(self.queued()), 3, "its key's own job, by the marker, not the folder of another key")
        self.assertEqual(self.queued()[-1]['route'], 'alpha')

    def test_the_agent_hooks_in_a_rex_pane_name_its_block_key_and_job_so_its_turn_ends_stay_home_while_the_job_is_open(self):
        """The owner's Claude and Codex relay hooks in a Rex pane stampede started name the pane by REX_BLOCK, the job by
        STAMPEDE_JOB_KEY and its folder by STAMPEDE_JOB_DIR: a plain turn end of an open bot's job never wakes the bot."""
        self.link('herdr-event-post')
        job = self.job('alpha')
        (self.events / 'jobs' / self.KEY).write_text(f'{job}\n')
        stop = json.dumps({'hook_event_name': 'Stop', 'session_id': 's1', 'cwd': '/repo'})
        self.run_script('herdr-event-claude-hook', stdin=stop, **self.pane(job))
        self.run_script('herdr-event-codex-notify', json.dumps({'type': 'agent-turn-complete'}), **self.pane(job))
        self.assertEqual(self.queued(), [], 'a plain turn end of an open job stays on the machine')
        self.assertEqual(self.log().count('job-skip'), 2)
        self.assertIn(f'claude pane=block:01a2-77 state=Stop workspace={self.KEY}', self.log())
        self.claude(job, hook_event_name='StopFailure', session_id='s1', error='rate_limit')
        (event,) = self.queued()
        self.assertEqual((event['route'], event['payload']['pane'], event['payload']['workspace'], event['payload']['job']),
                         ('alpha', 'block:01a2-77', self.KEY, str(job)))
        self.run_script('herdr-event-claude-hook', stdin=stop, REX_BLOCK='block:01a2-78')  # a Rex pane stampede did not start
        self.assertIn('claude pane=s1 state=Stop', self.log())

    def test_a_rex_job_with_no_bot_sends_nothing_from_any_hook_open_or_finished(self):
        """The review's probes: StopFailure and a permission Notification while open, Stop and a Codex turn with its own
        rollout once finished, all of a job started locally, with a default and a fallback route there to take them."""
        self.link('herdr-event-post')
        self.routes('default', 'backup')
        job = self.job()
        (self.events / 'jobs' / self.KEY).write_text(f'{job}\n')
        self.claude(job, hook_event_name='StopFailure', session_id='s1', error='rate_limit', last_assistant_message='the plan')
        self.claude(job, hook_event_name='Notification', session_id='s1', notification_type='permission_prompt', message='May I?')
        (self.events / 'jobs' / self.KEY).unlink()  # finished
        self.claude(job, hook_event_name='Stop', session_id='s1', last_assistant_message='the summary')
        rollout = self.home / 'codex/sessions/2026/12/06/rollout-x-t1.jsonl'
        rollout.parent.mkdir(parents=True)
        rollout.write_text('{"payload":{}}\n')
        turn = json.dumps({'type': 'agent-turn-complete', 'thread-id': 't1', 'last-assistant-message': 'its own words'})
        self.run_script('herdr-event-codex-notify', turn, **self.pane(job, CODEX_HOME=str(self.home / 'codex')))
        self.claude(hook_event_name='Stop', session_id='s1')  # an older pane, no folder named, and no marker: still nothing
        self.assertEqual((self.queued(), self.dead()), ([], []))
        self.assertEqual(self.log().count('rex-local (a Rex job with no bot of its own: nothing leaves this machine)'), 5)

    def test_a_bots_rex_events_with_no_route_of_its_own_are_held_here_and_a_hold_stands_for_no_send(self):
        """alpha's job with alpha's route gone: its hook's permission notice and the watcher's blocked alert for the same
        episode are each held here, never sent to the fallback or default; once the route is back, the hook's notice
        goes, and the watcher's alert for that episode is then its hook's, to the same route."""
        self.link('herdr-event-post')
        (self.events / 'routes/alpha').unlink()
        self.routes('default', 'backup')
        job = self.job('alpha')
        (self.events / 'jobs' / self.KEY).write_text(f'{job}\n')
        permission = dict(hook_event_name='Notification', session_id='s1', notification_type='permission_prompt', message='May I?')
        alert = json.dumps({'source': 'rex', 'state': 'blocked', 'pane': 'block:01a2-77', 'workspace': self.KEY, 'job': str(job),
                            'event_id': 'block:01a2-77:3'})
        watcher = lambda: self.run_script('herdr-event-post', '--owned', alert, HERDR_EVENTS_ROUTES_DIR=str(self.events / 'routes'),
                                          HERDR_EVENTS_FALLBACK_ROUTE='backup')
        self.claude(job, **permission)
        self.assertEqual(watcher().returncode, 0)
        self.assertEqual(self.queued(), [])
        self.assertEqual([(d['route'], d['payload']['state']) for d in self.dead()], [('alpha', 'Notification'), ('alpha', 'blocked')])
        self.assertNotIn('its hook sent this episode', self.log())
        self.routes('alpha')
        self.claude(job, **permission)
        self.assertEqual(watcher().returncode, 0)
        self.assertEqual([(q['route'], q['payload']['state']) for q in self.queued()], [('alpha', 'Notification')])
        self.assertIn('dedupe-skip (its hook sent this episode)', self.log())

    def test_a_failed_queue_write_counts_as_no_send(self):
        self.link('herdr-event-post')
        job = self.job('alpha')
        blocker = self.home / 'queue/queue'
        blocker.parent.mkdir(parents=True)
        blocker.write_text('not a folder\n')
        failure = dict(hook_event_name='StopFailure', session_id='s1', error='rate_limit')
        self.claude(job, **failure)
        self.assertIn('queue-write-failed', self.log())
        blocker.unlink()
        self.claude(job, **failure)
        self.assertEqual([q['payload']['state'] for q in self.queued()], ['StopFailure'])

    def test_a_malformed_rex_key_is_refused_on_the_strict_route(self):
        for bad in ('rex-0123', 'rex-0123456789AB', 'rex-0123456789abc'):
            result = self.post('--strict', source='stampede', state='question', workspace=bad, owner='alpha', ask='x')
            self.assertEqual(result.returncode, 6, bad)
            self.assertIn('want a workspace id, hc-<12 hex> or rex-<12 hex>', result.stderr)
        self.assertEqual(self.queued(), [])

    def test_an_event_that_names_itself_rex_but_binds_to_no_rex_job_is_dropped_here(self):
        (self.events / 'routes/default').write_text('URL=http://127.0.0.1:9/default\n')
        for event in ({'source': 'claude', 'state': 'StopFailure', 'workspace': 'rex-0123', 'pane': 'block:01a2-77'},  # the probe
                      {'source': 'claude', 'state': 'StopFailure', 'pane': 'block:01a2-77'},  # a Rex pane, no key
                      {'source': 'rex', 'state': 'dead', 'pane': 'block:01a2-77', 'workspace': 'w1'}):  # Rex's own, no key
            result = self.post(**event)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.queued(), [], event)
            self.assertIn('rex-dropped (an event of a Rex pane with no valid Rex job key', self.log())
        result = self.post('--strict', source='stampede', state='question', pane='block:01a2-77', owner='alpha', ask='x')
        self.assertEqual(result.returncode, 6, 'strict, it is refused')
        self.assertIn('an event of a Rex pane with no valid Rex job key', result.stderr)
        self.assertEqual(self.queued(), [])

    def test_owner_sets_a_rex_tag_only_while_its_job_is_open_and_never_asks_herdr(self):
        refused = self.run_script('herdr-events-owner', self.KEY, 'alpha')
        self.assertEqual((refused.returncode, refused.stderr.strip()), (2, f'no open job {self.KEY} (no marker in {self.events}/jobs)'))
        (self.events / 'jobs' / self.KEY).write_text('/jobs/demo\n')
        self.assertEqual(self.run_script('herdr-events-owner', self.KEY, 'alpha').returncode, 0)
        self.assertEqual((self.events / 'owners' / self.KEY).read_text(), 'owner=alpha\n')
        self.assertFalse((self.home / 'herdr-calls').exists())

    def test_the_watchdog_keeps_a_rex_tag_while_its_job_is_open_and_drops_it_a_day_after(self):
        self.link('herdr-event-post', 'herdr-event-sweep')
        done, live = self.KEY, 'rex-ba9876543210'
        for name in (done, live):
            (self.events / 'owners' / name).write_text('owner=alpha\n')
        (self.events / 'jobs' / live).write_text('/jobs/live\n')
        gone = self.home / '.local/state/herdr-events/watchdog/gone'
        self.assertEqual(self.run_script('herdr-event-watchdog', HC_SOCKET=str(self.home / 'no.sock')).returncode, 0)
        self.assertEqual(sorted(p.name for p in (self.events / 'owners').iterdir()), sorted([done, live]), 'a day first')
        (gone / done).write_text(f'{int(time.time()) - 90000}\n')
        self.assertEqual(self.run_script('herdr-event-watchdog', HC_SOCKET=str(self.home / 'no.sock')).returncode, 0)
        self.assertEqual([p.name for p in (self.events / 'owners').iterdir()], [live])
        self.assertIn(f'removed stale owner tag {done} (owner=alpha, Rex job finished 24h)', self.log())

    def test_an_owned_alert_queued_for_a_route_that_then_lost_its_url_is_held_here_by_the_flusher(self):
        job = self.job('alpha')
        result = self.post('--owned', source='rex', state='dead', pane='block:01a2-77', workspace=self.KEY, job=str(job),
                           agent='build-x', event_id='block:01a2-77:gone')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([(q['route'], q.get('owned')) for q in self.queued()], [('alpha', True)])
        (self.events / 'routes/alpha').unlink()
        flushed = self.run_script('herdr-event-flush', HERDR_EVENTS_ROUTES_DIR=str(self.events / 'routes'))
        self.assertEqual(flushed.returncode, 0, flushed.stderr)
        self.assertEqual(self.queued(), [])
        self.assertEqual([(d['route'], d['payload']['state'], d['payload']['agent']) for d in self.dead()], [('alpha', 'dead', 'build-x')])
        log = (self.home / 'queue/flush.log').read_text()
        self.assertIn('held (owned; route alpha has no URL): dead letter', log)
        self.assertNotIn('dropped', log)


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
        code, out, err = self.cli('start', job, 'build-y', '--tab', 'other', '--kind', 'codex', '--brief', self.brief(job, 'build-y'))
        self.assertEqual(code, 0, out + err)
        code, out, err = self.cli('finish', job, 'done')
        self.assertIn(f'rex -S {self.OTHER} kill {rex_.load(job)["session"]} closes it', out)
        mine = [verb for server, verb in self.rex_servers() if not server]
        self.assertEqual(mine, ['whoami'], 'only the host check asks this computer\'s own server')
        self.assertEqual({server for server, _ in self.rex_servers() if server}, {self.OTHER})
        for verb in ('new', 'run', 'split', 'do', 'capture', 'send', 'send-key', 'session'):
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


if __name__ == '__main__':
    unittest.main()
