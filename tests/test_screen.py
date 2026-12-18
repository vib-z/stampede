"""From a browser's selected frames to a job a visual agent can inspect."""
import base64
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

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

    def test_rgb_rows_and_private_folder(self):
        raw = bytes(range(12))
        frame = dict(ms=0, width=2, height=2, rgb=base64.b64encode(raw).decode())
        frames = [dict(frame, ms=t) for t in (0, 1, 60001, 120000)]
        ask = 'stampede screen brief v1\n' + json.dumps(dict(expected='x' * 500, frames=frames))
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'job'
            job.make_job(Path(temp), folder, ask, '', False, 'demo')
            evidence = folder / 'screen'
            self.assertEqual(evidence.stat().st_mode & 0o077, 0)
            self.assertEqual(len(list(evidence.iterdir())), 4)
            text = (folder / 'ask.md').read_text()
            for i, stamp in enumerate(['00:00.000', '00:00.001', '01:00.001', '02:00.000'], 1):
                self.assertIn(f'{stamp} screen/frame-{i:02d}.png', text)
            png = (evidence / 'frame-01.png').read_bytes()[8:]
            chunks = {}
            for kind in (b'IHDR', b'IDAT', b'IEND'):
                size, tag = struct.unpack('>I4s', png[:8])
                self.assertEqual(tag, kind)
                chunks[tag] = png[8:8 + size]
                crc, = struct.unpack('>I', png[8 + size:12 + size])
                self.assertEqual(crc, zlib.crc32(tag + chunks[tag]))
                png = png[12 + size:]
            self.assertEqual(png, b'')
            self.assertEqual(struct.unpack('>IIBBBBB', chunks[b'IHDR']), (2, 2, 8, 2, 0, 0, 0))
            self.assertEqual(zlib.decompress(chunks[b'IDAT']), b'\0' + raw[:6] + b'\0' + raw[6:])

    def test_ordinary_asks(self):
        for ask in ['  keep\nspaces  \n', 'Explain\n' + recording(), recording().split('\n')[1],
                    'stampede screen brief v1 is a file format']:
            with tempfile.TemporaryDirectory() as temp:
                folder = Path(temp) / 'job'
                lead = job.make_job(Path(temp), folder, ask, 'bot', True, 'demo', front=True)
                self.assertEqual(lead, 'lead-demo')
                self.assertEqual((folder / 'ask.md').read_text(), ask)
                self.assertFalse((folder / 'screen').exists())
                for name in ('owner', 'review', 'front-door'):
                    self.assertTrue((folder / name).is_file())

    def refused(self, ask):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError) as caught:
                job.make_job(Path(temp), Path(temp) / 'job', ask, '', False, 'demo')
            self.assertEqual(list(Path(temp).iterdir()), [])
            for secret in ('private', '/wAA', 'Keep the draft'):
                self.assertNotIn(secret, str(caught.exception))

    def test_malformed_files(self):
        header, body = recording().split('\n')
        for ask in (header, recording().replace('v1', 'v2'), header + '\nprivate',
                    recording() + '{}', header + '\n[]', header + '\n' + '[' * 2000,
                    recording().replace('{"expected"', '{"expected":"private","expected"'),
                    recording().replace('"ms":', '"ms":0,"ms":'),
                    recording().replace('1250', '9' * 10000)):
            self.refused(ask)
        # Below the character limit, above the UTF-8 byte limit.
        self.refused(recording().replace('Keep', 'ééép').ljust(17 * 1024 * 1024 - 1))

    def test_invalid_fields(self):
        header, body = recording().split('\n')
        data = json.loads(body)
        first, second = data['frames']

        def reject(**changes):
            self.refused(header + '\n' + json.dumps(dict(data, **changes)))

        reject(path='../private')
        for value in (None, '', '  ', 1, 'x' * 501, 'a\nb', 'a\tb', 'a\0b', 'a\x7fb',
                      'a\x85b', 'a\u2028b', 'a\u2029b', 'a\u202eb', '\ud800'):
            reject(expected=value)
        for frames in (None, {}, [], [None], [dict(first, ms=i) for i in range(5)],
                       [second, first], [first, first], [dict(ms=1)], [dict(first, path='../private')]):
            reject(frames=frames)
        for field, values in [('ms', [-1, 120001, True, 1.0, '1']),
                              ('width', [0, 1025, True, 1.0]), ('height', [-1, 1025, False, '1']),
                              ('rgb', [None, '', '/wA=', '/wAA/wAA', '!!!!', '_wAA', 'éAAA', 'AA A'])]:
            for value in values:
                with self.subTest(field=field, value=value):
                    reject(frames=[dict(second, **{field: value})])
        reject(frames=[first, dict(second, rgb='!!!!')])
