#!/usr/bin/env python3
"""Use the shared owner extraction harness with HF7's mutex-enabled cases."""
import subprocess
import sys
from pathlib import Path

if __name__ == '__main__':
    raise SystemExit(subprocess.call([sys.executable, '-B', str(Path(__file__).with_name('test_xefg_shared_owner104.py')),
                                      '--present-lock', *sys.argv[1:]]))
