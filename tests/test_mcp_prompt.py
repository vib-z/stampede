"""stampede presses Esc on Claude's prompt about a new project MCP server as it starts a Claude agent, on the Herdr
TUI, Rex and Herdr Core: only while 'Continue without using this MCP server' is selected, once per start, and on no
other screen. Esc rejects the server whichever choice is selected when it lands. The screens in tests/fixtures/claude-2.1.352 were read live from Claude Code 2.1.352 on 17 Dec 2026."""
import contextlib, io, os, sys, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mixed import MixedCase, PANE  # noqa: E402
from test_native import NativeCase  # noqa: E402
from test_rex import RexCase, CLAUDE_EMPTY_VT  # noqa: E402
from test_core import CoreCase, LEAD  # noqa: E402
from quiet import setUpModule, tearDownModule  # noqa: E402,F401
from stampede import base as base_, cli as cli_, hcapi as hcapi_, native as native_, rex as rex_, tui as tui_  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / 'fixtures/claude-2.1.352'
MCP = (FIXTURES / 'mcp-one-w120.txt').read_text()
SKIPPED = base_.MCP_SKIPPED + '\n'
CODEX_UPDATE = ('  ✨ Update available! 0.170.0 -> 0.171.0\n\n  Release notes: https://github.com/openai/codex/releases/latest\n\n'
                '› 1. Update now (runs `npm install -g @openai/codex`)\n  2. Skip\n  3. Skip until next version\n\n'
                '  Press enter to continue\n')
CODEX_HOOKS = ('  Hooks need review\n\n  This project sets hooks that run commands.\n\n› 1. Trust these hooks\n'
               '  2. Continue without trusting hooks\n\n  Press enter to confirm or esc to cancel\n')
CLAUDE_LOGIN = (' Select login method:\n\n ❯ 1. Claude account with subscription · Pro, Max, Team, or Enterprise\n'
                '   2. Anthropic Console account · API usage billing\n\n enter to confirm · esc to reject\n')
CLAUDE_SWITCH = (' Switch to the account billing@example.com and pay for extra usage?\n\n ❯ Continue without using this MCP server\n'
                 '   No\n\n enter to confirm · esc to reject\n')
OTHERS = {
    'another option selected': (FIXTURES / 'mcp-one-other-selected-w120.txt').read_text(),
    'two servers: a checklist, all ticked': (FIXTURES / 'mcp-many-w120.txt').read_text(),
    'a checklist with the one-server footer': (FIXTURES / 'mcp-many-w120.txt').read_text().replace(
        'space to select · esc to reject all', 'enter to confirm · esc to reject'),
    'folder trust': (FIXTURES / 'trust-w120.txt').read_text(),
    'Codex update available': CODEX_UPDATE,
    'Codex hooks review': CODEX_HOOKS,
    'Claude login': CLAUDE_LOGIN,
    'the safe words under another heading': CLAUDE_SWITCH,
    'the prompt above an empty prompt box': MCP + '\n' + CLAUDE_EMPTY_VT,
    'more after the safe choice': MCP.replace(base_.MCP_SAFE, base_.MCP_SAFE + ' and enable all'),
    'a footer where Enter does not confirm': MCP.replace('enter to confirm · esc to reject', 'space to select · esc to reject all'),
    'no heading': MCP.replace('New MCP server found in this project: shadcn', ''),
    'an empty Claude prompt': CLAUDE_EMPTY_VT,
    'nothing': '',
}


class Screen(unittest.TestCase):
    def test_the_one_server_prompt_with_its_safe_choice_selected_is_matched_at_any_width_and_with_styles(self):
        for name in ('mcp-one-w120.txt', 'mcp-one-w120.ansi', 'mcp-one-w60.txt', 'mcp-one-w40.txt'):
            self.assertTrue(base_.claude_mcp_prompt((FIXTURES / name).read_text()), name)
        self.assertTrue(base_.claude_mcp_prompt(MCP.replace('enter to confirm · esc to reject', 'enter to confirm · esc to\n reject')),
                        'a footer wrapped by a pane under 30 columns')

    def test_no_other_screen_is_matched(self):
        for name, screen in OTHERS.items():
            self.assertFalse(base_.claude_mcp_prompt(screen), name)


class HerdrTui(MixedCase):
    """tui.launch, which new, start and a Core job's --pane hand-off share."""
    def launch(self, kind='claude', screen=MCP, **shape):
        self.add_pane(PANE, screen=screen)
        if shape:
            self.herdr_shape(**shape)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            held = tui_.launch('build-ui', kind, PANE, [])
        keys = self.herdr_state()['panes'][PANE]['agent'].get('keys', [])
        return held, out.getvalue(), keys, [' '.join(c[:2]) for c in self.herdr_calls()]

    def test_the_prompt_gets_one_esc_then_a_wait_for_ready(self):
        held, out, keys, verbs = self.launch()
        self.assertEqual((held, out, keys), (False, SKIPPED, [['esc']]))
        self.assertEqual(verbs, ['agent start', 'agent wait', 'agent read', 'agent send-keys', 'agent wait'])

    def test_a_prompt_herdr_answers_not_ready_for_is_pressed_too(self):
        held, out, keys, verbs = self.launch(start_error={'build-ui': 'agent_not_ready'}, on_start={'build-ui': {'agent_status': 'idle'}})
        self.assertEqual((held, out, keys), (False, SKIPPED, [['esc']]))
        self.assertEqual(verbs, ['agent start', 'agent read', 'agent send-keys', 'agent wait'])

    def test_esc_is_never_pressed_twice(self):
        held, out, keys, _ = self.launch(start_error={'build-ui': 'agent_not_ready'})  # the prompt stays, and blocked
        self.assertEqual((held, keys), (True, [['esc']]))

    def test_no_other_screen_gets_a_key(self):
        for name, screen in OTHERS.items():
            held, out, keys, _ = self.launch(screen=screen, start_error={'build-ui': 'agent_not_ready'})
            self.assertEqual((held, out, keys), (True, '', []), name)
            held, out, keys, _ = self.launch(screen=screen, start_error={})
            self.assertEqual((held, out, keys), (False, '', []), name)

    def test_a_codex_screen_is_never_read(self):
        held, out, keys, verbs = self.launch(kind='codex')
        self.assertEqual((held, keys, verbs), (False, [], ['agent start', 'agent wait']))

    def test_a_screen_herdr_does_not_give_is_no_prompt(self):
        with mock.patch.object(tui_, 'screen_of', side_effect=ValueError('herdr agent read did not answer')):
            held, out, keys, _ = self.launch(start_error={'build-ui': 'agent_not_ready'})
        self.assertEqual((held, keys), (True, []))


class Rex(RexCase):
    """rex.wait_started, which new --rex and start share."""
    def wait(self, screen=MCP, records=({'state': 'idle'},), on_enter=None):
        job, session, worker = self.paned_job('claude', screen, records)
        if on_enter is not None:
            self.rex_shape(on_enter={worker: on_enter})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            started = rex_.wait_started(rex_.Pane(rex_.load(job).get('server'), session, worker), 'claude')
        return started, out.getvalue(), self.rex_state()['blocks'][worker]['keys']

    def test_the_prompt_gets_one_esc_whatever_status_rex_shows_then_the_brief_runs(self):
        for records in ([{'state': 'idle'}], [{'state': 'blocked'}], []):
            started, out, keys = self.wait(records=records, on_enter=[{'records': [{'state': 'working'}], 'screen': ''}])
            self.assertEqual((started, out, keys), ('started', SKIPPED, ['esc']), records)

    def test_esc_is_never_pressed_twice(self):
        for records, then in (([{'state': 'blocked'}], 'blocked'), ([], '')):
            started, out, keys = self.wait(records=records, on_enter=[{}])  # the CLI dropped it: the prompt stays
            self.assertEqual((started, keys), (then, ['esc']), records)

    def test_no_other_screen_gets_a_key(self):
        for name, screen in OTHERS.items():
            started, out, keys = self.wait(screen=screen, records=[{'state': 'blocked'}])
            self.assertEqual((started, out, keys), ('blocked', '', []), name)

    def test_after_the_key_blocked_is_the_answer_only_at_the_timeout(self):
        blocked, working = {'state': 'blocked'}, {'state': 'working'}
        for reads, then in (([blocked, blocked], 'started'), ([{}, blocked], 'started'), ([blocked], 'blocked')):
            later = reads[-1] if then == 'blocked' else working  # the prompt's own blocked, read before or after the key
            with mock.patch.object(rex_, 'status', side_effect=lambda *a, seen=iter(reads): next(seen, later)):
                started, out, keys = self.wait(records=[blocked])
            self.assertEqual((started, out, keys), (then, SKIPPED, ['esc']), reads)

    def test_a_screen_rex_does_not_give_is_no_prompt(self):
        with mock.patch.object(rex_, 'screen', side_effect=rex_.RexError('rex capture did not answer')):
            started, out, keys = self.wait(records=[{'state': 'idle'}])
        self.assertEqual((started, out, keys), ('started', '', []))

    def test_a_working_pane_is_not_read(self):
        started, out, keys = self.wait(records=[{'state': 'working'}])
        self.assertEqual((started, keys, self.rex_calls('capture')), ('started', [], []))


class Core(NativeCase):
    def test_a_native_lead_at_the_prompt_gets_one_esc_then_starts(self):
        self.shape(on_run={LEAD: {'screen': MCP}})
        code, out = self.new()
        self.assertEqual(code, 0, out)
        self.assertIn(SKIPPED + 'STARTED ' + LEAD, out)
        self.assertEqual(self.state()['terminals']['t1']['keys'], [['esc']])

    def test_a_claude_helper_gets_the_check_detached_and_a_codex_helper_none(self):
        self.started()
        with mock.patch.object(native_.base_, 'detach') as detach:
            self.assertEqual(self.start('build-api')[0], 0)
            self.assertEqual(self.start('review-api', kind='codex')[0], 0)
        (argv, log), = [call.args for call in detach.call_args_list]
        self.assertEqual(argv[-3:], ['_mcp-skip', self.job, self.addresses()['build-api']])
        self.assertEqual(log, self.job / 'mcp-skip.log')

    def test_a_claude_helper_adopted_after_a_lost_answer_gets_the_check_too(self):
        self.started()
        self.shape(run_error={'build-api': 'timeout'}, spawn_also=True)
        with mock.patch.object(native_.base_, 'detach') as detach:
            self.assertEqual(self.start('build-api')[0], 0)
        (argv, log), = [call.args for call in detach.call_args_list]
        self.assertEqual(argv[-3:], ['_mcp-skip', self.job, self.addresses()['build-api']])

    def test_a_claude_helper_adopted_by_a_later_next_gets_the_check_too(self):
        self.started()
        self.shape(run_error={'build-api': 'timeout'}, spawn_also=True, lookup_error='timeout')
        with mock.patch.object(native_.base_, 'detach') as detach:
            self.assertEqual(self.start('build-api')[0], 1)  # UNKNOWN: Core answered neither the run nor the look
            self.shape(lookup_error=None, ls_error=None)  # Core answers again
            code, out = self.quiet(native_.next_, self.job)
        self.assertIn('STARTED build-api', out)
        (argv, log), = [call.args for call in detach.call_args_list]
        self.assertEqual(argv[-3:], ['_mcp-skip', self.job, self.addresses()['build-api']])

    def test_the_detached_check_presses_the_prompt_once(self):
        self.started()
        with mock.patch.object(native_.base_, 'detach'):
            self.start('build-api')
        address = self.addresses()['build-api']
        self.terminal(address, screen=MCP)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_.main(['_mcp-skip', str(self.job), address]), 0)
        self.assertEqual((out.getvalue(), self.state()['terminals'][address]['keys']), (SKIPPED, [['esc']]))

    def test_no_other_screen_gets_a_key_and_an_unreadable_one_is_no_prompt(self):
        self.started()
        for name, screen in OTHERS.items():
            self.terminal('t1', screen=screen)
            self.assertFalse(hcapi_.skip_mcp(self.job, 't1'), name)
        self.terminal('t1', screen=MCP)
        self.shape(read_error={'t1': 'unavailable'})
        self.assertFalse(hcapi_.skip_mcp(self.job, 't1'))
        self.assertNotIn('keys', self.state()['terminals']['t1'])


class CoreRelay(CoreCase):
    def test_a_relay_lead_at_the_prompt_gets_one_esc_then_starts(self):
        self.shape(on_run={LEAD: {'screen': MCP}})
        code, out = self.new_core()
        self.assertEqual(code, 0, out)
        self.assertIn(SKIPPED, out)
        lead = next(t for t in self.state()['terminals'].values() if t['name'] == LEAD)
        self.assertEqual(lead['keys'], [['esc']])


if __name__ == '__main__':
    unittest.main()
