"""Antigravity CLI theme switching uses temporary configs, never the real agent directory."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT.parents[2] / '.config/chameleon'


class AgyCLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        for tool in ('sh', 'dirname', 'awk', 'python3'):
            (self.bin / tool).symlink_to(shutil.which(tool))
        (self.bin / 'agy').symlink_to(shutil.which('true'))
        self.agent = self.home / '.gemini/antigravity-cli'
        self.settings = self.agent / 'settings.json'
        self.config = self.home / '.config/chameleon'
        shutil.copytree(CONFIG / 'themes', self.config / 'themes')
        self.env = dict(os.environ, HOME=str(self.home), PATH=str(self.bin),
                        CHAMELEON_ROOT=str(ROOT))

    def apply(self, theme):
        return subprocess.run([str(ROOT / 'chameleon'), '-c', 'agy', theme],
                              env=dict(self.env, CHAMELEON_FOLLOW_APPEARANCE='1'),
                              capture_output=True, text=True, timeout=10)

    def test_switches_theme_and_keeps_other_settings(self):
        self.agent.mkdir(parents=True)
        original = {'agentMode': 'auto', 'notifications': True}
        self.settings.write_text(json.dumps(original))
        for theme, expected in [('miasma', 'solarized dark'),
                                ('solarized-light', 'solarized light'),
                                ('dayfox', 'light'),
                                ('latch', 'light')]:
            with self.subTest(theme=theme):
                result = self.apply(theme)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(self.settings.read_text()),
                                 dict(original, colorScheme=expected))
        self.assertFalse((self.config / 'current').exists())

    def test_creates_new_settings_with_owner_only_permissions(self):
        result = self.apply('miasma')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(self.settings.read_text()),
                         {'colorScheme': 'solarized dark'})

    def test_normalizes_color_scheme_names(self):
        cases = [
            ('dark', 'dark'),
            ('tokyo-night', 'tokyo night'),
            ('tokyo night', 'tokyo night'),
            ('colorblind-friendly-light', 'colorblind-friendly light'),
            ('colorblind-friendly light', 'colorblind-friendly light'),
            ('colorblind-friendly-dark', 'colorblind-friendly dark'),
            ('colorblind-friendly dark', 'colorblind-friendly dark'),
        ]
        for mapped, expected in cases:
            with self.subTest(mapped=mapped):
                (self.config / 'themes/miasma.conf').write_text(f'agy={mapped}\n')
                result = self.apply('miasma')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(self.settings.read_text()),
                                 {'colorScheme': expected})

    def test_terminal_clears_color_scheme_and_stays_noop(self):
        self.assertEqual(self.apply('miasma').returncode, 0)
        (self.config / 'themes/miasma.conf').write_text('agy=terminal\n')
        result = self.apply('miasma')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.settings.read_text()), {})
        before = (self.settings.stat().st_ino, self.settings.stat().st_mtime_ns)
        self.assertEqual(self.apply('miasma').returncode, 0)
        self.assertEqual(before, (self.settings.stat().st_ino,
                                  self.settings.stat().st_mtime_ns))

    def test_repeated_application_writes_nothing(self):
        self.assertEqual(self.apply('miasma').returncode, 0)
        before = (self.settings.stat().st_ino, self.settings.stat().st_mtime_ns)
        self.assertEqual(self.apply('miasma').returncode, 0)
        self.assertEqual(before, (self.settings.stat().st_ino,
                                  self.settings.stat().st_mtime_ns))

    def test_linked_settings_and_permissions_survive(self):
        self.agent.mkdir(parents=True)
        target = self.home / 'linked-settings.json'
        target.write_text('{"colorScheme":"light","notifications":true}\n')
        target.chmod(0o640)
        self.settings.symlink_to('../../linked-settings.json')
        result = self.apply('miasma')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.settings.is_symlink())
        self.assertEqual(target.stat().st_mode & 0o777, 0o640)
        self.assertEqual(json.loads(target.read_text()),
                         {'colorScheme': 'solarized dark', 'notifications': True})

    def test_invalid_settings_are_not_overwritten(self):
        self.agent.mkdir(parents=True)
        for content in ('not json', '[]'):
            with self.subTest(content=content):
                self.settings.write_text(content)
                result = self.apply('miasma')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.settings.read_text(), content)

    def test_missing_or_unknown_mapping_leaves_agent_untouched(self):
        for mapping, expected_code in [('', 10), ('agy=\n', 1), ('agy=miasma\n', 1)]:
            with self.subTest(mapping=mapping):
                (self.config / 'themes/miasma.conf').write_text(mapping)
                result = subprocess.run(
                    [str(ROOT / 'modules/agy'), 'apply', 'miasma'],
                    env=self.env, capture_output=True, text=True)
                self.assertEqual(result.returncode, expected_code, result.stderr)
                self.assertFalse(self.agent.exists())

    def test_updates_existing_config_dir_without_binary_in_path(self):
        (self.bin / 'agy').unlink()
        self.agent.mkdir(parents=True)
        result = self.apply('solarized-light')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.settings.read_text()),
                         {'colorScheme': 'solarized light'})

    def test_uninstalled_agent_is_a_noop(self):
        (self.bin / 'agy').unlink()
        result = self.apply('miasma')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.agent.exists())


if __name__ == '__main__':
    unittest.main()
