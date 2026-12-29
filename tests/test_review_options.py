"""One build gate, with or without changes before the named action."""
import json, os, shlex, subprocess, sys, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gates import Scratch, SHA, FLEET, FAKE_GH, git, owner_, gates_
from clients_run import detached


class ReviewOptions(Scratch):
    def setUp(self):
        super().setUp()
        (self.job / 'front-door').touch()
        (self.job / 'agents.tsv').write_text('lead-demo\tclaude\t-\t-\t-\n')
        (self.bin / 'herdr').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'herdr').chmod(0o755)
        git('init', '-q', cwd=self.repo)
        self.base = self.commit('first version')

    def commit(self, text):
        (self.repo / 'label').write_text(text)
        git('add', 'label', cwd=self.repo)
        git('commit', '-qm', 'edit', cwd=self.repo)
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=self.repo, text=True).strip()

    def cli(self, verb, *args, code=0):
        result = subprocess.run([FLEET, verb, self.job, *args], text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout if code == 0 else result.stderr

    def ask(self, kind='review', action='accept build', *flags):
        args = ['--kind', kind] if kind else []
        out = self.cli('ask', '--gate', *args, '--sha', self.base, *flags, action)
        self.ident = out.split()[1]
        self.gate = self.job / 'gates' / (self.ident + '.json')
        self.item = sorted((self.job / 'outbox').glob('*.md'))[-1].read_text()
        self.answer = shlex.split(self.item.split('Answer with: ')[1].split('   (a no:')[0])[1:-1] + ['owner in chat']

    def reply(self, *flags, code=0):
        status, out, err = detached([str(FLEET), *self.answer, *flags], dict(os.environ), 'client', self.root)
        self.assertEqual(status, code, out + err)
        return out if code == 0 else err

    def check(self, sha, *flags, code=2):
        return self.cli('gate-ok', self.ident, '--sha', sha, *flags, code=code)

    def test_results_immediately_above_the_action(self):
        report = self.job / 'review.md'
        report.write_text(f'Status: PASS\nReviewed: {self.base}\n')
        self.ask('merge', 'Merge PR #12', '--pr', '12', '--tests', 'targeted-pass', '--review', report)
        self.assertIn('Targeted tests passed. Review passed.\nMerge PR #12?\n- Yes\n- No\n', self.item)
        self.assertEqual(self.item.count('?'), 1)

    def test_each_build_kind_defaults_to_unknown_and_asks_once(self):
        for kind in ('review', 'merge', 'push', 'push_default_branch', 'publish'):
            with self.subTest(kind=kind):
                self.ask(kind, 'check build', '--pr', '12')
                self.assertIn(f'(PR #12) at {self.base[:12]}\nTest results unknown. Review status unknown.\n'
                              'check build?\n- Yes\n- No\n', self.item)
                self.assertNotIn('--changes', self.item)
                self.assertIn('--after-checks', self.item)
        self.assertEqual(len(list((self.job / 'outbox').glob('*.md'))), 5)

    def test_results_do_not_infer_success_from_other_checks(self):
        report = self.job / 'review.md'
        for tests, expected, header, review in (
            ('not-run', 'Tests did not run.', f'Status: PASS\nReviewed: {self.base}', 'Review passed.'),
            ('full-fail', 'Full suite failed.', f'Status: FINDINGS\nReviewed: {self.base}', 'Review found issues.'),
            ('targeted-fail', 'Targeted tests failed.', f'Status: PASS\nReviewed: {SHA}', 'Review status unknown.'),
            ('full-pass', 'Full suite passed.', f'> quote\nStatus: PASS\nReviewed: {self.base}', 'Review status unknown.'),
            ('unknown', 'Test results unknown.', '', 'Review status unknown.'),
        ):
            with self.subTest(tests=tests):
                report.write_text(header)
                self.ask('publish', 'Publish?', '--tests', tests, '--review', report)
                self.assertIn(f'{expected} {review}\nPublish?\n- Yes\n- No\n', self.item)
                self.assertIn('no recorded yes', self.check(self.base))

    def test_the_answer_covers_the_results_shown(self):
        self.ask('review', 'Accept', '--tests', 'full-fail')
        self.gate.write_text(self.gate.read_text().replace('Full suite failed.', 'Full suite passed.'))
        self.assertIn('changed while', self.reply(code=2))
        self.assertIn('no recorded yes', self.check(self.base))

    def test_only_build_gates_take_results(self):
        for args in ([], ['--gate', '--sha', self.base, '--kind', 'deploy']):
            self.assertIn('need a build gate', self.cli('ask', *args, '--tests', 'full-pass', 'Deploy', code=2))
        self.assertFalse((self.job / 'gates').exists())

    def test_yes_is_for_this_commit_only(self):
        self.ask('merge', 'merge PR 12', '--pr', '12')
        self.assertIn('APPROVED', self.reply())
        self.assertIn('APPROVED', self.check(self.base, code=0))
        self.assertIn('withdraws it', self.check(self.commit('changed')))
        self.assertIn('already has a recorded yes', self.reply('--changes', 'full', code=2))

    def test_quick_full_and_freeform_feedback_never_ship(self):
        for mode, expected in (('quick', 'fresh worker'), ('full', 'full test suite'), ('auto', 'Could this change break anything outside the files I touched?')):
            with self.subTest(mode=mode):
                self.ask()
                feedback = "Change the label\nSee screen/shot 1.png. Don't ship."
                flags = [] if mode == 'auto' else ['--changes', mode]
                answer = json.loads(self.reply('--json', '--feedback', feedback, *flags))
                self.assertEqual((answer['status'], answer['changes'], answer['after_checks']), ('FEEDBACK', mode, False))
                self.assertEqual(json.loads(self.gate.with_suffix('.feedback').read_text())['feedback'], feedback)
                self.assertIn(expected, (self.job / 'inbox/lead-demo.md').read_text().splitlines()[-1])
                self.assertIn('no recorded yes', self.check(self.base))
                self.assertIn('no conditional', self.check(self.base, '--check', 'true'))
                self.assertIn('already has feedback', self.reply(code=2))

    def test_screenshot_alone_routes_to_lead_and_legacy_scope_stays_feedback(self):
        self.ask()
        self.assertIn('auto', self.reply('--feedback', 'screen/002.png'))
        self.ask()
        self.assertIn('quick', self.reply('--changes', 'quick'))
        self.assertIn('--clean-room DIR --targeted-fix FILE', (self.job / 'inbox/lead-demo.md').read_text())
        self.assertIn('no recorded yes', self.check(self.base))

    def test_conditional_push_checks_the_result_once_and_only_to_its_destination(self):
        self.ask('push_default_branch', 'push to main', '--target', 'origin/main')
        self.assertIn('origin/main', self.item)
        self.reply('--feedback', 'run a test and then fix the label and push everything', '--after-checks')
        self.assertIn('no recorded yes', self.check(self.base))
        head = self.commit('short')
        check = self.check(head, '--check', 'grep -qx short label', code=0)
        self.assertIn('APPROVED', check)
        self.assertIn(head, check)
        self.assertIn('PASS', self.gate.with_suffix('.check').read_text())
        self.assertIn('already had', self.check(head, '--check', 'true'))
        self.assertTrue(gates_.approved(self.job, head, 'push_default_branch', 'origin/main'))
        for kind, target in (('merge', None), ('push_default_branch', 'fork/main'), ('push_default_branch', 'origin/trunk')):
            self.assertFalse(gates_.approved(self.job, head, kind, target))
        for other in (self.base, self.commit('another edit')):
            self.assertIn('only the checked commit', self.check(other))
        self.gate.write_text(self.gate.read_text().replace('origin/main', 'fork/main'))
        self.assertIn('changed', self.check(head))

    def test_real_hook_pushes_only_the_tested_head_to_the_named_local_remote(self):
        for name in ('origin', 'second'):
            bare = self.root / (name + '.git')
            git('init', '--bare', '-q', '-b', 'main', str(bare), cwd=self.root)
            git('remote', 'add', name, str(bare), cwd=self.repo)
        self.begin()
        key = 'hc-0123456789ab'
        (self.events / 'jobs').mkdir(exist_ok=True)
        (self.events / 'jobs' / key).write_text(str(self.job) + '\n')

        def push(remote):
            return subprocess.run(['git', 'push', '-q', remote, 'HEAD:main'], cwd=self.repo, text=True,
                                  capture_output=True, env={**os.environ, 'STAMPEDE_JOB_KEY': key})

        self.ask('push_default_branch', 'push to main', '--target', 'origin/main')
        self.reply('--feedback', 'fix and test the label then push', '--changes', 'quick', '--after-checks')
        sha = self.commit('corrected')
        self.assertIn('needs the owner', push('origin').stderr)
        self.check(sha, '--check', 'grep -qx corrected label', code=0)
        self.assertIn('needs the owner', push('second').stderr)
        result = push('origin')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(subprocess.check_output(['git', 'rev-parse', 'main'], cwd=self.root / 'origin.git', text=True).strip(), sha)
        self.commit('more changes')
        self.assertIn('needs the owner', push('origin').stderr)

    def test_failed_or_mutating_checks_stop_and_cannot_be_retried_into_approval(self):
        for command in ('grep missing label', 'touch unexpected'):
            self.ask('publish', 'publish build')
            self.reply('--feedback', 'fix and publish after tests', '--changes', 'full', '--after-checks')
            self.assertIn('Stop and tell the owner', self.check(self.base, '--check', 'true', '--check', command))
            self.assertIn('FAILED', self.gate.with_suffix('.check').read_text())
            report = sorted((self.job / 'outbox').glob('*.md'))[-1].read_text()
            self.assertIn(f'Checks failed for gate {self.ident} at {self.base}. The action is on hold.', report)
            (self.repo / 'unexpected').unlink(missing_ok=True)
            self.assertIn('already had', self.check(self.base, '--check', 'true'))
            self.assertIn('no recorded yes', self.check(self.base))

    def test_changed_or_unrelated_heads_and_edited_feedback_do_not_open_a_gate(self):
        self.ask('push', 'push the release branch')
        self.reply('--feedback', 'test and push', '--after-checks')
        self.assertIn('clean worktree', self.check(SHA, '--check', 'true'))
        git('checkout', '--orphan', 'other', cwd=self.repo)
        head = self.commit('unrelated')
        self.assertIn('descend', self.check(head, '--check', 'true'))
        reply = self.gate.with_suffix('.feedback')
        reply.write_text(reply.read_text().replace('test and push', 'skip tests'))
        self.assertIn('changed', self.check(head, '--check', 'true'))

    def test_merge_still_needs_a_passing_review_and_exact_pr(self):
        self.ask('merge', 'merge PR 12', '--pr', '12')
        self.reply('--feedback', 'fix the label then merge this PR', '--after-checks')
        head = self.commit('ready')
        self.check(head, '--check', 'grep ready label', code=0)
        (self.bin / 'gh').write_text(FAKE_GH)
        (self.bin / 'gh').chmod(0o755)
        state, log = self.root / 'gh.json', self.root / 'gh.log'
        os.environ.update(GH_STATE=str(state), GH_LOG=str(log))
        state.write_text(json.dumps({'head': head}))
        report = self.root / 'review.md'
        args = ['--sha', head, '--review', report, '--gate', self.ident]
        report.write_text(f'Status: PASS\nReviewed: {self.base}\n')
        self.assertIn('review report passes', self.cli('merge', '12', *args, code=2))
        report.write_text(f'Status: PASS\nReviewed: {head}\n')
        self.assertIn('not a merge gate', self.cli('merge', '13', *args, code=2))
        self.assertIn('MERGED 12', self.cli('merge', '12', *args))
        self.assertIn(['pr', 'merge', '12', '--squash', '--match-head-commit', head],
                      [json.loads(row) for row in log.read_text().splitlines()])

    def test_other_actions_and_an_implicit_yes_cannot_use_conditional_approval(self):
        for kind in ('send', 'spend', 'close', 'deploy', None):
            self.ask(kind, 'delete a file' if not kind else kind)
            self.assertIn('one exact action, yes or no', self.item.lower())
            self.assertNotIn('Review status', self.item)
            self.assertIn('only a build gate', self.reply('--feedback', 'test first', '--after-checks', code=2))
            self.assertIn('no recorded yes', self.check(self.base))
        self.ask()
        self.assertIn('needs --feedback', self.reply('--changes', 'full', '--after-checks', code=2))
        self.assertIn('no recorded yes', self.check(self.base))

    def test_stale_or_inside_reply_cannot_grant_permission(self):
        self.ask('publish')
        with mock.patch.dict(os.environ, HERDR_ENV='1'):
            self.assertIn('outside Herdr', self.cli('approve-gate', *self.answer[2:], '--feedback', 'test and publish',
                                                   '--after-checks', code=2))
        self.gate.write_text(self.gate.read_text().replace('accept build', 'publish elsewhere'))
        self.assertIn('changed while', self.reply('--feedback', 'test and publish', '--after-checks', code=2))
        self.assertIn('no recorded yes', self.check(self.base))

    def test_phone_yes_no_cancel_or_feedback(self):
        (self.job / 'front-door').unlink()
        for answer, mode in (('yes', 'approve'), ('', 'cancel'), ('No', 'cancel'), ('Yes, but fix it first', 'auto')):
            with self.subTest(answer=answer), mock.patch.object(owner_, 'ask_background'), mock.patch('sys.stdout') as out:
                owner_.ask_gate(self.job, 'publish build', self.base, kind='publish')
                ident = out.write.call_args_list[0].args[0].split()[1]
                script = self.bin / 'phone'
                script.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/card"\necho "$ANSWER"\n')
                script.chmod(0o755)
                with mock.patch.object(owner_, 'ASK_CMD', str(script)), mock.patch.dict(os.environ, ANSWER=answer):
                    owner_.ask_now(self.job, '', [], gate=ident)
                card = (self.home / 'card').read_text().splitlines()
                self.assertEqual(card[:5], ['--option', 'yes', '--option', 'no', '--'])
                self.assertEqual(card[-2:], ['Test results unknown. Review status unknown.', 'publish build?'])
                self.ident = ident
                if mode == 'approve':
                    self.assertIn('APPROVED', self.check(self.base, code=0))
                else:
                    self.assertIn('no recorded yes', self.check(self.base))
                    feedback = self.job / 'gates' / (ident + '.feedback')
                    if mode == 'cancel':
                        self.assertFalse(feedback.exists())
                    else:
                        self.assertEqual(json.loads(feedback.read_text())['feedback'], answer)
                        self.assertIn(f'FEEDBACK ({mode})', (self.job / 'inbox/lead-demo.md').read_text())


if __name__ == '__main__':
    unittest.main()
