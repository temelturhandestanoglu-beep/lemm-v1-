"""Test the real monitor and its evidence after failure, timeout or CI termination."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import denetim


def probe(log, action):
    cmd = [sys.executable, '-IB', '-c', "print('PASS', flush=True)\n" + action]
    return denetim.record(cmd, log, dict(os.environ), timeout=2)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        sys.exit(probe(Path(sys.argv[1]), 'import time; time.sleep(30)'))
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        rc = probe(d/'fail', 'raise SystemExit(9)')
        denetim.check(rc == 9 and (d/'fail').read_bytes() == b'PASS\n', 'masked failed process')
        rc = probe(d/'timeout', 'import time; time.sleep(30)')
        denetim.check(rc == 124 and (d/'timeout').read_bytes() == b'PASS\n\nTIMEOUT\n', 'timeout record')
        log = d/'cancel'
        with subprocess.Popen([sys.executable, '-IB', __file__, log], stderr=subprocess.PIPE) as monitor:
            until = time.monotonic() + 4
            while time.monotonic() < until and monitor.poll() is None:
                if log.exists() and log.read_bytes().startswith(b'PASS\n'):
                    monitor.terminate()
                    break
                time.sleep(.01)
            code = monitor.wait(timeout=5)
            denetim.check(code != 0 and log.read_bytes() == b'PASS\n\nCANCELLED\n', 'cancellation record')
        print('PASS retained partial stdout and failed all three interruptions')
