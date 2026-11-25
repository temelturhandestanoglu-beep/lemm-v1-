import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import Runner


class PhaseTests(unittest.TestCase):
    def test_timeout_terminates_descendant_pipe_and_keeps_failed_phase(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = Runner(root, {'product': {'revision': '1' * 40}, 'product_version': '2.3.8.1'})
            child = 'import time; time.sleep(60)'
            parent = ('import subprocess,sys,time; '
                      'subprocess.Popen([sys.executable,"-c",' + repr(child) + ']); '
                      'print("started descendant",flush=True); time.sleep(60)')
            started = time.monotonic()
            with contextlib.redirect_stdout(io.StringIO()):
                code = runner.run('bounded', [sys.executable, '-c', parent], timeout=0.2, required=False)
            self.assertEqual(code, 124)
            self.assertLess(time.monotonic() - started, 5)
            status = json.loads((root / 'status.json').read_text())
            self.assertFalse(status['passed'])
            self.assertEqual(status['stages'][0]['status'], 'failed')
            log = (root / 'phases/bounded.log').read_text()
            self.assertIn('started descendant', log)
            self.assertIn('process-group timeout', log)


if __name__ == '__main__':
    unittest.main()
