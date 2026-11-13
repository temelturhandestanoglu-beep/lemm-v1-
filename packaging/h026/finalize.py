#!/usr/bin/env python3
"""Finalize the complete H026 stage using the verified common installer contract."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    args = parser.parse_args()
    stage = args.stage.resolve()
    root = Path(__file__).resolve().parent
    common = root.parent / 'h024' / 'finalize.py'
    command = [sys.executable, str(common), str(stage), '--release', 'H026']
    subprocess.run(command + ['--overlay'], check=True)
    overlay = root / 'overlay'
    if overlay.is_dir():
        for source in sorted(overlay.rglob('*')):
            if source.is_file():
                target = stage / source.relative_to(overlay)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    # The final manifest covers release-specific documents as well as binaries.
    subprocess.run(command, check=True)

if __name__ == '__main__':
    main()
