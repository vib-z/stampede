"""From a browser's selected frames to a job a visual agent can inspect."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/herdr-fleet/scripts'))
from stampede import job


def recording():
    return 'stampede screen brief v1\n' + json.dumps({
        'expected': 'Keep the draft after closing the note.',
        'frames': [{'ms': 1250, 'width': 1, 'height': 1, 'rgb': '/wAA'},
                   {'ms': 3050, 'width': 1, 'height': 1, 'rgb': 'AAD/'}]})


class ScreenTest(unittest.TestCase):
    def test_selected_frames_reach_the_job(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'job'
            job.make_job(Path(temp), folder, recording(), '', False, 'demo')
            ask = (folder / 'ask.md').read_text()
            self.assertIn('Keep the draft after closing the note.', ask)
            self.assertNotIn('/wAA', ask)
            for name, time in [('frame-01.png', '00:01.250'), ('frame-02.png', '00:03.050')]:
                self.assertIn(name, ask)
                self.assertIn(time, ask)
                self.assertTrue((folder / 'screen' / name).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
