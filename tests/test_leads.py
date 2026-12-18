"""The table of agent CLIs that can lead a job (stampede/leads.py): its shape, the command it gives a backend, and each
CLI's prompt reader against that CLI's own screens, captured live into tests/fixtures/<cli>-<version>/ (empty-*.txt is
an empty prompt, draft-*.txt anything else). Nothing here starts a program."""
import json, os, pty, re, sys, tempfile, unittest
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
        self.assertEqual((row.program, row.auto, row.model, row.effort, row.first, row.empty, row.leave, row.skill),
                         ('pi', (), None, None, None, None, (), False))
        self.assertIs(leads_.get('claude'), leads_.ROWS['claude'])

    def test_the_command_ends_with_the_first_prompt_only_where_the_cli_takes_one(self):
        self.assertEqual(leads_.command('claude', ['--model', 'm'], POINTER),
                         ([str(self.bin / 'claude'), '--model', 'm', POINTER], False))
        self.assertEqual(leads_.command('pi', ['-x'], POINTER), ([str(self.bin / 'pi'), '-x'], True))
        with mock.patch.dict(leads_.ROWS, {'pi': leads_.Lead('pi', first=('chat', '-q'))}):
            self.assertEqual(leads_.command('pi', ['-x'], POINTER),
                             ([str(self.bin / 'pi'), '-x', 'chat', '-q', POINTER], False))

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
                        self.assertIs(bool(empty(form)), path.name.startswith('empty-'), path)

    def test_a_draft_whose_last_line_looks_like_an_empty_prompt_is_a_draft(self):
        """The review's R1: a many-line draft whose last line is the CLI's bare prompt marker, or for Gemini its whole
        empty prompt line, cursor and placeholder included. Only the composer's one prompt row may read as empty."""
        rows = {'hermes': '❯ ', 'grok': '  │ ❯' + ' ' * 70 + '│', 'kimi': ' │ > \x1b[7m \x1b[0m' + ' ' * 70 + '│',
                'gemini': ' > \x1b[7m \x1b[0m' + leads_.GEMINI_PLACEHOLDER}
        for kind, row in rows.items():
            with self.subTest(kind):
                [path] = (ROOT / 'tests/fixtures').glob(kind + '-*/draft-many-lines.txt')
                screen = '\n'.join(row if 'third' in line else line for line in path.read_text().split('\n'))
                self.assertNotEqual(screen, path.read_text())
                self.assertFalse(leads_.get(kind).empty(screen))

    def test_geminis_prompt_reads_empty_while_it_works(self):
        """Gemini 0.74.1 keeps its cursor and placeholder in the prompt during a turn, its spinner on a row above the
        band: seen live 10 s into a 30 s turn of the stand-in API, with no status of its own (no extension linked)."""
        screen = (ROOT / 'tests/fixtures/gemini-0.74.1/empty-while-working.txt').read_text()
        self.assertIn('Thinking...', screen)
        self.assertTrue(leads_.gemini_prompt_empty(screen))

    def test_geminis_reader_tells_a_prompt_that_holds_text_from_a_screen_with_no_prompt(self):
        """The review's R2, at the recheck: False only while its composer, the band that holds the cursor, holds text;
        None when no composer is on the screen. Its echo of a sent line is a band too, with no cursor: at its permission
        dialog the sent line sits in one, which is no prompt holding a draft."""
        for name, said in (('draft-one-line', False), ('draft-many-lines', False), ('draft-w40', False), ('draft-dialog', None),
                           ('draft-dialog-trust', None), ('draft-sign-in', None), ('empty-fresh', True), ('empty-while-working', True)):
            with self.subTest(name):
                self.assertIs(leads_.gemini_prompt_empty((ROOT / f'tests/fixtures/gemini-0.74.1/{name}.txt').read_text()), said)

    def test_a_screen_a_reader_does_not_know_is_a_draft(self):
        for kind in ('claude', 'codex', *READ):
            empty = leads_.get(kind).empty
            for screen in ('', 'a reply\n', '> half typed\n', '\x1b[2msome dim text\x1b[0m\n'):
                with self.subTest(kind=kind, screen=screen):
                    self.assertIsNotNone(empty, f'{kind} has no prompt reader')
                    self.assertFalse(empty(screen))


class GeminiStatus(unittest.TestCase):
    """skills/herdr-fleet/gemini-status: the Gemini extension its owner links to give a Gemini lead a status."""
    FOLDER = ROOT / 'skills/herdr-fleet/gemini-status'

    def test_each_event_reports_its_state(self):
        hooks = json.loads((self.FOLDER / 'hooks/hooks.json').read_text())['hooks']
        said = {event: [hook['command'] for group in groups for hook in group['hooks']] for event, groups in hooks.items()}
        script = '/bin/sh "${extensionPath}${/}status.sh" '
        self.assertEqual(said, {event: [script + state] for event, state in (
            ('SessionStart', 'idle'), ('BeforeAgent', 'working'), ('Notification', 'blocked:kind=permission'), ('BeforeTool', 'working'),
            ('AfterTool', 'working'), ('AfterAgent', 'done'), ('SessionEnd', 'clear'))})
        self.assertEqual(json.loads((self.FOLDER / 'gemini-extension.json').read_text())['name'], 'stampede-status')

    def test_the_script_prints_the_status_to_its_terminal_and_answers_gemini(self):
        pid, fd = pty.fork()
        if not pid:
            os.execv('/bin/sh', ['/bin/sh', str(self.FOLDER / 'status.sh'), 'blocked:kind=permission'])
        os.write(fd, b'{"hook_event_name": "Notification"}\n\x04')
        shown = b''
        while True:
            try:
                chunk = os.read(fd, 1024)
            except OSError:
                break
            if not chunk:
                break
            shown += chunk
        os.waitpid(pid, 0)
        self.assertIn(b'\x1b]7501;state=blocked:kind=permission:app=gemini\x1b\\', shown)
        self.assertTrue(shown.rstrip().endswith(b'{}'), shown)


if __name__ == '__main__':
    unittest.main()
