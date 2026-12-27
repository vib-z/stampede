"""The clean room's folder and brief rules (stampede/room.py), on scratch folders: nothing here starts an agent."""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/herdr-fleet/scripts'))
from stampede import agents as agents_, room as room_  # noqa: E402

BRIEF = '## Goal\nRethink the checkout.\n'


class Rules(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.repo = self.root / 'repo'
        self.job = self.root / 'jobs/2026-12-17-demo'
        self.job.mkdir(parents=True)
        self.repo.mkdir()
        (self.job / 'workdir').write_text(str(self.repo) + '\n')
        patch = mock.patch.dict(os.environ, {'HOME': str(self.root / 'home')})
        patch.start()
        self.addCleanup(patch.stop)

    def refusal(self, folder, brief=BRIEF):
        return room_.refusal(self.job, folder, brief)

    def test_an_empty_or_new_folder_outside_the_project_is_a_room(self):
        self.assertIsNone(self.refusal(self.root / 'rooms/a'))
        (self.root / 'rooms/b').mkdir(parents=True)
        self.assertIsNone(self.refusal(self.root / 'rooms/b'))

    def test_inside_a_git_work_tree_the_job_or_its_repo(self):
        (self.root / 'other/.git').mkdir(parents=True)
        self.assertIn('git work tree', self.refusal(self.root / 'other/deep/a'))
        (self.root / 'wt').mkdir()
        (self.root / 'wt/.git').write_text('gitdir: elsewhere\n')  # a linked worktree's .git is a file
        self.assertIn('git work tree', self.refusal(self.root / 'wt/a'))
        self.assertIn('inside the job folder', self.refusal(self.job / 'a'))
        self.assertIn("inside the job's repo", self.refusal(self.repo))

    def test_instructions_in_it_or_above_it(self):
        for name in room_.INSTRUCTIONS:
            with self.subTest(name=name):
                folder = self.root / name.lower() / 'deep'
                folder.mkdir(parents=True)
                (folder.parent / name).write_text('rules\n')
                self.assertIn(name, self.refusal(folder / 'a'))
                (folder / 'b').mkdir()
                (folder / 'b' / name).write_text('rules\n')
                self.assertIn(name, self.refusal(folder / 'b'))

    def test_symlinks_and_home_are_resolved_first(self):
        (self.root / 'link').symlink_to(self.repo)
        self.assertIn("inside the job's repo", self.refusal(self.root / 'link/a'))
        self.assertIn("inside the job's repo", self.refusal('~/../repo/a'))

    def test_not_empty_unless_it_holds_this_very_brief(self):
        folder = self.root / 'rooms/a'
        folder.mkdir(parents=True)
        (folder / 'notes.md').write_text('x\n')
        self.assertIn('not empty', self.refusal(folder))
        (folder / 'BRIEF.md').write_text(BRIEF)
        self.assertIsNone(self.refusal(folder), 'the same room, started again')
        self.assertIn('not empty', self.refusal(folder, BRIEF + 'more\n'))
        (self.root / 'afile').write_text('x\n')
        self.assertIn('is a file', self.refusal(self.root / 'afile'))

    def test_a_brief_that_names_a_path_into_the_project(self):
        folder = self.root / 'rooms/a'
        for text in (f'Read {self.repo}/src/app.py first.', f'The repo is {self.repo}.', f'See `{self.job}/plan.md`.'):
            with self.subTest(text=text):
                self.assertIn('the brief names a path inside', self.refusal(folder, BRIEF + text))
        home = self.root / 'home'
        (home / 'code').mkdir(parents=True)
        (self.job / 'workdir').write_text(str(home / 'code/app') + '\n')
        self.assertIn('the brief names a path inside', self.refusal(folder, BRIEF + 'Look at ~/code/app/README.md'))
        self.assertIsNone(self.refusal(folder, BRIEF + f'Not {home}/code/apple, nor {self.repo}-old.'))

    def test_prepare_copies_the_brief_and_records_the_room(self):
        brief = self.root / 'brief.md'
        brief.write_text(BRIEF)
        folder, copy = room_.prepare(self.job, 'design-a', self.root / 'rooms/a', brief)
        self.assertEqual((folder, copy.read_text()), (self.root / 'rooms/a', BRIEF))
        self.assertEqual(room_.prepare(self.job, 'design-a', folder, copy), (folder, copy), 'its own copy as the brief')
        self.assertEqual(json.loads((self.job / 'rooms.json').read_text()), {'design-a': str(folder)})
        self.assertEqual((room_.of(self.job, 'design-a'), room_.of(self.job, 'build-api')), (folder, None))
        self.assertEqual(room_.add_dir(self.job, 'design-a'), [])
        self.assertEqual(room_.add_dir(self.job, 'build-api'), ['--add-dir', str(self.job)])
        with self.assertRaises(ValueError):
            room_.prepare(self.job, 'design-b', self.repo / 'x', brief)
        self.assertFalse((self.repo / 'x').exists())

    def test_a_claude_room_declines_the_project_mcp_servers_above_it(self):
        (self.root / 'ideas').mkdir()
        (self.root / '.mcp.json').write_text(json.dumps({'mcpServers': {'search': {}, 'db': {}}}))
        (self.root / 'ideas/.mcp.json').write_text('{not json')
        folder, _ = room_.prepare(self.job, 'design-a', self.root / 'ideas/a', self.brief(), 'claude')
        settings = folder / '.claude/settings.local.json'
        self.assertEqual(json.loads(settings.read_text()), {'disabledMcpjsonServers': ['db', 'search']})
        settings.write_text(json.dumps({'disabledMcpjsonServers': ['old'], 'model': 'x'}))
        (self.root / '.mcp.json').write_text(json.dumps({'mcpServers': {'search': {}, 'web': {}}}))
        room_.prepare(self.job, 'design-a', folder, self.brief(), 'claude')
        self.assertEqual(json.loads(settings.read_text()), {'disabledMcpjsonServers': ['old', 'search', 'web'], 'model': 'x'},
                         'the same room started again keeps its file and gains the missing names')
        codex, _ = room_.prepare(self.job, 'design-b', self.root / 'ideas/b', self.brief(), 'codex')
        self.assertFalse((codex / '.claude').exists(), 'a Codex room gets no such file')

    def test_with_no_mcp_json_above_no_claude_folder_is_made(self):
        folder, _ = room_.prepare(self.job, 'design-a', self.root / 'rooms/a', self.brief(), 'claude')
        self.assertEqual([p.name for p in folder.iterdir()], ['BRIEF.md'])

    def test_its_own_setup_is_not_content(self):
        folder = self.root / 'rooms/a'
        (folder / '.claude').mkdir(parents=True)
        (folder / '.claude/settings.local.json').write_text('{}')
        (folder / 'BRIEF.md').write_text('an older brief\n')
        self.assertIsNone(self.refusal(folder))
        self.assertEqual(room_.prepare(self.job, 'design-a', folder, self.brief())[1].read_text(), BRIEF)
        (folder / '.claude/notes.md').write_text('x\n')
        self.assertIn('not empty', self.refusal(folder, BRIEF + 'changed\n'))

    def test_f1_a_room_inside_the_job_by_another_spelling_of_the_same_folder(self):
        if not (self.root / 'JOBS').exists():
            self.skipTest('this volume is case-sensitive')
        self.assertIn('inside the job folder', self.refusal(self.root / 'JOBS/2026-12-17-DEMO/new'))

    def test_f3_a_brief_naming_the_repo_by_its_link_or_its_real_path(self):
        (self.root / 'code').symlink_to(self.repo)
        (self.job / 'workdir').write_text(str(self.root / 'code') + '\n')
        for text in (f'See {self.root}/code/app.py.', f'See {self.repo}/app.py.'):
            with self.subTest(text=text):
                self.assertIn("the brief names a path inside the job's repo", self.refusal(self.root / 'rooms/a', BRIEF + text))

    def test_r2_3_a_brief_naming_a_repo_file_by_another_spelling(self):
        project = self.root / 'Project'
        project.mkdir()
        (project / 'README.md').write_text('x\n')
        (self.job / 'workdir').write_text(str(project) + '\n')
        if not (self.root / 'PROJECT').exists():
            self.skipTest('this volume is case-sensitive')
        refused = self.refusal(self.root / 'rooms/a', BRIEF + f'See {self.root}/PROJECT/README.md.')
        self.assertIn("the brief names a path inside the job's repo", refused)
        self.assertIsNone(self.refusal(self.root / 'rooms/a', BRIEF + f'See {self.root}/PROJECTS/none.md.'))

    def test_r3_1_a_quoted_path_with_a_space_by_another_spelling(self):
        project = self.root / 'Project Files'
        project.mkdir()
        (project / 'README.md').write_text('x\n')
        (self.job / 'workdir').write_text(str(project) + '\n')
        if not (self.root / 'PROJECT FILES').exists():
            self.skipTest('this volume is case-sensitive')
        named = f'{self.root}/PROJECT FILES/README.md'
        for text in (f'See `{named}`.', f"See '{named}'.", f'See "{named}".', f'See [it]({named}).', f'See [it](<{named}>).'):
            with self.subTest(text=text):
                self.assertIn("the brief names a path inside the job's repo", self.refusal(self.root / 'rooms/a', BRIEF + text))

    def test_r3_regression_a_path_too_long_to_stat_is_no_hit(self):
        self.assertIsNone(self.refusal(self.root / 'rooms/a', BRIEF + f'See {self.root}/{"x" * 256}.md and `/tmp/{"y" * 256}`.'))

    def test_f5_a_room_s_report_sits_in_the_room(self):
        folder = self.root / 'rooms/a'
        _, _, reports = room_.enter(self.job, 'design-a', 'claude', folder, self.brief(), ['notes/r.md'])
        self.assertEqual(reports, [str(folder / 'notes/r.md')])
        for report in (str(self.repo / 'r.md'), str(self.job / 'reports/design-b.md'), '../r.md'):
            with self.subTest(report=report), self.assertRaises(ValueError) as refused:
                room_.enter(self.job, 'design-b', 'claude', self.root / 'rooms/b', self.brief(), [report])
            self.assertIn("a room's report sits in the room", str(refused.exception))
        self.assertFalse((self.root / 'rooms/b').exists())
        self.assertIsNone(room_.of(self.job, 'design-b'))

    def test_f9_a_reader_never_sees_half_a_record(self):
        room_.prepare(self.job, 'design-a', self.root / 'rooms/a', self.brief())
        with (self.job / 'rooms.json').open() as reader:
            room_.prepare(self.job, 'design-b', self.root / 'rooms/b', self.brief())
            self.assertEqual(json.loads(reader.read()), {'design-a': str(self.root / 'rooms/a')}, 'the old record, whole')
        self.assertEqual(sorted(json.loads((self.job / 'rooms.json').read_text())), ['design-a', 'design-b'])

    def test_f10_a_brief_given_from_home(self):
        home = self.root / 'home'
        home.mkdir()
        (home / 'brief.md').write_text(BRIEF)
        _, copy = room_.prepare(self.job, 'design-a', self.root / 'rooms/a', '~/brief.md')
        self.assertEqual(copy.read_text(), BRIEF)

    def test_claude_and_codex_in_a_room_get_no_job_folder(self):
        room_.prepare(self.job, 'design-a', self.root / 'rooms/a', self.brief())
        for kind in ('claude', 'codex'):
            self.assertNotIn('--add-dir', agents_.cli_args(self.job, 'design-a', kind, None, None, []))
            self.assertIn('--add-dir', agents_.cli_args(self.job, 'build-api', kind, None, None, []))

    def brief(self):
        brief = self.root / 'brief.md'
        brief.write_text(BRIEF)
        return brief


class TargetedFix(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.job, self.repo = self.root / 'job', self.root / 'repo'
        self.job.mkdir()
        (self.repo / 'src').mkdir(parents=True)
        (self.job / 'workdir').write_text(str(self.repo))
        (self.repo / 'src/site.css').write_text('body {}')
        (self.repo / 'other').touch()

    def test_only_the_named_file_enters_the_fix(self):
        self.assertEqual(room_.fix_sources(self.job, ['src/site.css']),
                         {Path('src/site.css'): self.repo / 'src/site.css'})

    def test_rejects_paths_outside_scope_before_making_the_room(self):
        (self.repo / 'link').symlink_to(self.repo / 'src')
        (self.repo / 'alias').symlink_to(self.job / 'workdir')
        for name in ('.hidden', 'AGENTS.md', 'src/CLAUDE.local.md', 'two\nlines'):
            (self.repo / name).touch()
        room = self.root / 'fix'
        for name in ('', 'missing', 'src', '../job/workdir', str(self.repo / 'other'), 'src/../other', 'link/site.css',
                     'alias', './other', '.hidden', 'AGENTS.md', 'src/CLAUDE.local.md', 'two\nlines'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'targeted-fix'):
                room_.enter(self.job, 'fix-a', 'claude', room, None, [], ['other', name])
            self.assertFalse(room.exists())
            self.assertFalse((self.job / 'rooms.json').exists())

    def test_copies_are_independent_and_the_brief_sets_the_limits(self):
        task = self.root / 'task.md'
        task.write_text('Change the colour.\n')
        folder, brief, reports = room_.enter(self.job, 'fix-a', 'codex', self.root / 'fix', task, [], ['src/site.css', 'other'])
        self.assertEqual(reports, [str(folder / 'REPORT.md')])
        self.assertEqual(set(p.relative_to(folder) for p in folder.rglob('*') if p.is_file()),
                         {Path('BRIEF.md'), Path('files/src/site.css'), Path('files/other')})
        (folder / 'files/src/site.css').write_text('body { color: red }')
        self.assertEqual((self.repo / 'src/site.css').read_text(), 'body {}')
        text = Path(brief).read_text()
        for phrase in ('Change the colour.', 'files/src/site.css', 'files/other', 'one quick smoke check',
                       'Do not build or start simulators', 'custom harnesses', 'full suites', 'benchmarks',
                       'stop and report', 'REPORT.md', 'commit or deploy'):
            self.assertIn(phrase, text)
        self.assertNotIn(str(self.root), text)
        self.assertEqual(task.read_text(), 'Change the colour.\n')
        with self.assertRaisesRegex(ValueError, 'fresh, empty room'):
            room_.enter(self.job, 'fix-b', 'codex', folder, brief, [], ['other'])
        with self.assertRaisesRegex(ValueError, 'fresh worker name'):
            room_.enter(self.job, 'fix-a', 'claude', self.root / 'another', task, [], ['other'])

    def test_targeted_fix_keeps_the_room_brief_checks(self):
        task = self.root / 'task.md'
        task.write_text(f'Read {self.repo}/other for context.\n')
        with self.assertRaisesRegex(ValueError, 'brief names a path'):
            room_.enter(self.job, 'fix-a', 'codex', self.root / 'fix', task, [], ['other'])
        self.assertFalse((self.root / 'fix').exists())


if __name__ == '__main__':
    unittest.main()
