"""grokbot-herdr's herdr-send against a fake herdr: when it may send ctrl+c, and when it refuses (stdlib)."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/grokbot-herdr/scripts/herdr-send'

# Logs every call; status and screen come from FAKE_STATUS and FAKE_SCREEN. With FAKE_DROP_ENTER set, the prompt
# loses its Enter as Claude does before it has drawn its screen: the screen turns to FAKE_SCREEN_AFTER and only an
# Enter key starts the agent.
FAKE_HERDR = '''#!/bin/bash
echo "$*" >> "$FAKE_DIR/calls"
st="$FAKE_STATUS"; [ -f "$FAKE_DIR/entered" ] && st=working
case "$1 $2" in
  "agent get") [ -n "$st" ] || exit 1
    echo "{\\"result\\":{\\"agent\\":{\\"agent_status\\":\\"$st\\",\\"focused\\":${FAKE_FOCUSED:-false}${FAKE_AGENT:+,\\"agent\\":\\"$FAKE_AGENT\\"}}}}";;
  "agent read") if [ -f "$FAKE_DIR/prompted" ]; then printf '%s\\n' "$FAKE_SCREEN_AFTER"; else printf '%s\\n' "$FAKE_SCREEN"; fi;;
  "agent prompt") if [ -n "$FAKE_DROP_ENTER" ]; then touch "$FAKE_DIR/prompted"; echo '{"error":{"code":"timeout"}}'
    else echo '{"result":{"type":"agent_prompted"}}'; fi;;
  "agent send-keys") [ "$4" = enter ] && [ -f "$FAKE_DIR/prompted" ] && touch "$FAKE_DIR/entered";;
  "agent wait") [ -n "$FAKE_EXITS" ] && { echo '{"error":{"code":"agent_not_running"}}'; exit 1; }
    [ "$st" = working ] && echo '{"result":{"agent":{"agent_status":"working"}}}' || echo '{"error":{"code":"timeout"}}';;
esac
'''


class HerdrSend(unittest.TestCase):
    def send(self, status, screen='', text='do it', after=None, exits=False, focused=False, agent='', past_focus=False):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'bin').mkdir()
            herdr = d / 'bin/herdr'
            herdr.write_text(FAKE_HERDR)
            herdr.chmod(0o755)
            env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}", FAKE_DIR=str(d),
                       FAKE_STATUS=status, FAKE_SCREEN=screen, FAKE_EXITS='1' if exits else '',
                       FAKE_FOCUSED='true' if focused else 'false', FAKE_AGENT=agent,
                       HERDR_SEND_PAST_FOCUS='1' if past_focus else '')
            if after is not None:
                env.update(FAKE_DROP_ENTER='1', FAKE_SCREEN_AFTER=after)
            r = subprocess.run(['bash', str(SCRIPT), 'build-a', text], env=env,
                               capture_output=True, text=True, timeout=30)
            calls = (d / 'calls').read_text() if (d / 'calls').exists() else ''
        self.code = r.returncode
        return r.stdout.strip(), calls

    def test_empty_codex_prompt_gets_no_ctrl_c(self):
        out, calls = self.send('idle', '› Ask Codex to do anything\n\n  ? for shortcuts')
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertNotIn('ctrl+c', calls)

    def test_codex_167_footer_reads_as_empty_and_its_draft_as_typed(self):  # Codex 0.167.1, live 11 Nov 2026
        out, calls = self.send('idle', '› Improve documentation in @filename\n\n  GPT model · ~/code\n'  # a placeholder no
                                       '  ← for agents · ? for shortcuts            ⚠ 2 warnings · f2 to view')  # other marker knows
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertNotIn('ctrl+c', calls)
        out, calls = self.send('idle', '› my half-written draft\n\n  GPT model · ~/code\n            ⚠ 2 warnings · f2 to view')
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'))

    def test_codex_170_narrow_footer_reads_as_empty_and_its_draft_as_typed(self):  # live, 24 columns, 20 Nov 2026
        fixtures = Path(__file__).resolve().parent / 'fixtures/codex-0.170'
        for name in ('empty-w24.txt', 'empty-w24-warnings.txt'):  # placeholder cut to 'Ask Codex to do anyth'
            out, calls = self.send('idle', (fixtures / name).read_text())
            self.assertEqual(out, 'SUBMITTED build-a', name)
            self.assertNotIn('ctrl+c', calls, name)
        out, calls = self.send('idle', (fixtures / 'draft-w24-warnings.txt').read_text())
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'))
        for name in ('draft-w24-ends-in-footer.txt', 'draft-w24-tall-ends-in-footer.txt',  # review R2: a quoted footer
                     'draft-w24-scrolled-ends-in-footer.txt', 'draft-w24-first-line-blank.txt'):
            screen = '\n'.join((fixtures / name).read_text().splitlines()[-8:])  # herdr-send reads 8 lines
            out, calls = self.send('idle', screen)
            self.assertEqual(out, 'SUBMITTED build-a', name)
            self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'), name)
        out, calls = self.send('idle', '• ↑\n\n» Ask Codex to do anyth\n\n  GPT-6-Astra ultra · ~…\n  ← for agents')
        self.assertEqual(out, 'SUBMITTED build-a')    # review R3: an arrow in a reply above the prompt is no scroll arrow
        self.assertNotIn('ctrl+c', calls)
        quoted = '» line one             ↑\n  > quoted text\n  continuation\n  ← for agents'  # review R4
        out, calls = self.send('idle', quoted)
        self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'))

    def test_a_kind_with_no_markers_never_gets_ctrl_c(self):  # ctrl+c on its empty prompt could quit it
        for screen in ('> some draft of the owner', 'hermes ready\n  ✦ type a message'):
            out, calls = self.send('idle', screen, agent='hermes')
            self.assertEqual(out, 'SUBMITTED build-a')
            self.assertNotIn('ctrl+c', calls)
        for agent in ('codex', 'claude', ''):  # a kind it knows, or a Herdr that names none: a draft is cleared as before
            out, calls = self.send('idle', '› my half-written draft', agent=agent)
            self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'), agent)

    def test_bare_claude_prompt_gets_no_ctrl_c(self):
        out, calls = self.send('done', '──────\n❯ \n──────')
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertNotIn('ctrl+c', calls)

    def test_claude_no_break_space_prompt_gets_no_ctrl_c(self):  # Claude Code 2.1.331 draws '❯' and a no-break space
        out, calls = self.send('idle', '──────\n❯\xa0\n──────')
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertNotIn('ctrl+c', calls)

    def test_leftover_input_is_cleared_first(self):
        out, calls = self.send('idle', '› leftover junk\n\n  GPT model · ~/code')
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'))

    def test_blocked_or_missing_agent_gets_nothing(self):
        for status in ('blocked', ''):
            out, calls = self.send(status, 'Update available')
            self.assertTrue(out.startswith('FAILED build-a'), out)
            self.assertNotIn('send-keys', calls)
            self.assertNotIn('prompt', calls)

    def test_focused_pane_with_a_draft_gets_no_keys_and_no_prompt(self):
        out, calls = self.send('idle', '› my half-written draft\n\n  GPT model', focused=True)
        self.assertEqual((out, self.code), ('FAILED build-a focused: the owner is in that pane; retry later', 1))
        self.assertNotIn('send-keys', calls)
        self.assertNotIn('prompt', calls)

    # fleet-job's switch for the lead's own inbox and brief pointer (the owner's call, 17 Dec 2026): past the focus rule.
    def test_the_leads_own_inbox_goes_into_a_focused_pane_with_an_empty_prompt(self):
        for agent, screen in (('codex', '› Ask Codex to do anything\n\n  ? for shortcuts'), ('claude', '❯\u00a0\n  ? for shortcuts'),
                              ('hermes', 'hermes ready\n  ✦ type a message')):
            out, calls = self.send('idle', screen, focused=True, agent=agent, past_focus=True)
            self.assertEqual((out, self.code), ('SUBMITTED build-a', 0), agent)
            self.assertNotIn('send-keys', calls, agent)

    def test_the_leads_own_inbox_never_clears_a_draft_in_a_focused_pane(self):
        for agent in ('codex', 'claude', ''):
            out, calls = self.send('idle', '› my half-written draft\n\n  GPT model', focused=True, agent=agent, past_focus=True)
            self.assertEqual((out, self.code),
                             ('FAILED build-a (a draft is in its prompt, and the owner is in that pane; retry later)', 1), agent)
            self.assertNotIn('send-keys', calls, agent)
            self.assertNotIn('prompt', calls, agent)

    def test_past_the_focus_rule_a_dialog_still_gets_nothing_and_an_unfocused_pane_is_as_before(self):
        out, calls = self.send('blocked', 'Update available', focused=True, past_focus=True)
        self.assertTrue(out.startswith('FAILED build-a (blocked'), out)
        self.assertNotIn('prompt', calls)
        out, calls = self.send('idle', '› leftover junk\n\n  GPT model · ~/code', past_focus=True)
        self.assertEqual(out, 'SUBMITTED build-a')
        self.assertLess(calls.index('agent send-keys build-a ctrl+c'), calls.index('agent prompt build-a'))

    # Claude draws its box as ❯ plus a no-break space.
    def test_dropped_enter_is_pressed_once(self):
        out, calls = self.send('idle', '──\n❯ \n──', after='──\n❯\u00a0do it\n──')
        self.assertTrue(out.startswith('SUBMITTED build-a (pressed Enter again'), out)
        self.assertEqual(calls.count('agent send-keys build-a enter'), 1)
        self.assertNotIn('ctrl+c', calls)

    def test_other_text_in_the_box_gets_no_enter(self):
        out, calls = self.send('idle', '──\n❯ \n──', after='❯\u00a0do it\n──\n❯\u00a0someone else typing\n──')
        self.assertTrue(out.startswith('FAILED build-a'), out)
        self.assertNotIn('enter', calls)

    def test_slash_command_gets_no_enter(self):
        out, calls = self.send('idle', '──\n❯ \n──', text='/exit', after='──\n❯\u00a0/exit\n──')
        self.assertTrue(out.startswith('FAILED build-a'), out)
        self.assertNotIn('enter', calls)

    def test_quit_that_ends_the_agent_is_submitted(self):
        out, calls = self.send('idle', 'Ask Codex to do anything', text='/quit', after='', exits=True)
        self.assertEqual(out, 'SUBMITTED build-a (the agent exited)')
        self.assertNotIn('ctrl+c', calls)


if __name__ == '__main__':
    unittest.main()
