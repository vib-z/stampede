"""One build gate, with or without changes before the named action."""
import subprocess, unittest
from test_gates import Scratch, SHA, FLEET


class ReviewOptions(Scratch):
    def test_one_card_shows_the_action_and_all_three_choices(self):
        (self.job / 'front-door').touch()
        asked = subprocess.run([str(FLEET), 'ask', self.job, '--gate', '--kind', 'merge', '--sha', SHA,
                                '--pr', '12', 'merge PR 12'], text=True, capture_output=True)
        self.assertEqual(asked.returncode, 0, asked.stderr)
        item, = (self.job / 'outbox').glob('*.md')
        text = item.read_text()
        self.assertIn('merge PR 12 (PR #12) at aaaaaaaaaaaa', text)
        self.assertIn('How does it look?\n- Looks good, ship it\n- A few quick fixes (light testing)\n- Bigger changes (full testing)', text)
        self.assertIn('approve-gate', text)


if __name__ == '__main__':
    unittest.main()
