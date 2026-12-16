"""Make missing build inputs and ambiguous push ranges expensive, never invisible."""
import subprocess
import tempfile
from pathlib import Path
import unittest

import ci_scope as ci


class Routing(unittest.TestCase):
    def test_sample_inputs(self):
        for name in ('ae_profile.txt', 'phase23.py', 'phase28.py', 'z_ref.cpp', 'ad_compute.h', 'install_ci.py'):
            self.assertEqual(ci.scope(['asd/' + name]), 'sample', name)

    def test_full(self):
        for path in ('asd/packages.py', 'asd/unknown.h', 'asd/build.cmd', '.github/workflows/asd.yml',
                     'asd/ae_profile.txt.bak', 'asd/auto_reader.cpp', 'asd/ci_scope.py', 'asd/phase22.py'):
            self.assertEqual(ci.scope([path, 'asd/phase25.py']), 'full')
        self.assertEqual(ci.scope([]), 'full')
        self.assertEqual(ci.scope(['asd/phase25.py'], True), 'full')

    def test_actual_push_range(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=d).decode().strip()
            git('init', '-q')
            def commit(path):
                p = Path(d, path)
                p.parent.mkdir(exist_ok=True)
                p.write_text(path)
                git('add', path)
                git('-c', 'user.email=test@localhost', '-c', 'user.name=ci', 'commit', '-qm', 'test')
                return git('rev-parse', 'HEAD')
            a = commit('asd/phase25.py')
            b = commit('asd/packages.py')
            c = commit('asd/ae_profile.txt')
            self.assertEqual(ci.push_scope(a, c, d), 'full')
            self.assertEqual(ci.push_scope(b, c, d), 'sample')
            for before in ('', '0' * 40, 'f' * 40, '--help', c):
                self.assertEqual(ci.push_scope(before, c, d), 'full')

    def test_workflow(self):
        text = (Path(__file__).resolve().parents[1] / '.github/workflows/asd.yml').read_text()
        self.assertIn("'asd/ae_profile.txt'", text)
        self.assertIn("needs.scope.outputs.suite == 'full'", text)
        self.assertIn("github.event.before", text)
        self.assertIn("a?_test.py", text)
        self.assertIn("workflow_dispatch:", text)


if __name__ == '__main__':
    unittest.main()
