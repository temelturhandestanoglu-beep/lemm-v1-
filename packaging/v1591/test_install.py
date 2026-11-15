"""Validate the full point release against its original 1.5.9 baseline."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    previous = Path(__file__).resolve().parents[1] / "v159/test_install.py"
    runpy.run_path(str(previous))["main"]("1.5.9.1", "1.5.9")
