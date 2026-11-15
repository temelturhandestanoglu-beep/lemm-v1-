#!/usr/bin/env python3
"""Full 1.6.2 PowerShell install, upgrade, rollback, repair and rejection matrix."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    previous = Path(__file__).resolve().parents[1] / 'v159/test_install.py'
    runpy.run_path(str(previous))['main']('1.6.2', '1.6.1', test_dxgi_proxy=True,
                                         test_rebuilt_transport=True)
