"""Validate full 1.6.1 against 1.6.0, including the rebuilt x86 DXGI proxy."""
import runpy
from pathlib import Path

if __name__ == '__main__':
    previous = Path(__file__).resolve().parents[1] / 'v159/test_install.py'
    runpy.run_path(str(previous))['main']('1.6.1', '1.6.0', test_dxgi_proxy=True)
