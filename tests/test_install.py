"""install.sh and the Herdr plugin, only in temporary HOME directories with fakes (stdlib)."""
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import tempfile
import sys
try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10: the manifest check below skips (stampede itself does without it)
    tomllib = None
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from events_log import events_log

ROOT = Path(__file__).resolve().parents[1]
ALIASES = {'herdr-fleet': 'fleet', 'grokbot-herdr': 'grokbot-stampede'}
SKILLS = ('stampede', *ALIASES.values(), 'share-plan', *ALIASES)


class Install(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve()
        (self.home / '.claude').mkdir()
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': '/usr/bin:/bin'}
        self.env.pop('XDG_STATE_HOME', None)
        self.env.pop('XDG_CONFIG_HOME', None)   # CI runners set it: units and settings stay under the test's home
        for name in ('REX', 'REX_BIN_DIR', 'REX_BLOCK', 'REX_SERVER', 'REX_SESSION'):   # a Rex pane's: no Rex CLI here
            self.env.pop(name, None)

    def run_install(self, *flags, root=ROOT, env=None):
        return subprocess.run(['bash', str(root / 'install.sh'), *flags], env=env or self.env,
                              capture_output=True, text=True, timeout=30)

    def managed_checkout(self, n):
        """A fake Herdr-managed checkout: Herdr gives each plugin install or update a new N-0 folder."""
        root = self.home / f'.config/herdr/plugins/github-installations/stampede-x/{n}-0/checkout'
        root.mkdir(parents=True)
        shutil.copy(ROOT / 'install.sh', root)
        for part in ('scripts', 'skills'):
            shutil.copytree(ROOT / part, root / part, ignore=shutil.ignore_patterns('__pycache__'))
        return root

    def test_both_clients_can_address_each_skill_and_alias_by_its_own_name(self):
        (self.home / '.codex').mkdir()
        result = self.run_install('--no-supervise')
        self.assertEqual(result.returncode, 0, result.stderr)
        for app in ('.claude', '.codex'):
            skills = self.home / app / 'skills'
            self.assertCountEqual((p.name for p in skills.iterdir()), SKILLS)
            for name in SKILLS:
                entry = skills / name / 'SKILL.md'
                self.assertIn(f'name: {name}', entry.read_text().split('---')[1].splitlines())
            for old, new in ALIASES.items():
                alias = skills / old / 'SKILL.md'
                self.assertFalse(alias.samefile(skills / new / 'SKILL.md'))
                self.assertIn(f'../{new}/SKILL.md', alias.read_text())

    def test_links_skills_and_commands_and_is_idempotent(self):
        kept = self.home / '.local/bin/herdr-send'
        kept.parent.mkdir(parents=True)
        kept.write_text('the owner\'s own file')
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        for skill in SKILLS:
            self.assertEqual((self.home / '.claude/skills' / skill).resolve(), ROOT / 'skills' / skill)
        self.assertFalse((self.home / '.codex').exists())
        self.assertIn('skip ~/.codex/skills: no ~/.codex', result.stdout)
        bin_dir = self.home / '.local/bin'
        self.assertEqual((bin_dir / 'stampede').resolve(), ROOT / 'scripts/stampede')
        self.assertEqual((bin_dir / 'fleet-job').resolve(), ROOT / 'scripts/stampede')
        for name in ('herdr-trust', 'herdr-doctor', 'herdr-event-post', 'herdr-event-sweep', 'herdr-reopen-snapshot'):
            self.assertTrue((bin_dir / name).is_symlink(), name)
        self.assertFalse((bin_dir / 'test-relay.sh').exists())
        self.assertEqual(kept.read_text(), 'the owner\'s own file')
        self.assertIn(f'skip {kept}', result.stdout)
        self.assertIn('herdr-trust <repo dir>', result.stdout)
        again = self.run_install()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn('linked', again.stdout)
        self.assertIn(f'ok {bin_dir / "stampede"}', again.stdout)
        self.assertNotIn('kept its existing path', result.stdout + again.stdout)

    def rex_bin_dir(self, name='pane bin'):
        """A folder holding a stand-in Rex CLI, as REX_BIN_DIR names one in a Rex pane."""
        folder = self.home / name
        folder.mkdir()
        (folder / 'rex').write_text('#!/bin/sh\nexit 0\n')
        (folder / 'rex').chmod(0o755)
        return folder

    def test_saves_the_rex_cli_it_finds_as_rex_in_the_settings_file_once(self):
        pane = self.rex_bin_dir()
        rex, settings = pane / 'rex', self.home / '.config/stampede/config'
        env = {**self.env, 'REX_BIN_DIR': str(pane)}
        dry = self.run_install('--dry-run', env=env)
        self.assertIn(f'would save REX={rex} in {settings} (from REX_BIN_DIR)\n', dry.stdout)
        self.assertFalse(settings.exists(), 'a dry run writes nothing')
        result = self.run_install(env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'saved REX={rex} in {settings} (from REX_BIN_DIR)\n', result.stdout)
        self.assertEqual(settings.read_text(), f"REX='{rex}'  # the Rex CLI, saved by install.sh\n")
        read = subprocess.run(['bash', '-c', '. "$1"; printf %s "$REX"', 'read', str(ROOT / 'skills/grokbot-stampede/scripts/herdr-platform')],
                              env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(read.stdout, str(rex), 'the relay scripts read it back, spaces and all')
        again = self.run_install()   # no REX_BIN_DIR now: the saved REX is what it finds
        self.assertIn(f'ok REX: {settings} sets it already; left as is\n', again.stdout)
        self.assertEqual(settings.read_text().count('REX='), 1)

    def test_a_settings_file_it_cannot_add_to_is_left_as_it_is(self):
        settings = self.home / '.config/stampede/config'
        settings.parent.mkdir(parents=True)
        env = {**self.env, 'REX_BIN_DIR': str(self.rex_bin_dir())}
        for text, said in (('REX=/nowhere/rex\n', f'skip saving REX: /nowhere/rex not found: REX in {settings} names no program'),
                           ('# a note\n' * 100, f'skip saving REX: {settings} would pass 100 lines or 4 KB, and then nothing reads it'),
                           ('#' + 'x' * 4088 + '\n', f'skip saving REX: {settings} would pass 100 lines or 4 KB, and then nothing reads it')):  # 4090 bytes: any REX line passes 4096
            with self.subTest(said):
                settings.write_text(text)
                result = self.run_install(env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(said, result.stdout)
                self.assertEqual(settings.read_text(), text)
        quoted = self.rex_bin_dir("it's here")
        settings.unlink()
        result = self.run_install(env={**self.env, 'REX_BIN_DIR': str(quoted)})
        self.assertIn(f'skip saving REX: its path {quoted}/rex cannot be written as a setting', result.stdout)
        self.assertFalse(settings.exists())

    @unittest.skipIf(os.geteuid() == 0, 'root writes a read-only file')
    def test_a_settings_file_it_cannot_write_is_a_skip_not_a_failed_install(self):
        settings = self.home / '.config/stampede/config'
        settings.parent.mkdir(parents=True)
        settings.write_text('HC=hc\n')
        settings.chmod(0o444)   # as a home-manager or Nix setup leaves it
        self.addCleanup(settings.chmod, 0o644)
        pane = self.rex_bin_dir()
        result = self.run_install(env={**self.env, 'REX_BIN_DIR': str(pane)})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"skip saving REX: could not write {settings}; add REX='{pane}/rex' there yourself\n", result.stdout)
        self.assertEqual(settings.read_text(), 'HC=hc\n')

    def test_a_line_without_its_newline_gets_one_before_rex(self):
        settings = self.home / '.config/stampede/config'
        settings.parent.mkdir(parents=True)
        settings.write_text('HC=hc')
        pane = self.rex_bin_dir()
        self.run_install(env={**self.env, 'REX_BIN_DIR': str(pane)})
        self.assertEqual(settings.read_text(), f"HC=hc\nREX='{pane}/rex'  # the Rex CLI, saved by install.sh\n")

    @unittest.skipIf(shutil.which('rex', path='/usr/bin:/bin') or os.path.exists('/usr/local/bin/rex'),
                     'a Rex CLI is installed here: a lookup finds it')
    def test_no_rex_cli_saves_nothing_and_says_why(self):
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('skip saving REX: no Rex CLI found: not on PATH, nor at ', result.stdout)
        self.assertFalse((self.home / '.config/stampede/config').exists())

    def test_links_follow_a_new_managed_checkout_and_no_other(self):
        plugins = self.home / '.config/herdr/plugins/github-installations'
        bin_dir = self.home / '.local/bin'
        bin_dir.mkdir(parents=True)
        own = {  # links of the owner's that only look like stampede's: never moved
            bin_dir / 'herdr-send': plugins / 'stampede-helper-abc/1-0/checkout/skills/grokbot-stampede/scripts/herdr-send',
            bin_dir / 'herdr-trust': self.home / 'backup' / plugins.relative_to(self.home) /
            'stampede-x/1-0/checkout/skills/grokbot-stampede/scripts/herdr-trust',
            bin_dir / 'herdr-events-owner': plugins / 'stampede-x/1-0/checkout/scripts/owner-tool',
            bin_dir / 'herdr-reopen-snapshot': self.home / 'my-clone/skills/grokbot-stampede/scripts/herdr-reopen-snapshot',
        }
        for link, target in own.items():
            link.symlink_to(target)
        first, second = self.managed_checkout(1), self.managed_checkout(2)
        self.assertEqual(self.run_install(root=first).returncode, 0)
        shutil.rmtree(first)  # Herdr deletes the old checkout at its next start, so every link dangles
        stampede = self.home / '.local/bin/stampede'
        self.assertIn('would relink', self.run_install('--dry-run', root=second).stdout)
        self.assertEqual(os.readlink(stampede), str(first / 'scripts/stampede'))
        result = self.run_install(root=second)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'relinked {stampede}', result.stdout)
        for path, target in [(stampede, 'scripts/stampede'), (self.home / '.local/bin/fleet-job', 'scripts/stampede'),
                             (self.home / '.local/bin/herdr-doctor', 'skills/grokbot-stampede/scripts/herdr-doctor'),
                             *((self.home / '.claude/skills' / s, f'skills/{s}') for s in SKILLS)]:
            self.assertEqual(path.resolve(strict=True), second / target)
        for link, target in own.items():
            self.assertEqual(os.readlink(link), str(target))
            self.assertIn(f'skip {link}: something else is there; left as is', result.stdout)

    def test_plugin_update_moves_only_its_own_legacy_helper_links(self):
        first, second = self.managed_checkout(1), self.managed_checkout(2)
        commands = self.home / '.local/bin'
        commands.mkdir(parents=True)
        legacy = first / 'skills/grokbot-herdr/scripts'
        doctor, other = commands / 'herdr-doctor', commands / 'herdr-send'
        doctor.symlink_to(legacy / doctor.name)
        other.symlink_to(legacy / 'herdr-trust')
        shutil.rmtree(first)
        result = self.run_install('--no-supervise', root=second)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(doctor.resolve(strict=True), second / 'skills/grokbot-stampede/scripts/herdr-doctor')
        self.assertEqual(os.readlink(other), str(legacy / 'herdr-trust'))

    def test_a_clone_install_relinks_nothing(self):
        stampede = self.home / '.local/bin/stampede'
        stampede.parent.mkdir(parents=True)
        plugin = self.managed_checkout(1) / 'scripts/stampede'
        stampede.symlink_to(plugin)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(stampede), str(plugin))
        self.assertIn(f'skip {stampede}', result.stdout)
        self.assertIn(f'install.sh: {stampede} kept its existing path', result.stdout)

    def test_a_kept_command_gets_a_hint_without_running_it(self):
        stampede = self.home / '.local/bin/stampede'
        stampede.parent.mkdir(parents=True)
        ran = self.home / 'command-was-run'
        old = self.home / 'old-stampede'
        old.write_text('#!/bin/bash\ntouch "' + str(ran) + '"\n')
        old.chmod(0o755)
        for kind in ('file', 'link', 'dangling'):
            with self.subTest(kind=kind):
                stampede.unlink(missing_ok=True)
                if kind == 'file':
                    shutil.copy(old, stampede)
                else:
                    stampede.symlink_to(old if kind == 'link' else self.home / 'gone')
                original = os.readlink(stampede) if stampede.is_symlink() else stampede.read_bytes()
                result = self.run_install('--no-supervise')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f'install.sh: {stampede} kept its existing path', result.stdout)
                hint = result.stdout.splitlines()[-1]
                self.assertTrue(hint.startswith('Preview a backup and replacement: bash '), hint)
                preview = subprocess.run(['bash', '-c', hint.split(': ', 1)[1]], env=self.env,
                                         capture_output=True, text=True, timeout=30)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertIn(f'would replace {stampede}', preview.stdout)
                self.assertNotIn('kept its existing path', preview.stdout)
                self.assertEqual(os.readlink(stampede) if stampede.is_symlink() else stampede.read_bytes(), original)
                self.assertFalse(ran.exists())

    def uninstall_recipe(self, intro):
        """The bash block after the paragraph that starts with intro, in docs/SETUP.md's Uninstall section."""
        text = (ROOT / 'docs/SETUP.md').read_text()
        rest = text[text.index('## Uninstall'):]
        return re.search(r'```bash\n(.*?)```', rest[rest.index(intro):], re.S).group(1)

    def test_the_uninstall_recipes_remove_only_links_into_that_checkout(self):
        shells = [s for s in ('/bin/bash', '/bin/zsh') if os.path.exists(s)]  # zsh: the macOS login shell
        for intro, kind in (('From a stable checkout', 'unlink'), ('For a GitHub-managed install', 'uninstall')):
            for shell in shells:
                with self.subTest(recipe=kind, shell=shell):
                    home = Path(tempfile.mkdtemp(dir=self.home))
                    checkout = home / 'plugin[12]/checkout'  # glob characters in the path must stay literal
                    checkout.mkdir(parents=True)
                    plugins = home / '.config/herdr/plugins/github-installations'
                    gone = {home / '.local/bin/stampede': checkout / 'scripts/stampede',
                            home / '.claude/skills/fleet': checkout / 'skills/fleet'}
                    kept = {home / '.local/bin/my-helper': plugins / 'stampede-helper-abc/1-0/checkout/scripts/tool',
                            home / '.local/bin/other': home / 'plugin1/checkout/scripts/tool',
                            home / '.codex/skills/share-plan': home / 'plugin[12]/checkout-old/skills/share-plan'}
                    for link, target in {**gone, **kept}.items():
                        link.parent.mkdir(parents=True, exist_ok=True)
                        link.symlink_to(target)
                    fake = home / 'fakebin/herdr'
                    fake.parent.mkdir()
                    fake.write_text('#!/bin/bash\ncase "$1 $2" in\n'
                                    '  "plugin list") printf \'{"result":{"plugins":[{"plugin_id":"stampede",'
                                    '"source":{"managed_path":"%s"}}]}}\' "$TEST_MANAGED";;\n'
                                    '  *) echo "$*" >> "$HOME/herdr-calls";;\nesac\n')
                    fake.chmod(0o755)
                    env = {'HOME': str(home), 'PATH': f'{fake.parent}:/usr/bin:/bin:/opt/homebrew/bin',
                           'TEST_MANAGED': str(checkout)}
                    result = subprocess.run([shell, '-c', self.uninstall_recipe(intro)], cwd=checkout, env=env,
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.stderr, '')
                    for link in gone:
                        self.assertFalse(os.path.lexists(link), link)
                    for link, target in kept.items():
                        self.assertEqual(os.readlink(link), str(target))
                    self.assertEqual((home / 'herdr-calls').read_text(), f'plugin {kind} stampede\n')

    def test_a_real_skill_folder_is_left_alone(self):
        own = self.home / '.claude/skills/fleet'
        own.mkdir(parents=True)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(own.is_symlink())
        self.assertIn(f'skip {own}', result.stdout)

    def test_codex_and_claude_links_survive_reinstall(self):
        (self.home / '.codex').mkdir()
        self.assertEqual(self.run_install('--from-plugin').returncode, 0)
        links = {self.home / app / 'skills' / skill: ROOT / 'skills' / skill
                 for app in ('.claude', '.codex') for skill in SKILLS}
        self.assertEqual(self.run_install('--from-plugin').returncode, 0)
        for path, target in links.items():
            self.assertTrue(path.is_symlink())
            self.assertEqual(path.resolve(), target)
        before = {str(p.relative_to(self.home)): os.readlink(p) if p.is_symlink() else None
                  for p in self.home.rglob('*')}
        self.assertEqual(self.run_install('--dry-run').returncode, 0)
        after = {str(p.relative_to(self.home)): os.readlink(p) if p.is_symlink() else None
                 for p in self.home.rglob('*')}
        self.assertEqual(before, after)

    def test_dry_run_changes_nothing_and_bad_flags_are_usage_errors(self):
        result = self.run_install('--dry-run')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('would link', result.stdout)
        self.assertEqual(result.stdout.splitlines()[-2:], [
            'New jobs run on the Herdr TUI. For Herdr Core or Rex by default: stampede config set backend core (or rex); for one job: stampede new --core (or --rex)',
            'Your preferences, once: stampede setup   (it asks about pstack for coding jobs, the lead, effort, where jobs run and the review step)'])
        self.assertFalse((self.home / '.local').exists())
        self.assertFalse((self.home / '.claude/skills').exists())
        self.assertEqual(self.run_install('--from-plugin').returncode, 0)
        self.assertEqual(self.run_install('--unknown').returncode, 2)

    def older_install(self):
        """What an older install leaves at the targets: a plain copy, a link into another checkout, a link whose target
        is gone, a real skill folder, and a file of the owner's that is never a target."""
        bin_dir, other = self.home / '.local/bin', self.home / 'old-checkout/scripts'
        bin_dir.mkdir(parents=True)
        other.mkdir(parents=True)
        (other / 'fleet-job').write_text('#!/bin/bash\necho old fleet-job\n')
        (bin_dir / 'herdr-send').write_text('an older copy of herdr-send')
        (bin_dir / 'fleet-job').symlink_to(other / 'fleet-job')
        (bin_dir / 'stampede').symlink_to(other / 'gone')
        (self.home / '.claude/skills/fleet').mkdir(parents=True)
        (self.home / '.claude/skills/fleet/SKILL.md').write_text('an older skill')
        (bin_dir / 'my-own-tool').write_text('never a target')

    def tree(self, skip=('.local/state', 'fake-bin')):
        """Every path under HOME but those under skip, with what it is: a link's value, a file's bytes, or a folder.
        ~/.local itself is left out: the backups live under it, so a rollback leaves it."""
        return {str(p.relative_to(self.home)): ('-> ' + os.readlink(p)) if p.is_symlink() else p.read_bytes() if p.is_file() else 'dir'
                for p in self.home.rglob('*') if not str(p.relative_to(self.home)).startswith(skip)
                and str(p.relative_to(self.home)) != '.local'}

    def rollback(self, result, out='stdout'):
        last = getattr(result, out).splitlines()[-1]
        self.assertRegex(last, rf'^rollback: bash {re.escape(str(self.home))}/\.local/state/stampede/backup-\d{{8}}-\d{{6}}(-\d+)?/rollback\.sh$')
        return Path(last.split()[-1])

    def undo(self, script, code=0, env=None):
        undone = subprocess.run(['bash', str(script)], env=env or self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(undone.returncode, code, undone.stdout + undone.stderr)
        return undone

    def fake(self, name, body):
        """A PATH whose first folder holds a fake <name> command."""
        bin_dir = self.home / 'fake-bin'
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / name).write_text('#!/bin/bash\n' + body + '\n')
        (bin_dir / name).chmod(0o755)
        return {**self.env, 'PATH': f'{bin_dir}:/usr/bin:/bin'}

    def read_only(self, folder):
        folder.chmod(0o555)
        self.addCleanup(folder.chmod, 0o755)

    def test_replace_takes_over_an_older_install_with_a_backup_and_its_rollback_restores_it(self):
        self.older_install()
        before = self.tree()
        result = self.run_install('--replace')
        self.assertEqual(result.returncode, 0, result.stderr)
        backup = self.rollback(result).parent
        bin_dir = self.home / '.local/bin'
        for name in ('stampede', 'fleet-job'):
            self.assertEqual((bin_dir / name).resolve(), ROOT / 'scripts/stampede', name)
        self.assertEqual((bin_dir / 'herdr-send').resolve(), ROOT / 'skills/grokbot-stampede/scripts/herdr-send')
        self.assertEqual((self.home / '.claude/skills/fleet').resolve(), ROOT / 'skills/fleet')
        self.assertIn(f'replaced {bin_dir}/herdr-send -> {ROOT}/skills/grokbot-stampede/scripts/herdr-send '
                      f'(the old one is in {backup}/.local/bin/herdr-send)', result.stdout)
        self.assertEqual(len(re.findall(r'(?m)^replaced ', result.stdout)), 4)
        self.assertEqual((backup / '.local/bin/herdr-send').read_text(), 'an older copy of herdr-send')
        self.assertEqual(os.readlink(backup / '.local/bin/fleet-job'), str(self.home / 'old-checkout/scripts/fleet-job'))
        self.assertEqual(os.readlink(backup / '.local/bin/stampede'), str(self.home / 'old-checkout/scripts/gone'))
        self.assertEqual((backup / '.claude/skills/fleet/SKILL.md').read_text(), 'an older skill')
        self.assertEqual((bin_dir / 'my-own-tool').read_text(), 'never a target')
        installed = self.tree()
        again = self.run_install('--replace')                                  # nothing in the way: no second backup
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn('rollback:', again.stdout)
        self.assertEqual([p.name for p in backup.parent.iterdir()], [backup.name])
        self.assertEqual(self.tree(), installed)
        undone = self.undo(backup / 'rollback.sh')
        self.assertEqual(undone.stderr, '')
        self.assertIn(f'restored {bin_dir}/herdr-send', undone.stdout)
        self.assertEqual(undone.stdout.splitlines()[-1], 'rolled back: every link and folder that run made is undone')
        self.assertEqual(self.tree(), before)                                  # the links it made are gone too

    def test_a_rollback_leaves_a_target_someone_changed_since(self):
        self.older_install()
        backup = self.rollback(self.run_install('--replace')).parent
        mine = self.home / '.local/bin/herdr-send'
        mine.unlink()
        mine.write_text('put here after the install')
        undone = self.undo(backup / 'rollback.sh', 1)
        self.assertIn(f'left {mine}: something else is there now; its original is {backup}/.local/bin/herdr-send', undone.stderr)
        self.assertEqual(mine.read_text(), 'put here after the install')
        self.assertEqual((backup / '.local/bin/herdr-send').read_text(), 'an older copy of herdr-send')
        self.assertIn(f'restored {self.home}/.local/bin/fleet-job', undone.stdout)   # the rest is still undone

    @unittest.skipIf(os.geteuid() == 0, 'root can move out of a read-only folder')
    def test_a_move_that_fails_stops_before_the_link_and_leaves_the_folder(self):
        own = self.home / '.claude/skills/stampede'  # the first target, so nothing was linked before it'
        own.mkdir(parents=True)
        (own / 'SKILL.md').write_text('an older skill')
        before = self.tree()
        self.read_only(own.parent)
        result = self.run_install('--replace')
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f'install.sh: could not move {own} to ', result.stderr)
        self.assertFalse(own.is_symlink())
        self.assertEqual((own / 'SKILL.md').read_text(), 'an older skill')
        self.assertFalse((self.home / '.local/bin').exists(), 'it stopped before the commands')
        undone = self.undo(self.rollback(result, 'stderr'))                      # journaled, never done: skipped
        self.assertNotIn('left', undone.stderr)
        self.assertEqual(self.tree(), before)

    def test_a_journal_that_cannot_be_written_after_a_move_stops_and_the_rollback_still_restores(self):
        self.older_install()
        before = self.tree()
        env = self.fake('mv', '/bin/mv "$@" || exit $?\n/bin/chmod a-w "$HOME"/.local/state/stampede/backup-*/journal')
        result = self.run_install('--replace', env=env)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('could not write', result.stderr)
        script = self.rollback(result, 'stderr')
        self.assertIn(f'replaced {self.home}/.claude/skills/fleet', result.stdout)   # one move, then the write failed
        self.undo(script)
        self.assertEqual(self.tree(), before)

    def test_a_backup_folder_already_there_gets_a_new_name_before_anything_changes(self):
        state = self.home / '.local/state/stampede'
        stamp = subprocess.run(['date', '+%s'], capture_output=True, text=True).stdout.strip()
        taken = []
        for ahead in range(10):                                                # this second and the next nine
            name = subprocess.run(['date', '-r', str(int(stamp) + ahead), '+backup-%Y%m%d-%H%M%S'] if platform.system() == 'Darwin'
                                  else ['date', '-d', f'@{int(stamp) + ahead}', '+backup-%Y%m%d-%H%M%S'],
                                  capture_output=True, text=True).stdout.strip()
            (state / name).mkdir(parents=True)
            taken.append(state / name)
        before = self.tree(skip=('\0',))
        result = self.run_install('--replace')
        self.assertEqual(result.returncode, 0, result.stderr)
        script = self.rollback(result)
        self.assertRegex(script.parent.name, r'-2$')
        self.assertTrue(all(list(t.iterdir()) == [] for t in taken), 'a folder already there is never used')
        self.undo(script)
        self.assertEqual({k: v for k, v in self.tree(skip=('\0',)).items() if script.parent.name not in k}, before)

    @unittest.skipIf(os.geteuid() == 0, 'root can write into a read-only folder')
    def test_a_rollback_that_cannot_move_an_original_back_says_where_it_is_and_exits_1(self):
        bin_dir = self.home / '.local/bin'
        bin_dir.mkdir(parents=True)
        (bin_dir / 'stampede').write_text('an older stampede')
        script = self.rollback(self.run_install('--replace'))
        (bin_dir / 'stampede').unlink()
        self.read_only(bin_dir)
        undone = self.undo(script, 1)
        saved = script.parent / '.local/bin/stampede'
        self.assertIn(f'left {bin_dir}/stampede: could not move it back; its original is still {saved}', undone.stderr)
        self.assertEqual(saved.read_text(), 'an older stampede')
        self.assertIn('rollback incomplete', undone.stderr)
        self.assertNotIn('rolled back', undone.stdout)

    @unittest.skipIf(os.geteuid() == 0, 'root can write into a read-only folder')
    def test_a_rollback_that_cannot_remove_a_link_says_so_and_exits_1(self):
        bin_dir = self.home / '.local/bin'
        bin_dir.mkdir(parents=True)
        (bin_dir / 'stampede').write_text('an older stampede')
        script = self.rollback(self.run_install('--replace'))
        self.read_only(bin_dir)
        undone = self.undo(script, 1)
        saved = script.parent / '.local/bin/stampede'
        self.assertIn(f'left {bin_dir}/stampede: could not remove the link install.sh made', undone.stderr)
        self.assertIn(f'  its original is {saved}', undone.stderr)
        self.assertEqual(saved.read_text(), 'an older stampede')
        self.assertNotIn('rolled back', undone.stdout)

    def test_the_printed_rollback_line_runs_as_pasted_in_an_odd_home(self):
        for odd in ('a home with spaces', 'home-$(touch marker)'):
            with self.subTest(home=odd):
                scratch = Path(tempfile.mkdtemp(dir=self.home))
                home = scratch / odd
                (home / '.local/bin').mkdir(parents=True)
                (home / '.local/bin/stampede').write_text('an older stampede')
                env = {**self.env, 'HOME': str(home)}
                result = self.run_install('--replace', env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                line = result.stdout.splitlines()[-1]
                self.assertTrue(line.startswith('rollback: '), line)
                undone = subprocess.run(['bash', '-c', line[len('rollback: '):]], cwd=scratch, env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(undone.returncode, 0, undone.stderr)
                self.assertFalse((scratch / 'marker').exists(), 'the pasted line ran part of the path')
                self.assertEqual((home / '.local/bin/stampede').read_text(), 'an older stampede')

    @unittest.skipIf(os.geteuid() == 0, 'root can write into a read-only folder')
    def test_a_new_link_that_fails_after_a_replace_stops_with_exit_1_and_the_rollback_line(self):
        own = self.home / '.claude/skills/stampede'
        own.mkdir(parents=True)
        (own / 'SKILL.md').write_text('an older skill')
        bin_dir = self.home / '.local/bin'
        bin_dir.mkdir(parents=True)
        before = self.tree()
        self.read_only(bin_dir)
        result = self.run_install('--replace')
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f'install.sh: could not link {bin_dir}/stampede; stopped', result.stderr)
        script = self.rollback(result, 'stderr')
        self.assertEqual((script.parent / '.claude/skills/stampede/SKILL.md').read_text(), 'an older skill')
        bin_dir.chmod(0o755)
        self.undo(script)
        self.assertEqual(self.tree(), before)

    def test_a_link_journaled_but_never_made_is_skipped_and_ln_exit_codes_become_1(self):
        self.older_install()
        before = self.tree()
        env = self.fake('ln', 'exit 9')
        result = self.run_install('--replace', env=env)
        self.assertEqual(result.returncode, 1, result.stdout)
        script = self.rollback(result, 'stderr')
        self.assertTrue(script.with_name('journal').read_text().startswith('step link '))
        self.undo(script)
        self.assertEqual(self.tree(), before)
        plain = self.run_install(env=env)                                       # without --replace: exit as on main
        self.assertEqual(plain.returncode, 9)
        self.assertNotIn('rollback', plain.stdout + plain.stderr)

    def test_dry_run_replace_names_each_target_and_changes_nothing(self):
        self.older_install()
        before = self.tree(skip=('\0',))
        result = self.run_install('--dry-run', '--replace')
        self.assertEqual(result.returncode, 0, result.stderr)
        replaced = re.findall(r'(?m)^would replace (\S+) \(backup in (\S+)\)$', result.stdout)
        self.assertEqual(sorted(path for path, _ in replaced), sorted(str(self.home / p) for p in (
            '.claude/skills/fleet', '.local/bin/fleet-job', '.local/bin/herdr-send', '.local/bin/stampede')))
        self.assertRegex(replaced[0][1], rf'^{re.escape(str(self.home))}/\.local/state/stampede/backup-\d{{8}}-\d{{6}}$')
        self.assertIn(f'would link {self.home}/.local/bin/herdr-doctor', result.stdout)
        self.assertNotIn('rollback:', result.stdout)
        self.assertEqual(self.tree(skip=('\0',)), before)

    def test_without_replace_the_skip_names_the_flag_and_no_backup_is_made(self):
        self.older_install()
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'skip {self.home}/.local/bin/herdr-send: something else is there; left as is '
                      '(--replace backs it up and links)', result.stdout)
        self.assertNotIn('rollback:', result.stdout)
        self.assertFalse((self.home / '.local/state').exists())
        self.assertIn('[--replace] [--no-skills]', self.run_install('--bogus').stderr)

    def test_no_skills_links_the_commands_and_leaves_every_skill_alone(self):
        self.older_install()
        (self.home / '.codex').mkdir()
        result = self.run_install('--replace', '--no-skills')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('skip ~/.claude/skills: --no-skills', result.stdout)
        self.assertIn('skip ~/.codex/skills: --no-skills', result.stdout)
        self.assertEqual((self.home / '.claude/skills/fleet/SKILL.md').read_text(), 'an older skill')
        self.assertFalse((self.home / '.claude/skills/stampede').exists())
        self.assertFalse((self.home / '.codex/skills').exists())
        self.assertEqual((self.home / '.local/bin/fleet-job').resolve(), ROOT / 'scripts/stampede')

    def test_replace_in_a_managed_checkout_journals_its_relinks_so_the_rollback_points_them_back(self):
        first, second = self.managed_checkout(1), self.managed_checkout(2)
        self.assertEqual(self.run_install('--no-skills', '--no-supervise', root=first).returncode, 0)
        before = self.tree()
        result = self.run_install('--replace', '--no-skills', '--no-supervise', root=second)   # only relinks: still a rollback
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.home / '.local/bin/stampede'), str(second / 'scripts/stampede'))
        undone = subprocess.run(['bash', str(self.rollback(result))], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual((undone.returncode, undone.stderr), (0, ''))
        self.assertEqual(os.readlink(self.home / '.local/bin/stampede'), str(first / 'scripts/stampede'))
        self.assertEqual(self.tree(), before)
        plain = self.run_install('--no-skills', '--no-supervise', root=second)                 # without --replace: a relink, as before
        self.assertIn(f'relinked {self.home}/.local/bin/stampede', plain.stdout)
        self.assertNotIn('rollback:', plain.stdout)

    def made_then_changed(self, change):
        """A --replace in a fresh home (it makes ~/.local/bin), then ~/.local/bin swapped by change; the rollback's result."""
        script = self.rollback(self.run_install('--replace'))
        bin_dir = self.home / '.local/bin'
        bin_dir.rename(self.home / 'moved-bin')
        change(bin_dir)
        return bin_dir, self.undo(script, 1)

    def test_a_folder_the_run_made_that_is_a_file_now_is_left_and_named(self):
        bin_dir, undone = self.made_then_changed(lambda path: path.write_text('a file of the owner'))
        self.assertIn(f'left {bin_dir}: a folder install.sh made is something else now', undone.stderr)
        self.assertEqual(bin_dir.read_text(), 'a file of the owner')
        self.assertNotIn('rolled back', undone.stdout)

    def test_a_folder_the_run_made_that_is_a_link_now_is_left_and_named(self):
        empty = self.home / 'empty'
        empty.mkdir()
        bin_dir, undone = self.made_then_changed(lambda path: path.symlink_to(empty))
        self.assertIn(f'left {bin_dir}: a folder install.sh made is a link now', undone.stderr)
        self.assertEqual(os.readlink(bin_dir), str(empty))
        self.assertTrue(empty.is_dir())
        self.assertNotIn('rolled back', undone.stdout)

    def test_a_folder_that_cannot_be_made_stops_before_its_step_is_journaled(self):
        (self.home / '.claude/skills').write_text('a file where the skills folder goes')
        result = self.run_install('--replace')
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f'install.sh: could not make the folder {self.home}/.claude/skills: something else is there; stopped', result.stderr)
        self.assertNotIn('rollback:', result.stderr)                          # nothing changed, nothing to roll back
        journal = next((self.home / '.local/state/stampede').iterdir()) / 'journal'
        self.assertEqual(journal.read_text(), '')
        self.assertEqual((self.home / '.claude/skills').read_text(), 'a file where the skills folder goes')

    def linux(self):
        """A Linux-looking PATH: uname says Linux, systemctl --user answers and records each call."""
        env = self.fake('uname', 'echo Linux')
        self.fake('systemctl', 'echo "$*" >> "$HOME/systemctl-calls"; exit 0')
        return env

    def test_replace_saves_an_older_marked_timer_unit_and_the_rollback_says_it_stays(self):
        units = self.home / '.config/systemd/user'
        units.mkdir(parents=True)
        custom = '# stampede-unit\n[Service]\nEnvironment=USER_CUSTOM_VALUE=keep-me\n'
        (units / 'herdr-event-watchdog.service').write_text(custom)
        (units / 'herdr-events-flush.timer').write_text('[Timer]\nOnUnitActiveSec=1h\n')   # unmarked: the owner's own
        env = self.linux()
        dry = self.run_install('--dry-run', '--replace', '--supervise', env=env)
        self.assertIn(f'would replace {units}/herdr-event-watchdog.service (backup in ', dry.stdout)
        self.assertFalse((self.home / '.local/state').exists())
        result = self.run_install('--replace', '--supervise', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        script = self.rollback(result)
        saved = script.parent / '.config/systemd/user/herdr-event-watchdog.service'
        self.assertEqual(saved.read_text(), custom)
        self.assertIn(f'replaced {units}/herdr-event-watchdog.service (stampede\'s own unit; the old one is in {saved})', result.stdout)
        self.assertIn(f'skip {units}/herdr-events-flush.timer: something else is there; left as is', result.stdout)
        self.assertEqual((units / 'herdr-events-flush.timer').read_text(), '[Timer]\nOnUnitActiveSec=1h\n')
        self.assertIn(f'timer unit files written: {units}/herdr-event-watchdog.service (its older copy is {saved}), '
                      f'{units}/herdr-event-watchdog.timer, {units}/herdr-events-flush.service. They are stampede\'s own', result.stdout)
        written = (units / 'herdr-event-watchdog.service').read_text()
        self.assertNotIn('keep-me', written)
        undone = self.undo(script)
        self.assertIn(f'kept stampede\'s own timer unit files, which a rollback leaves: {units}/herdr-event-watchdog.service '
                      f'(its older copy is {saved})', undone.stdout)
        self.assertEqual(undone.stdout.splitlines()[-1], 'rolled back: every link and folder that run made is undone')
        self.assertNotIn('every change', undone.stdout)
        self.assertEqual((units / 'herdr-event-watchdog.service').read_text(), written)   # stays, as the rollback said

    def test_a_unit_whose_write_failed_is_named_neither_by_the_install_nor_by_the_rollback(self):
        (self.home / '.config').write_text('a file where the config folder goes')
        result = self.run_install('--replace', '--supervise', env=self.linux())
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('could not make', result.stderr)
        self.assertNotIn('timer unit files written', result.stdout + result.stderr)
        undone = self.undo(self.rollback(result, 'stderr'))
        self.assertNotIn('kept', undone.stdout)
        self.assertEqual(undone.stdout.splitlines()[-1], 'rolled back: every link and folder that run made is undone')
        self.assertEqual((self.home / '.config').read_text(), 'a file where the config folder goes')

    def test_replace_keeps_a_timer_unit_that_is_already_right_and_a_plain_install_rewrites_as_before(self):
        env = self.linux()
        self.assertEqual(self.run_install('--supervise', env=env).returncode, 0)
        unit = self.home / '.config/systemd/user/herdr-event-watchdog.service'
        os.utime(unit, (1, 1))
        again = self.run_install('--replace', '--supervise', env=env)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn(f'ok {unit}', again.stdout)
        self.assertNotIn('rollback:', again.stdout)
        self.assertFalse((self.home / '.local/state/stampede').exists(), 'nothing changed, so no backup')
        self.assertEqual(unit.stat().st_mtime, 1)
        unit.write_text('# stampede-unit\nan older one\n')
        plain = self.run_install('--supervise', env=env)                        # without --replace: rewritten, no backup
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn('an older one', unit.read_text())
        self.assertNotIn(str(unit), plain.stdout)
        self.assertFalse((self.home / '.local/state/stampede').exists())

    def test_a_folder_among_the_helpers_is_not_linked(self):
        root = self.managed_checkout(1)
        (root / 'skills/grokbot-stampede/scripts/__pycache__').mkdir()
        result = self.run_install(root=root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.lexists(self.home / '.local/bin/__pycache__'))
        self.assertTrue((self.home / '.local/bin/herdr-doctor').is_symlink())

    @unittest.skipIf(tomllib is None, 'tomllib is in Python 3.11 and later')
    def test_manifest_commands_exist(self):
        manifest = tomllib.loads((ROOT / 'herdr-plugin.toml').read_text())
        self.assertEqual(manifest['min_herdr_version'], '0.9.4')
        self.assertEqual(manifest['events'][0]['on'], 'pane.agent_status_changed')
        for kind in ('build', 'events'):
            for entry in manifest[kind]:
                self.assertEqual(entry['command'][0], 'bash')
                self.assertTrue((ROOT / entry['command'][1]).is_file(), entry['command'])

    def test_plugin_event_posts_done_and_idle_after_working_only(self):
        bin_dir = self.home / '.local/bin'
        bin_dir.mkdir(parents=True)
        posted = self.home / 'posted.jsonl'
        (bin_dir / 'herdr-event-post').write_text(f'#!/bin/bash\ncat >> "{posted}"\n')
        (bin_dir / 'herdr').write_text('#!/bin/bash\ncase "$1 $2" in "workspace list") '
                                       'echo \'{"result":{"workspaces":[{"workspace_id":"w1","label":"demo"}]}}\';; esac\n')
        for f in bin_dir.iterdir():
            f.chmod(0o755)
        env = {**self.env, 'PATH': f'{bin_dir}:/usr/bin:/bin:/opt/homebrew/bin'}
        env.pop('HERDR_BIN_PATH', None)
        for status in ('working', 'idle', 'idle', 'done'):
            event = {'data': {'pane_id': 'w1:p1', 'workspace_id': 'w1', 'agent_status': status, 'agent': 'claude'}}
            subprocess.run(['bash', str(ROOT / 'scripts/herdr-plugin-event')], check=True, timeout=30,
                           env={**env, 'HERDR_PLUGIN_EVENT_JSON': json.dumps(event)})
        sent = [json.loads(line) for line in posted.read_text().splitlines()]
        self.assertEqual([(e['state'], e['previous_state']) for e in sent], [('idle', 'working'), ('done', 'idle')])
        self.assertEqual((sent[0]['pane'], sent[0]['workspace_label'], sent[0]['source']), ('w1:p1', 'demo', 'herdr'))

    def test_plugin_event_without_relay_logs_only_and_never_sends(self):
        self.assertEqual(self.run_install().returncode, 0)
        bin_dir = self.home / '.local/bin'
        (bin_dir / 'herdr').write_text('#!/bin/bash\necho \'{"result":{"workspaces":[]}}\'\n')
        (bin_dir / 'curl').write_text('#!/bin/bash\ntouch "$HOME/network-called"\nexit 1\n')
        for name in ('herdr', 'curl'):
            (bin_dir / name).chmod(0o755)
        env = {k: v for k, v in self.env.items() if not k.startswith('HERDR_')}
        event = {'data': {'pane_id': 'w1:p1', 'workspace_id': 'w1', 'agent_status': 'done'}}
        env.update(PATH=f'{bin_dir}:/opt/homebrew/bin:/usr/bin:/bin',
                   HERDR_PLUGIN_EVENT_JSON=json.dumps(event), HERDR_EVENTS_MACHINE='fixture')
        result = subprocess.run(['bash', str(ROOT / 'scripts/herdr-plugin-event')],
                                env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('logged-only (no route URL)', events_log(self.home).read_text())
        self.assertFalse((self.home / 'network-called').exists())
        self.assertFalse((self.home / '.herdr-events/queue').exists())

    def _linux_env(self, systemctl):
        bin_dir = self.home / 'fake-bin'
        bin_dir.mkdir()
        (bin_dir / 'systemctl').write_text(systemctl)
        (bin_dir / 'systemctl').chmod(0o755)
        env = {**self.env, 'PATH': f'{bin_dir}:/usr/bin:/bin'}
        return env

    def _stale_loop_pid(self):
        """A pid file left by a loop that died, whose pid now belongs to an unrelated live process."""
        unrelated = subprocess.Popen(['sleep', '300'])
        self.addCleanup(lambda: (unrelated.kill(), unrelated.wait()))
        state = self.home / '.local/state/herdr-events'
        state.mkdir(parents=True, exist_ok=True)
        (state / 'supervise.pid').write_text(f'{unrelated.pid}\n')
        return unrelated

    def test_linux_systemd_units_when_the_user_bus_answers(self):
        if platform.system() != 'Linux':
            self.skipTest('systemd user timers are the Linux supervisor')
        env = self._linux_env('#!/bin/bash\nprintf \'%s\\n\' "$*" >> "$HOME/systemctl-calls"\n'
                              'case "$1 $2" in "--user show-environment") exit 0;; esac\nexit 0\n')
        unrelated = self._stale_loop_pid()
        dry = self.run_install('--dry-run', '--supervise', env=env)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertIn('would enable systemd user timers', dry.stdout)
        self.assertFalse((self.home / '.config/systemd/user/herdr-event-watchdog.timer').exists())
        result = self.run_install('--supervise', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ok systemd user timers', result.stdout)
        timer = (self.home / '.config/systemd/user/herdr-event-watchdog.timer').read_text()
        self.assertIn('stampede-unit', timer)
        self.assertIn('OnUnitActiveSec=5min', timer)
        self.assertIn('OnUnitActiveSec=2min', (self.home / '.config/systemd/user/herdr-events-flush.timer').read_text())
        calls = (self.home / 'systemctl-calls').read_text()
        self.assertIn('--user enable --now herdr-event-watchdog.timer herdr-events-flush.timer', calls)
        again = self.run_install('--supervise', env=env)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn('linked', again.stdout)
        self.assertIsNone(unrelated.poll(), 'a stale pid file must never get its process killed')

    def test_linux_rex_watcher_is_a_systemd_user_service_that_runs_the_rex_cli_install_found(self):
        env = self._linux_env('#!/bin/bash\nprintf \'%s\\n\' "$*" >> "$HOME/systemctl-calls"\n'
                              'case "$1 $2" in\n'
                              '  "--user show-environment") exit 0;;\n'
                              '  "--user show") echo "${FAKE_FRAGMENT:-$HOME/.config/systemd/user/herdr-event-rex.service}";;\n'
                              '  "--user is-enabled") cat "$HOME/rex-enabled" 2>/dev/null || echo disabled;;\n'
                              '  "--user enable") [ "$3" = herdr-event-rex.service ] && echo enabled > "$HOME/rex-enabled";;\n'
                              '  "--user disable") echo disabled > "$HOME/rex-enabled";;\n'
                              'esac\nexit 0\n')
        bin_dir = self.home / 'fake-bin'
        (bin_dir / 'uname').write_text('#!/bin/bash\necho Linux\n')
        (bin_dir / 'uname').chmod(0o755)
        unit = self.home / '.config/systemd/user/herdr-event-rex.service'
        none = self.run_install('--supervise', env={**env, 'REX': str(self.home / 'no-rex')})
        self.assertEqual(none.returncode, 0, none.stderr)
        self.assertIn(f'skip the Rex watcher: {self.home}/no-rex not found: REX in the environment names no program', none.stdout)
        self.assertFalse(unit.exists())
        rex = bin_dir / 'rex'   # on this shell's PATH: its full path goes into the unit, so the service runs it too
        rex.write_text('#!/bin/bash\nexit 0\n')
        rex.chmod(0o755)
        dry = self.run_install('--dry-run', '--supervise', env=env)
        self.assertIn(f'would enable and restart the Rex watcher (systemd user service herdr-event-rex, REX={rex})', dry.stdout)
        self.assertFalse(unit.exists())
        elsewhere = self.run_install('--supervise', env={**env, 'FAKE_FRAGMENT': '/etc/systemd/user/herdr-event-rex.service'})
        self.assertIn("skip the Rex watcher: the user manager loads herdr-event-rex from '/etc/systemd/user/herdr-event-rex.service'",
                      elsewhere.stderr)
        self.assertNotIn('--user enable herdr-event-rex.service', (self.home / 'systemctl-calls').read_text())
        result = self.run_install('--supervise', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'ok Rex watcher (systemd user service herdr-event-rex, REX={rex})', result.stdout)
        text = unit.read_text()
        for line in ('stampede-unit', 'Type=exec', f'Environment="REX={rex}"', 'ExecStart=%h/.local/bin/herdr-event-rex',
                     'Restart=always', 'WantedBy=default.target'):
            self.assertIn(line, text)
        calls = (self.home / 'systemctl-calls').read_text()
        self.assertIn('--user enable herdr-event-rex.service\n--user restart herdr-event-rex.service', calls)
        slash = self.run_install('--supervise', env={**env, 'XDG_CONFIG_HOME': f'{self.home}/.config/'})   # the same file, spelled with //
        self.assertIn('ok Rex watcher', slash.stdout, slash.stderr)
        self.assertNotIn('Rex watcher', self.run_install('--no-supervise', env=env).stdout)
        unit.unlink()
        (self.home / 'rex-enabled').write_text('disabled\n')   # as before an install that enables it
        replaced = self.run_install('--replace', '--supervise', env=env)
        self.assertEqual(replaced.returncode, 0, replaced.stderr)
        rollback = next((self.home / '.local/state/stampede').glob('backup-*/rollback.sh'))
        self.assertIn('step enabled herdr-event-rex.service', (rollback.parent / 'journal').read_text())
        undone = subprocess.run(['bash', str(rollback)], env=env, capture_output=True, text=True, timeout=15)
        self.assertIn('disabled herdr-event-rex.service', undone.stdout, undone.stderr)
        self.assertIn('--user disable --now herdr-event-rex.service', (self.home / 'systemctl-calls').read_text())

    def test_linux_loop_when_systemd_user_is_absent(self):
        if platform.system() != 'Linux':
            self.skipTest('the flock loop is the Linux fallback')
        state = self.home / '.local/state/herdr-events'

        def stop():
            pidfile = state / 'supervise.pid'
            if not pidfile.is_file():
                return
            try:
                os.kill(int(pidfile.read_text().strip()), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass
        self.addCleanup(stop)
        env = self._linux_env('#!/bin/bash\nexit 1\n')
        unrelated = self._stale_loop_pid()
        result = self.run_install('--supervise', env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('started the event loop', result.stdout)
        pid = int((state / 'supervise.pid').read_text())
        self.assertNotEqual(pid, unrelated.pid)
        self.assertIsNone(unrelated.poll())
        os.kill(pid, 0)  # the flock holder is alive
        again = self.run_install('--supervise', env=env)
        self.assertIn('ok event loop', again.stdout)
        self.assertEqual(int((state / 'supervise.pid').read_text()), pid)


class UnattendedSettings(unittest.TestCase):
    """The one-time settings command in unattended-setup.md, taken from the page and run in a scratch HOME: it makes
    ~/.claude/settings.json from nothing, adds what is missing, sets auto-mode-setup off, keeps every other setting,
    backs a changed file up under a name no backup has yet, and writes nothing when nothing would change."""

    def run_snippet(self, home):
        page = (ROOT / 'skills/fleet/references/unattended-setup.md').read_text()
        code = page.split("python3 - <<'EOF'\n", 1)[1].split('\nEOF\n', 1)[0]
        env = {'HOME': str(home), 'PATH': os.environ['PATH']}
        done = subprocess.run([sys.executable, '-'], input=code, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def settings(self, home):
        return home / '.claude/settings.json'

    def backups(self, home):
        return sorted((home / '.claude').glob('settings.json.bak-*'))

    def test_from_nothing_an_empty_file_or_other_settings(self):
        other = '{"theme": "dark", "skillOverrides": {"auto-mode-setup": "on", "x": "y"}, "permissions": {"allow": ["Bash(ls:*)"]}}'
        for start in (None, '', other):
            with tempfile.TemporaryDirectory() as folder:
                home = Path(folder)
                if start is not None:
                    (home / '.claude').mkdir()
                    self.settings(home).write_text(start)
                self.run_snippet(home)
                first = json.loads(self.settings(home).read_text())
                self.assertEqual(len(self.backups(home)), 0 if start is None else 1, 'only a file that exists is backed up')
                self.assertEqual(first['skillOverrides']['auto-mode-setup'], 'off', start)
                self.assertIn('Bash(herdr agent start:*)', first['permissions']['allow'])
                if start:
                    self.assertEqual((first['theme'], first['skillOverrides']['x']), ('dark', 'y'), 'other keys are kept')
                    self.assertIn('Bash(ls:*)', first['permissions']['allow'])

    def test_three_runs_make_one_backup_of_the_original(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / '.claude').mkdir()
            original = b'{"theme": "dark"}\n'
            self.settings(home).write_bytes(original)
            self.assertIn('settings.json updated', self.run_snippet(home))
            written = self.settings(home).read_bytes()
            for _ in range(2):
                self.assertIn('already set', self.run_snippet(home))
                self.assertEqual(self.settings(home).read_bytes(), written, 'a run with nothing to change writes nothing')
            self.assertEqual([b.read_bytes() for b in self.backups(home)], [original])

    def test_a_backup_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / '.claude').mkdir()
            self.settings(home).write_text('{"theme": "dark"}')
            self.run_snippet(home)
            changed = json.loads(self.settings(home).read_text())
            changed['skillOverrides']['auto-mode-setup'] = 'on'
            self.settings(home).write_text(json.dumps(changed))
            self.run_snippet(home)   # most often in the same second as the first: the second backup takes a -2 name
            self.assertEqual(sorted(b.read_text() for b in self.backups(home)), sorted(['{"theme": "dark"}', json.dumps(changed)]))


if __name__ == '__main__':
    unittest.main()
