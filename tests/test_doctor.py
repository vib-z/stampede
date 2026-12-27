"""Read-only doctor checks in a temporary HOME, with no live Herdr or launchd access."""
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_platform import fake_loop

ROOT = Path(__file__).resolve().parents[1]
MAC_APP = 'Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex'
SYSTEM_REX = ('/usr/local/bin/rex', '/usr/bin/rex')  # Rex's Linux tarball and package: a test cannot place or hide them


class Doctor(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.bin = self.home / '.local/bin'
        for app in ('.claude', '.codex'):
            (self.home / app).mkdir()
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(('HERDR_', 'FLEET_', 'STAMPEDE_', 'REX'))}  # REX names a Rex CLI: none here
        self.env.update(HOME=str(self.home), PATH=f'{self.bin}:/opt/homebrew/bin:/usr/bin:/bin',
                        STAMPEDE_NO_UPDATE_CHECK='1', HC_SOCKET=str(self.home / 'no-core.sock'))  # never this machine's own core
        for name in ('XDG_STATE_HOME', 'XDG_CONFIG_HOME'):   # a GitHub Linux runner sets both: the settings file is HOME's
            self.env.pop(name, None)
        subprocess.run(['bash', str(ROOT / 'install.sh')], env=self.env, check=True,
                       capture_output=True, timeout=15)
        self.fake('herdr', '''case "$1 $2" in
  "--version ") echo "herdr ${TEST_CLIENT_VERSION:-0.9.5}";;
  "status ") printf 'client:\n  version: 0.9.5\nserver:\n  status: %s\n  version: %s\n' "${TEST_SERVER_STATE:-running}" "${TEST_SERVER_VERSION:-0.9.5}";;
  "plugin list") if [ "${3:-}" = --json ]; then
      [ -n "${TEST_MANAGED:-}" ] && printf '{"result":{"plugins":[{"plugin_id":"stampede","source":{"managed_path":"%s"}}]}}' "$TEST_MANAGED"
    elif [ "${TEST_PLUGIN:-0}" = 1 ]; then echo '- stampede (stampede) enabled [local:test]'; fi;;
  "workspace list") echo '{"result":{"workspaces":[]}}';;
  *) exit 99;;
esac
exit 0
''')
        self.fake('launchctl', '''echo launchctl >> "$HOME/calls"
[ "${TEST_LAUNCHD:-0}" = 1 ] && printf '%s\n' "- 0 ${TEST_LAUNCHD_PREFIX:-local}.herdr-event-watchdog" "- 0 ${TEST_LAUNCHD_PREFIX:-local}.herdr-events-flush"
[ "${TEST_REX_WATCH:-0}" = 1 ] && printf '%s\n' "123 0 ${TEST_LAUNCHD_PREFIX:-local}.herdr-event-rex"
[ "${TEST_REX_WATCH:-0}" = stopped ] && printf '%s\n' "- 78 ${TEST_LAUNCHD_PREFIX:-local}.herdr-event-rex"
exit 0
''')
        self.fake('df', "printf 'Filesystem 1024-blocks Used Available Capacity Mounted\\nfixture 99999999 0 %s 0%% /\\n' \"${TEST_DISK_KB:-52428800}\"\n")
        self.fake('systemctl', 'exit 1\n')  # a real user bus must not decide these checks

    def fake(self, name, body):
        path = self.bin / name
        if path.is_symlink():
            path.unlink()
        path.write_text('#!/bin/bash\n' + body)
        path.chmod(0o755)

    def doctor(self, *flags, **env):
        return subprocess.run([str(self.bin / 'herdr-doctor'), *flags],
                              env={**self.env, **env}, capture_output=True, text=True, timeout=15)

    def assert_problem(self, result, text):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('PROBLEM ' + text, result.stdout)

    def test_clean_core_is_read_only_and_never_calls_launchctl(self):
        before = sorted(str(p.relative_to(self.home)) for p in self.home.rglob('*'))
        result = self.doctor()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok stampede ' + (ROOT / 'VERSION').read_text().strip(), result.stdout)
        self.assertEqual(result.stdout.count('ok event relay not installed (optional)'), 1)
        self.assertIn('warn event plugin not enabled (optional)', result.stdout)
        self.assertNotIn('PROBLEM', result.stdout)
        self.assertEqual(before, sorted(str(p.relative_to(self.home)) for p in self.home.rglob('*')))

    def test_enabled_plugin_alone_does_not_require_the_bot_relay(self):
        result = self.doctor(TEST_PLUGIN='1')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok event plugin enabled', result.stdout)
        self.assertIn('event relay not installed (optional)', result.stdout)

    def test_explicit_relay_requires_hooks_plugin_jobs_and_routes(self):
        result = self.doctor('--relay')
        for text in ('event plugin not enabled', 'Claude hook Stop missing',
                     'Codex notify line missing', 'no route file', *self.timer_problems()):
            self.assert_problem(result, text)
        self.assertNotIn('event relay not installed', result.stdout)

    def test_each_relay_configuration_signal_enables_full_checks(self):
        signals = [
            ('.config/herdr-events/routes', None),
            ('Library/LaunchAgents/local.herdr-event-watchdog.plist', ''),
            ('Library/LaunchAgents/local.herdr-events-flush.plist', ''),
            ('.claude/settings.json', json.dumps({'hooks': {'Stop': [{'hooks': [
                {'command': 'herdr-event-claude-hook'}]}]}})),
            ('.codex/config.toml', 'notify = ["herdr-event-codex-notify"]\n'),
            ('.codex/config.toml', 'model = "x"\nnotify = [\n  "herdr-event-codex-notify",\n]\n'),  # over several lines
        ]
        for name, content in signals:
            with self.subTest(signal=name, content=content):
                path = self.home / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if content is None:
                    path.mkdir()
                else:
                    path.write_text(content)
                result = self.doctor()
                self.assert_problem(result, self.timer_problems()[-1])
                if name == '.codex/config.toml':
                    self.assertIn('ok Codex notify chains herdr-event-codex-notify', result.stdout)
                if content is None:
                    path.rmdir()
                else:
                    path.unlink()

    def configure_relay(self, armed=True):
        hooks = {event: [{'hooks': [{'command': 'herdr-event-claude-hook'}]}]
                 for event in ('Stop', 'StopFailure', 'Notification')}
        (self.home / '.claude/settings.json').write_text(json.dumps({'hooks': hooks}))
        (self.home / '.codex/config.toml').write_text('notify = ["herdr-event-codex-notify"]\n')
        routes = self.home / 'custom-routes'
        routes.mkdir()
        route = routes / 'bot'
        route.write_text('private route content must never print\n')
        route.chmod(0o600)
        env = {'TEST_PLUGIN': '1', 'HERDR_EVENTS_ROUTES_DIR': str(routes)}
        if armed:
            env.update(self.arm_supervisor())
        return env

    def timer_problems(self):
        if platform.system() == 'Darwin':
            return ('launchd local.herdr-event-watchdog not loaded', 'launchd local.herdr-events-flush not loaded')
        return ('event loop not running',)

    def arm_supervisor(self):
        """The timer check passes: launchd on macOS, a live loop in the pid file on Linux (the fake systemctl declines the bus)."""
        if platform.system() == 'Darwin':
            return {'TEST_LAUNCHD': '1'}
        state = self.home / '.local/state/herdr-events'
        state.mkdir(parents=True, exist_ok=True)
        proc = fake_loop(self.home)

        def stop(p=proc):
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=5)
        self.addCleanup(stop)
        (state / 'supervise.pid').write_text(f'{proc.pid}\n')
        return {}

    def test_linux_a_stale_loop_pid_is_not_a_running_loop(self):
        if platform.system() != 'Linux':
            self.skipTest('the flock loop is the Linux fallback')
        env = self.configure_relay(armed=False)
        unrelated = subprocess.Popen(['sleep', '300'])  # the dead loop's pid, now another process's
        self.addCleanup(lambda: (unrelated.kill(), unrelated.wait()))
        state = self.home / '.local/state/herdr-events'
        state.mkdir(parents=True, exist_ok=True)
        (state / 'supervise.pid').write_text(f'{unrelated.pid}\n')
        self.assert_problem(self.doctor(**env), 'event loop not running')

    def test_full_relay_passes_with_custom_routes_and_hides_contents(self):
        result = self.doctor(**self.configure_relay())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok 1 route files', result.stdout)
        self.assertNotIn('private route content', result.stdout + result.stderr)

    def test_a_route_that_is_not_private_is_a_warning(self):
        env = self.configure_relay()
        route = next(Path(env['HERDR_EVENTS_ROUTES_DIR']).iterdir())
        route.chmod(0o644)
        result = self.doctor(**env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'warn route {route.name} is mode 644: chmod 600', result.stdout)

    def test_linux_systemd_timers_pass_when_systemctl_says_active(self):
        if platform.system() != 'Linux':
            self.skipTest('systemd user timers are the Linux supervisor')
        self.fake('systemctl', '''case "$1 $2" in
  "--user show-environment") exit 0;;
  "--user is-enabled") echo enabled; exit 0;;
  "--user is-active") echo active; exit 0;;
esac
echo disabled; exit 1
''')
        result = self.doctor(**self.configure_relay())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok systemd herdr-event-watchdog.timer active', result.stdout)
        self.assertIn('ok systemd herdr-events-flush.timer active', result.stdout)

    def test_linux_systemd_timers_missing_are_a_problem(self):
        if platform.system() != 'Linux':
            self.skipTest('systemd user timers are the Linux supervisor')
        self.fake('systemctl', '''case "$1 $2" in
  "--user show-environment") exit 0;;
esac
echo disabled; exit 1
''')
        result = self.doctor('--relay')
        self.assert_problem(result, 'systemd herdr-event-watchdog.timer not enabled')
        self.assert_problem(result, 'systemd herdr-events-flush.timer not enabled')

    def test_stale_queue_remains_a_problem(self):
        env = self.configure_relay()
        queue = self.home / 'custom-events/queue'
        queue.mkdir(parents=True)
        event = queue / 'old.json'
        event.write_text('{}')
        os.utime(event, (time.time() - 1200, time.time() - 1200))
        self.assert_problem(self.doctor(**env, HERDR_EVENTS_HOME=str(queue.parent)), 'queue holds 1 events, 1 older')

    def test_missing_relay_script_remains_a_problem(self):
        (self.bin / 'herdr-event-flush').unlink()
        self.assert_problem(self.doctor('--relay'), 'herdr-event-flush not installed')

    def test_missing_or_wrong_stampede_version_is_a_problem(self):
        self.fake('stampede', 'echo wrong-version\n')
        self.assert_problem(self.doctor(), 'stampede --version does not match VERSION')
        self.fake('stampede', f'echo "{(ROOT / "VERSION").read_text().strip()}"\nexit 1\n')
        self.assert_problem(self.doctor(), 'stampede --version does not match VERSION')
        (self.bin / 'stampede').unlink()
        self.assert_problem(self.doctor(), 'stampede not on PATH')

    def test_the_launchd_label_prefix_is_a_setting(self):
        if platform.system() != 'Darwin':
            self.skipTest('launchd is the macOS timer')
        plist = self.home / 'Library/LaunchAgents/org.example.herdr-events-flush.plist'   # its plist alone turns the relay checks on
        plist.parent.mkdir(parents=True)
        plist.write_text('')
        self.assertIn('ok event relay not installed', self.doctor().stdout)              # unset: the prefix local, as before
        self.assert_problem(self.doctor(HERDR_EVENTS_LAUNCHD='org.example'), 'launchd org.example.herdr-event-watchdog not loaded')
        env = {**self.configure_relay(), 'TEST_LAUNCHD_PREFIX': 'org.example'}
        self.assert_problem(self.doctor(**env), 'launchd local.herdr-event-watchdog not loaded')
        result = self.doctor(**env, HERDR_EVENTS_LAUNCHD='org.example')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok launchd org.example.herdr-events-flush loaded', result.stdout)

    def test_the_extra_check_runs_last_and_its_problems_count(self):
        extra = self.home / 'doctor-extra'
        extra.write_text('#!/bin/bash\necho "ok my watchdog loaded"\necho "warn my updater is old: update it"\n')
        extra.chmod(0o755)
        plain = self.doctor()
        result = self.doctor(HERDR_DOCTOR_EXTRA=str(extra))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), plain.stdout.splitlines() + ['ok my watchdog loaded', 'warn my updater is old: update it'])
        extra.write_text('#!/bin/bash\necho "PROBLEM route mine missing: restore it"\n')
        self.assert_problem(self.doctor(HERDR_DOCTOR_EXTRA=str(extra)), 'route mine missing: restore it')
        extra.write_text('#!/bin/bash\necho "ok half done"\nexit 4\n')                   # a failing one: one warn, no crash
        result = self.doctor(HERDR_DOCTOR_EXTRA=str(extra))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-2:], ['ok half done', 'warn HERDR_DOCTOR_EXTRA exited 4: run it by hand to see why'])
        marker = self.home / 'ran'
        not_run = [str(self.home / 'nowhere'), 'doctor-extra', str(self.home), f'touch {marker}', f'{extra}; touch {marker}']
        extra.chmod(0o644)
        not_run.append(str(extra))                                                   # not executable
        for value in not_run:
            with self.subTest(value=value):
                result = self.doctor(HERDR_DOCTOR_EXTRA=value)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.splitlines()[-1],
                                 'warn HERDR_DOCTOR_EXTRA is not an absolute path to an executable file: fix it or unset it')
                self.assertFalse(marker.exists())
        extra.chmod(0o755)
        config = self.home / '.config/stampede/config'   # the settings file reaches the doctor with no shell profile line
        config.parent.mkdir(parents=True)
        config.write_text(f'HERDR_DOCTOR_EXTRA={extra}\n')
        self.assertIn('ok half done', self.doctor().stdout)

    def short_doctor(self, extra):
        """The same doctor with its extra check's limit 2 s, run with that check, and how long it took."""
        copy = self.home / 'short/herdr-doctor'
        if not copy.exists():
            copy.parent.mkdir()
            copy.write_text((ROOT / 'skills/grokbot-stampede/scripts/herdr-doctor').read_text().replace('EXTRA_SECS=30', 'EXTRA_SECS=2'))
            copy.chmod(0o755)
            shutil.copy(ROOT / 'skills/grokbot-stampede/scripts/herdr-platform', copy.parent / 'herdr-platform')
        began = time.monotonic()
        result = subprocess.run([str(copy)], env={**self.env, 'HERDR_DOCTOR_EXTRA': str(extra)}, capture_output=True, text=True, timeout=15)
        return result, time.monotonic() - began

    def test_an_extra_check_that_hangs_is_ended_with_its_process_group(self):
        pids = self.home / 'pids'
        extra = self.home / 'doctor-extra'
        extra.write_text(f'#!/bin/bash\necho "ok started"\nsleep 60 &\necho $$ $! > {pids}\nwait\n')
        extra.chmod(0o755)
        result, took = self.short_doctor(extra)
        self.assertLess(took, 10)
        self.assertIn('ok started', result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-1], 'warn HERDR_DOCTOR_EXTRA did not finish in 2 s, so it and its process group were ended: run it by hand to see why')
        self.assertEqual(result.stdout.count('HERDR_DOCTOR_EXTRA'), 1)
        for pid in pids.read_text().split():
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pid), 0)

    def test_what_a_hanging_extra_check_said_still_counts(self):
        extra = self.home / 'doctor-extra'
        extra.write_text('#!/bin/bash\necho "PROBLEM my disk is full: clear it"\nexec sleep 60\n')
        extra.chmod(0o755)
        result, _ = self.short_doctor(extra)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-2:], ['PROBLEM my disk is full: clear it',
                         'warn HERDR_DOCTOR_EXTRA did not finish in 2 s, so it and its process group were ended: run it by hand to see why'])

    def test_a_flood_from_a_hanging_extra_check_is_cut_and_still_counted(self):
        extra = self.home / 'doctor-extra'
        extra.write_text('#!/usr/bin/env python3\nimport sys, time\nprint("PROBLEM first: fix it")\n'
                         'sys.stdout.write(("x" * 99 + "\\n") * 52429)\n'   # 5 MiB
                         'print("PROBLEM last: fix it")\nsys.stdout.flush()\ntime.sleep(60)\n')
        extra.chmod(0o755)
        result, took = self.short_doctor(extra)
        self.assertLess(took, 8)
        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[-2:], ['HERDR_DOCTOR_EXTRA output cut at 64 KB: run it by hand to see the rest',
                                      'warn HERDR_DOCTOR_EXTRA did not finish in 2 s, so it and its process group were ended: run it by hand to see why'])
        self.assertLess(len(result.stdout.encode()), 70000)
        self.assertIn('PROBLEM first: fix it', lines)
        self.assertNotIn('PROBLEM last: fix it', lines)      # past the cut, yet counted: exit 1 without the first one
        extra.write_text(extra.read_text().replace('print("PROBLEM first: fix it")\n', ''))
        self.assertEqual(self.short_doctor(extra)[0].returncode, 1)
        extra.write_text(extra.read_text().replace('print("PROBLEM last: fix it")\n', ''))
        self.assertEqual(self.short_doctor(extra)[0].returncode, 0)

    def test_an_extra_check_whose_escaped_child_holds_the_pipe_cannot_hold_the_doctor(self):
        pid = self.home / 'escaped'
        extra = self.home / 'doctor-extra'
        extra.write_text(f'#!/bin/bash\necho "ok started"\npython3 -c "import os, time; os.setsid(); open(\'{pid}\', \'w\').write(str(os.getpid())); time.sleep(30)" &\nwait\n')
        extra.chmod(0o755)
        self.addCleanup(lambda: pid.exists() and subprocess.run(['kill', pid.read_text()], capture_output=True))
        result, took = self.short_doctor(extra)
        self.assertLess(took, 8)
        self.assertEqual(result.stdout.splitlines()[-2:], ['ok started',
                         'warn HERDR_DOCTOR_EXTRA did not finish in 2 s, so it and its process group were ended: run it by hand to see why'])

    def test_an_extra_checks_control_bytes_never_reach_the_output(self):
        extra = self.home / 'doctor-extra'
        extra.write_text("#!/bin/bash\nprintf '\\033[2J\\033[Hok clean\\b!\\r\\n\\033]0;title\\007ok\\ttab\\n'\n")
        extra.chmod(0o755)
        result = self.doctor(HERDR_DOCTOR_EXTRA=str(extra))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-2:], ['ok clean!', 'ok\ttab'])
        self.assertFalse(set(result.stdout) & {'\x1b', '\b', '\r', '\x07'})

    def test_a_copy_outside_a_checkout_needs_only_a_working_version(self):
        copy = self.home / 'skill-copy/scripts/herdr-doctor'  # no VERSION three folders up
        copy.parent.mkdir(parents=True)
        shutil.copy(ROOT / 'skills/grokbot-stampede/scripts/herdr-doctor', copy)
        shutil.copy(ROOT / 'skills/grokbot-stampede/scripts/herdr-platform', copy.parent / 'herdr-platform')
        self.fake('stampede', 'echo 9.9.9\n')
        result = subprocess.run([str(copy)], env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok stampede 9.9.9', result.stdout)

    def test_old_install_warns_until_reinstall_and_checks_the_aliases_too(self):
        skills = self.home / '.codex/skills'
        for name in ('fleet', 'grokbot-stampede'):
            (skills / name).unlink()
        result = self.doctor()
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in ('fleet', 'grokbot-stampede'):
            self.assertIn(f'warn ~/.codex/skills/{name} missing after a pull', result.stdout)
        (skills / 'grokbot-herdr').unlink()
        self.assert_problem(self.doctor(), '~/.codex/skills/grokbot-herdr not linked')

    def test_missing_broken_or_unlinked_skill_is_a_problem(self):
        path = self.home / '.codex/skills/fleet'
        path.unlink()
        self.assert_problem(self.doctor(), '~/.codex/skills/fleet not linked')
        path.symlink_to(self.home / 'missing')
        self.assert_problem(self.doctor(), '~/.codex/skills/fleet not linked')
        path.unlink()
        path.mkdir()
        (path / 'SKILL.md').write_text('a local copy')
        self.assert_problem(self.doctor(), '~/.codex/skills/fleet not linked')

    def test_links_outside_the_managed_plugin_checkout_are_a_problem(self):
        result = self.doctor(TEST_MANAGED=str(ROOT))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok stampede and the skills resolve into the plugin checkout', result.stdout)
        new = self.home / '.config/herdr/plugins/github-installations/stampede-x/2-0/checkout'
        new.mkdir(parents=True)  # Herdr updated the plugin; the links still point at the old checkout
        self.assert_problem(self.doctor(TEST_MANAGED=str(new)),
                            f'~/.local/bin/stampede ~/.claude/skills/stampede ~/.claude/skills/fleet '
                            f'~/.claude/skills/grokbot-stampede ~/.claude/skills/share-plan ~/.claude/skills/herdr-fleet '
                            f'~/.claude/skills/grokbot-herdr ~/.codex/skills/stampede '
                            f'~/.codex/skills/fleet ~/.codex/skills/grokbot-stampede ~/.codex/skills/share-plan '
                            f'~/.codex/skills/herdr-fleet ~/.codex/skills/grokbot-herdr '
                            f'not in the plugin checkout {new}: bash {new}/install.sh relinks')
        self.assertNotIn('plugin checkout', self.doctor().stdout)  # a clone, no managed plugin: no check

    def test_a_missing_trust_root_is_a_warning(self):
        result = self.doctor()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('warn no ~/code (FLEET_TRUST_ROOT): create it or set the key before herdr-trust\n', result.stdout)
        (self.home / 'code').mkdir()
        self.assertIn('ok worktrees under ~/code checked', self.doctor().stdout)

    def test_agent_home_not_installed_is_not_required(self):
        shutil.rmtree(self.home / '.codex')
        self.assertEqual(self.doctor().returncode, 0)

    def test_server_stopped_mismatched_and_low_disk_still_fail(self):
        self.assert_problem(self.doctor(TEST_SERVER_STATE='not running'), 'herdr server not running')
        self.assert_problem(self.doctor(TEST_SERVER_VERSION='0.9.4'), 'herdr client 0.9.5, server 0.9.4')
        self.assert_problem(self.doctor(TEST_DISK_KB='1048576'), '1 GB free')

    def test_a_program_found_off_the_caller_s_path_says_where(self):
        self.assertIn('ok herdr on PATH', self.doctor('--tui').stdout)
        self.assertIn(f'ok herdr (found in {self.bin})', self.doctor('--tui', PATH='/usr/bin:/bin').stdout)

    def rex(self, **state):
        """The environment of a fake Rex CLI, named by REX as outside a Rex pane, whose state is state."""
        fake = self.home / 'fake-rex'
        fake.mkdir(exist_ok=True)
        (fake / 'state.json').write_text(json.dumps(state))
        return {'REX': str(ROOT / 'tests/fake_rex.py'), 'FAKE_REX': str(fake)}

    def test_a_usable_rex_joins_the_backend_line(self):
        result = self.doctor(**self.rex())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'ok rex at {ROOT}/tests/fake_rex.py (from REX in the environment)\n', result.stdout)
        self.assertIn('ok rex 0.1.0-preview.25 (API revision 24)\nok Rex server answers\n', result.stdout)
        self.assertIn('ok backend tui,rex\n', result.stdout)
        alone = self.doctor('--rex', **self.rex())
        self.assertIn('ok backend rex\n', alone.stdout)
        self.assertNotIn('herdr', alone.stdout.split('ok backend')[0].replace(str(ROOT), ''), 'nothing of Herdr (the checkout path aside)')
        self.assertNotIn('rex', self.doctor().stdout.lower().replace('ok backend tui', ''), 'no Rex CLI: Rex is not checked')

    def test_rex_server_names_the_server_checked_and_it_must_run_on_this_computer(self):
        fake = self.rex(servers={'unix:///run/rex/other.sock': 'host:here', 'ssh://box': 'host:box'})
        result = self.doctor('--rex', REX_SERVER='unix:///run/rex/other.sock', **fake)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ok Rex server answers at unix:///run/rex/other.sock\n'
                      'ok Rex server at unix:///run/rex/other.sock runs on this computer\n', result.stdout)
        self.assert_problem(self.doctor('--rex', REX_SERVER='ssh://box', **fake),
                            "Rex server at ssh://box runs on another computer, or this computer's own does not answer")
        self.assert_problem(self.doctor('--rex', REX_SERVER='ssh://gone', **fake),
                            'Rex server at ssh://gone does not answer (this check never starts it)')

    def test_a_rex_gap_is_a_problem_with_rex_and_a_warn_beside_a_usable_backend(self):
        down = self.rex(server=False)
        self.assert_problem(self.doctor('--rex', **down), 'Rex server not running: open the Rex app (this check never starts it)')
        beside = self.doctor(**down)
        self.assertEqual(beside.returncode, 0, beside.stdout)
        self.assertIn('warn Rex server not running', beside.stdout)
        self.assertIn('ok backend tui\n', beside.stdout)
        self.assert_problem(self.doctor('--rex', **self.rex(version=['0.1.0-preview.20', 19])),
                            'Rex 0.1.0-preview.20 (API revision 19) is older than 0.1.0-preview.25 (API revision 24): update Rex')
        self.assert_problem(self.doctor('--rex', REX=str(self.home / 'no-rex')),
                            f'{self.home}/no-rex not found: REX in the environment names no program; set it to the Rex CLI\'s full path, '
                            'or remove it to look on PATH and where Rex installs it; Rex 0.1.0-preview.25 or later')
        self.assertIn('PROBLEM no usable backend', self.doctor(TEST_SERVER_STATE='stopped', **down).stdout)

    def test_rex_says_which_cli_it_used_and_where_it_came_from_with_the_caller_s_path(self):
        fake = {'FAKE_REX': self.rex()['FAKE_REX']}
        cli = ROOT / 'tests/fake_rex.py'
        mine = self.bin / 'rex'   # ~/.local/bin, on the caller's PATH here
        mine.symlink_to(cli)
        self.assertIn(f'ok rex at {mine} (from PATH)\n', self.doctor('--rex', **fake).stdout)
        self.assertIn(f"ok rex at {mine} (from Rex's user install on Linux)\n", self.doctor('--rex', PATH='/usr/bin:/bin', **fake).stdout)
        mine.unlink()
        mac = self.home / MAC_APP
        mac.parent.mkdir(parents=True)
        mac.symlink_to(cli)
        result = self.doctor(**fake)
        self.assertIn(f"ok rex at {mac} (from the Rex app's place on macOS)\nok rex 0.1.0-preview.25", result.stdout)
        self.assertIn('ok backend tui,rex\n', result.stdout, 'found off PATH, Rex is still checked')
        settings = self.home / '.config/stampede/config'
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(f"REX='{cli}'\n")
        self.assertIn(f'ok rex at {cli} (from REX in {settings})\n', self.doctor('--rex', **fake).stdout)

    @unittest.skipIf(any(os.path.exists(p) for p in SYSTEM_REX), 'Rex is installed here for Linux: a lookup finds it')
    def test_no_rex_cli_names_every_place_it_looked_and_the_fix(self):
        self.assert_problem(self.doctor('--rex'), (
            f'no Rex CLI found: not on PATH, nor at {self.home}/{MAC_APP}, {self.home}/.local/bin/rex, /usr/local/bin/rex or '
            f'/usr/bin/rex; install Rex, or set REX in {self.home}/.config/stampede/config to its full path; Rex 0.1.0-preview.25 or later'))

    @unittest.skipUnless(platform.system() == 'Darwin', 'the Rex watcher runs under launchd, on macOS')
    def test_the_rex_watcher_says_whether_it_runs_its_heartbeat_age_each_open_jobs_watch_and_the_fix(self):
        rex = self.rex()
        result = self.doctor('--rex', **rex)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("warn Rex watcher not installed: a bot's Rex job hears nothing", result.stdout)
        plist = self.home / 'Library/LaunchAgents/local.herdr-event-rex.plist'
        plist.parent.mkdir(parents=True)
        plist.write_text('<plist/>\n')
        self.assert_problem(self.doctor('--rex', **rex),
                            f'Rex watcher not running: launchctl load ~/Library/LaunchAgents/local.herdr-event-rex.plist')
        self.assert_problem(self.doctor('--rex', TEST_REX_WATCH='stopped', **rex),
                            'Rex watcher local.herdr-event-rex loaded but not running (no PID; last exit 78): launchctl kickstart -k gui/')
        self.assert_problem(self.doctor('--rex', TEST_REX_WATCH='1', **rex),
                            'Rex watcher local.herdr-event-rex running, but it wrote no heartbeat: launchctl kickstart -k gui/')
        beat = self.home / '.herdr-events/rex/heartbeat'
        beat.parent.mkdir(parents=True)
        beat.write_text(f'{int(time.time()) - 300}\n')
        stale = self.doctor('--rex', TEST_REX_WATCH='1', **rex)
        self.assert_problem(stale, 'Rex watcher local.herdr-event-rex running, but its heartbeat is ')
        self.assertRegex(stale.stdout, r'its heartbeat is 30\ds old: launchctl kickstart -k gui/')  # a slow runner adds a second
        jobs = self.home / '.config/herdr-events/jobs'
        jobs.mkdir(parents=True, exist_ok=True)
        for key in ('rex-00000000000a', 'rex-00000000000b', 'rex-00000000000c', 'rex-00000000000d'):
            (jobs / key).write_text('/a/job\n')
        beat.write_text(f'{int(time.time())}\nrex-00000000000a watched s1\nrex-00000000000b attaching s2\nrex-00000000000c down s3\n')
        result = self.doctor('--rex', TEST_REX_WATCH='1', **rex)
        self.assertRegex(result.stdout, r'ok Rex watcher local.herdr-event-rex running \(heartbeat [0-9]s old\)\n')
        self.assertIn('ok Rex job rex-00000000000a watched\n', result.stdout)
        self.assertIn('ok Rex job rex-00000000000b: its watch is attaching (watched once it has read its panes)', result.stdout)
        self.assertIn('PROBLEM Rex job rex-00000000000c not watched: its rex do ended, and it starts again within 30 s', result.stdout)
        self.assertIn('warn Rex job rex-00000000000d not watched yet: the watcher looks every 5 s', result.stdout)
        self.assertNotEqual(result.returncode, 0, 'a job whose watch is down is a problem')

    def test_on_linux_the_rex_watcher_is_its_systemd_user_service(self):
        rex = self.rex()
        self.fake('uname', 'echo Linux\n')
        self.assertIn('warn Rex watcher: no systemd --user here, so install.sh loads none', self.doctor('--rex', **rex).stdout)
        self.fake('systemctl', '''case "$1 $2" in
  "--user show-environment") exit 0;;
  "--user is-enabled") echo "${TEST_ENABLED:-not-found}";;
  "--user is-active") echo "${TEST_ACTIVE:-inactive}";;
esac
exit 0
''')
        self.assertIn("warn Rex watcher not installed: a bot's Rex job hears nothing", self.doctor('--rex', **rex).stdout)
        self.assert_problem(self.doctor('--rex', TEST_ENABLED='disabled', **rex),
                            'systemd herdr-event-rex is disabled: systemctl --user enable --now herdr-event-rex')
        self.assert_problem(self.doctor('--rex', TEST_ENABLED='enabled', TEST_ACTIVE='failed', **rex),
                            'Rex watcher herdr-event-rex is failed: systemctl --user restart herdr-event-rex, then read its log '
                            '(journalctl --user -u herdr-event-rex)')
        self.assert_problem(self.doctor('--rex', TEST_ENABLED='masked', **rex),
                            'systemd herdr-event-rex is masked: systemctl --user unmask herdr-event-rex, then')
        self.assertIn('warn systemd herdr-event-rex is disabled: it runs now, but not after a restart',
                      self.doctor('--rex', TEST_ENABLED='disabled', TEST_ACTIVE='active', **rex).stdout)
        self.assert_problem(self.doctor('--rex', TEST_ENABLED='masked-runtime', **rex),
                            'systemd herdr-event-rex is masked-runtime: systemctl --user unmask --runtime herdr-event-rex')
        up = dict(TEST_ENABLED='enabled', TEST_ACTIVE='active', **rex)
        self.assert_problem(self.doctor('--rex', **up), 'Rex watcher herdr-event-rex running, but it wrote no heartbeat')
        beat = self.home / '.herdr-events/rex/heartbeat'
        beat.parent.mkdir(parents=True)
        beat.write_text(f'{int(time.time())}\n')
        self.assertRegex(self.doctor('--rex', **up).stdout, r'ok Rex watcher herdr-event-rex running \(heartbeat [0-9]s old\)\n')
        manual = self.doctor('--rex', **rex).stdout   # no unit, but a watcher you run yourself
        self.assertIn('warn Rex watcher runs, but not as its systemd user service', manual)
        self.assertRegex(manual, r'ok Rex watcher herdr-event-rex running \(heartbeat [0-9]s old\)\n')

    def test_help_and_usage_do_not_run_health_checks(self):
        for flag in ('--help', '-h'):
            result = self.doctor(flag)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, 'usage: herdr-doctor [--relay] [--tui|--core|--rex] [-h|--help]\n')
        for args in (('--unknown',), ('relay',), ('--relay', 'extra'), ('--rex', '--core')):
            result = self.doctor(*args)
            self.assertEqual(result.returncode, 2)
            self.assertIn('usage: herdr-doctor', result.stderr)
            self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()
