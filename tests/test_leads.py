"""The table of agent CLIs that can lead a job (stampede/leads.py): its shape, the command it gives a backend, and each
CLI's prompt reader against that CLI's own screens, captured live into tests/fixtures/<cli>-<version>/ (empty-*.txt is
an empty prompt, draft-*.txt anything else). Nothing here starts a program."""
import os, re, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/herdr-fleet/scripts'))
from stampede import agents as agents_, leads as leads_  # noqa: E402

READ = ('hermes', 'grok', 'gemini', 'kimi')  # the CLIs whose prompt stampede reads, besides Claude and Codex
MOVES = re.compile(r'\x1b\[(\d*)C')  # a Rex capture writes a run of spaces as one move right
POINTER = 'You are lead-demo. Read /job/briefs/lead-demo.md and do everything it says.'


class Table(unittest.TestCase):
    def setUp(self):
        self.bin = Path(tempfile.mkdtemp()).resolve()
        for name in ('claude', 'pi'):
            (self.bin / name).write_text('#!/bin/sh\nexit 0\n')
            (self.bin / name).chmod(0o755)
        patch = mock.patch.dict(os.environ, {'PATH': str(self.bin)})
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_name_with_no_row_gets_the_fallback_row(self):
        row = leads_.get('pi')
        self.assertEqual((row.program, row.auto, row.model, row.effort, row.first, row.setup, row.empty, row.leave, row.skill),
                         ('pi', (), None, None, None, None, None, (), False))
        self.assertIs(leads_.get('claude'), leads_.ROWS['claude'])

    def test_the_command_ends_with_the_first_prompt_only_where_the_cli_takes_one(self):
        self.assertEqual(leads_.command('/job', 'lead-demo', 'claude', ['--model', 'm'], POINTER),
                         ([str(self.bin / 'claude'), '--model', 'm', POINTER], False))
        self.assertEqual(leads_.command('/job', 'lead-demo', 'pi', ['-x'], POINTER), ([str(self.bin / 'pi'), '-x'], True))
        row = leads_.Lead('pi', first=('chat', '-q'), setup=lambda job, agent: (('--hooks', f'{job}/hooks/{agent}'), {'PI_HOOKS': '1'}))
        with mock.patch.dict(leads_.ROWS, {'pi': row}):
            self.assertEqual(leads_.command('/job', 'lead-demo', 'pi', ['-x'], POINTER),
                             (['/usr/bin/env', 'PI_HOOKS=1', str(self.bin / 'pi'), '-x', '--hooks', '/job/hooks/lead-demo', 'chat', '-q',
                               POINTER], False))

    def test_a_cli_that_is_not_on_path_is_named_by_its_program(self):
        for kind, program in (('cursor', 'cursor-agent'), ('opencode', 'opencode')):
            with self.assertRaises(ValueError) as refused:
                leads_.program(kind)
            self.assertEqual(str(refused.exception), program + ' is not on PATH')

    def test_a_model_or_an_effort_needs_a_flag_in_the_row(self):
        agents_.check_lead_flags('grok', 'grok-x', 'high')
        agents_.check_lead_flags('pi', None, None)
        for kind, model, effort in (('pi', 'm', None), ('gemini', None, 'high'), ('kimi', None, 'high')):
            with self.assertRaises(ValueError):
                agents_.check_lead_flags(kind, model, effort)


class Readers(unittest.TestCase):
    def test_each_cli_has_a_reader_that_tells_its_empty_prompt_from_a_draft_on_its_own_screens(self):
        for kind in READ:
            with self.subTest(kind):
                empty = leads_.get(kind).empty
                self.assertIsNotNone(empty, f'{kind} has no prompt reader')
                screens = sorted(path for folder in (ROOT / 'tests/fixtures').glob(kind + '-*') for path in folder.glob('*.txt'))
                names = {path.name.split('-')[0] for path in screens}
                self.assertEqual(names, {'empty', 'draft'}, f'tests/fixtures/{kind}-<version> holds empty-*.txt and draft-*.txt')
                for path in screens:
                    shown = path.read_text()
                    for form in (shown, MOVES.sub(lambda run: ' ' * int(run[1] or 1), shown)):
                        self.assertEqual(empty(form), path.name.startswith('empty-'), path)

    def test_a_screen_a_reader_does_not_know_is_a_draft(self):
        for kind in ('claude', 'codex', *READ):
            empty = leads_.get(kind).empty
            for screen in ('', 'a reply\n', '> half typed\n', '\x1b[2msome dim text\x1b[0m\n'):
                with self.subTest(kind=kind, screen=screen):
                    self.assertIsNotNone(empty, f'{kind} has no prompt reader')
                    self.assertFalse(empty(screen))


class Hooks(unittest.TestCase):
    def test_geminis_status_hooks_are_written_under_the_job_and_named_for_this_run_alone(self):
        job = Path(tempfile.mkdtemp()).resolve()
        home = Path(tempfile.mkdtemp()).resolve()
        setup = leads_.get('gemini').setup
        self.assertIsNotNone(setup, 'gemini prints no status of its own: its row needs the hooks that do')
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            flags, env = setup(job, 'lead-demo')
        named = [Path(value) for value in (*flags, *env.values()) if str(value).startswith('/')]
        self.assertTrue(named, 'the run is told where its hooks are, by a flag or a variable')
        for path in named:
            self.assertTrue(path.exists(), path)
            self.assertIn(job / 'hooks', [path, *path.parents])
        self.assertIn('7501', ''.join(path.read_text() for path in (job / 'hooks').rglob('*') if path.is_file()))
        self.assertEqual(list(home.iterdir()), [], 'nothing of the user\'s own is written')


if __name__ == '__main__':
    unittest.main()
