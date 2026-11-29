"""Hardware-free checks; never require captures or a real secrets.yaml."""
from pathlib import Path
import re
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
class Loader(yaml.SafeLoader):
    pass
for tag in ('!lambda', '!secret', '!include'):
    Loader.add_constructor(tag, lambda loader, node: loader.construct_scalar(node))

def package():
    return yaml.load((ROOT / 'packages/envirovent-mev300.yaml').read_text(), Loader=Loader)

class PublicTests(unittest.TestCase):
    def test_sanitized_package_and_secret_boundary(self):
        path = ROOT / 'packages/envirovent-mev300.yaml'
        self.assertTrue(path.exists(), 'public package must exist')
        text = path.read_text()
        self.assertEqual(text.count('(candidate & 0xFFFFF) != id(mev_expected_suffix)'), 2)
        for directory in ('examples', 'packages', 'tests', 'tools'):
            for file in (ROOT / directory).rglob('*'):
                if file.suffix not in ('.yaml', '.py', '.cpp', '.h'):
                    continue
                public = file.read_text()
                self.assertNotRegex(public, r'(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b')
                self.assertNotRegex(public, '/' + 'home/|' + 'rf-' + 'captures|' + 'production-' + 'staged')
        self.assertNotRegex(text, r'\b(?:192\.168|10\.\d+)\.\d+\.\d+\b')
        self.assertIn('!secret mev_request_pulses', text)
        self.assertIn('!secret mev_expected_suffix', text)
        self.assertIn('mev_commands_enabled: "false"', text)
        self.assertNotRegex(text, r'(?:-?\d+,\s*){20}')
        d = package()
        self.assertEqual(d['select'][0]['options'], ['Slow', 'Boost'])
        self.assertEqual(d['select'][0]['lambda'].strip(), 'return {};')
        self.assertEqual(d['select'][0]['update_interval'], 'never')
        self.assertNotIn('interval', d)
        self.assertNotIn('button', d)
        self.assertNotIn('switch', d)

if __name__ == '__main__':
    unittest.main()
