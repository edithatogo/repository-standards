import re
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ACTION = ROOT / '.github/actions/universal-health'


class UniversalHealthTests(unittest.TestCase):
    def test_python_and_yaml_use_the_reviewed_linux_build(self):
        doc = yaml.safe_load((ACTION / 'action.yml').read_text())
        setup, = [step for step in doc['runs']['steps']
                  if step.get('uses', '').startswith('actions/setup-python@')]
        self.assertEqual(setup['with']['python-version'], '3.15.1')
        self.assertIn('sys.version_info[:3] != (3, 15, 1)', (ACTION / 'install.sh').read_text())
        wheel, = [line for line in (ACTION / 'yamllint.lock').read_text().splitlines()
                  if line.lower().startswith('pyyaml==')]
        self.assertRegex(wheel, r'^PyYAML==6\.0\.4 --hash=sha256:[a-f0-9]{64}$')

    def test_shell_scripts_are_syntactically_valid(self):
        for name in ('install.sh', 'check.sh'):
            subprocess.run(['bash', '-n', str(ACTION / name)], check=True)

    def test_six_tools_and_offline_link_check(self):
        script = (ACTION / 'check.sh').read_text()
        for tool in ('actionlint', 'markdownlint-cli2', 'shellcheck',
                     'typos', 'lychee', 'yamllint'):
            self.assertRegex(script, r'\b' + tool + r'\b')
        self.assertIn('lychee --offline --no-progress', script)
        self.assertIn('yamllint --strict', script)
        self.assertIn('set -euo pipefail', script)
        self.assertIn('git ls-files --stage -z', script)
        self.assertIn('cd "$scratch/markdown" && markdownlint-cli2 --no-globs', script)
        self.assertIn('cp -- "$path" "$scratch/markdown/$path"', script)
        canary = (ROOT / '.github/workflows/universal-health-canary.yml').read_text()
        self.assertIn('.markdownlint-cli2.cjs', canary)
        self.assertIn('Repository configuration must not execute', canary)

    def test_installation_pins_and_read_only_canary(self):
        install = (ACTION / 'install.sh').read_text()
        self.assertEqual(len(re.findall(r'\b[0-9a-f]{64}\b', install)), 4)
        self.assertIn('sha256sum --check --status', install)
        self.assertIn('npm ci --omit=dev --ignore-scripts', install)
        self.assertIn('--require-hashes', install)
        doc = yaml.load((ROOT / '.github/workflows/universal-health-canary.yml').read_text(),
                        Loader=yaml.BaseLoader)
        self.assertEqual(doc['permissions'], {'contents': 'read'})
        self.assertEqual(doc['jobs']['synthetic-health']['steps'][0]['with']['persist-credentials'], 'false')
