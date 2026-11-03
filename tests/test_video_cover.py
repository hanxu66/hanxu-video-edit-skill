import tempfile
import unittest
from pathlib import Path
import json
import os
import subprocess
import sys

try:
    from PIL import Image
except ImportError:
    Image = None
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_video_cover import inspect_cover


@unittest.skipIf(Image is None, 'Pillow is required for cover pixel checks')
class CoverFileCheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def check(self, picture, suffix='.png', width=12, height=10, **save_options):
        path = self.folder / ('cover' + suffix)
        picture.save(path, **save_options)
        return inspect_cover(path, width, height)

    def test_opaque_jpeg(self):
        report = self.check(Image.new('RGB', (12, 10), 'black'), '.jpg')
        self.assertEqual(report['flags'], [])
        self.assertEqual(report['nonopaquePixels'], 0)

    def test_opaque_rgba_is_allowed(self):
        report = self.check(Image.new('RGBA', (12, 10), (0, 0, 0, 255)))
        self.assertEqual(report['flags'], [])

    def test_black_rgb_values_do_not_hide_transparency(self):
        report = self.check(Image.new('RGBA', (12, 10), (0, 0, 0, 0)))
        self.assertEqual(report['nonopaquePixels'], 120)
        self.assertEqual(report['flags'], ['nonopaque_pixels'])

    def test_one_partly_transparent_pixel_fails(self):
        picture = Image.new('RGBA', (12, 10), (0, 0, 0, 255))
        picture.putpixel((7, 4), (0, 0, 0, 254))
        report = self.check(picture)
        self.assertEqual(report['nonopaquePixels'], 1)
        self.assertEqual(report['partlyTransparentPixels'], 1)

    def test_palette_transparency_is_detected(self):
        report = self.check(Image.new('P', (12, 10), 0), transparency=0)
        self.assertEqual(report['nonopaquePixels'], 120)

    def test_dimensions_are_independent_of_opacity(self):
        report = self.check(Image.new('RGB', (12, 10), 'black'), width=10, height=12)
        self.assertEqual(report['flags'], ['dimensions_mismatch'])
        self.assertEqual(report['nonopaquePixels'], 0)

    def test_cli_chinese_path_and_ascii_console(self):
        path = self.folder / '封面.png'
        Image.new('RGBA', (12, 10), (0, 0, 0, 0)).save(path)
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'ascii'
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'scripts' / 'check_video_cover.py'),
                                 '--cover', str(path), '--width', '12', '--height', '10'],
                                env=env, capture_output=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        report = json.loads(result.stdout.decode('ascii'))
        self.assertEqual(report['path'], str(path.resolve()))
        self.assertEqual(report['nonopaquePixels'], 120)

    def test_missing_file_is_not_a_pass(self):
        path = self.folder / '不存在.jpg'
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'scripts' / 'check_video_cover.py'),
                                 '--cover', str(path), '--width', '12', '--height', '10'],
                                capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['status'], 'input_error')


if __name__ == '__main__':
    unittest.main()
