#!/usr/bin/env python3
"""1.1.7.1 game entries from upstream 0.9.5 / master: Phantom Blade Zero
(ExtendedSearch) and Hellraiser: Revival (FSR-FG swapchain capture).
RED with --baseline REV (entries absent). The quirk must be printable
(printQuirks) and used by Util::FindFilePath. Source contract; CPU only."""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def read(rev, path):
    if rev: return subprocess.check_output(['git','-C',str(ROOT),'show',f'{rev}:{path}']).decode('utf-8','replace')
    return (ROOT/path).read_text(encoding='utf-8', errors='replace')
def main():
    rev = sys.argv[sys.argv.index('--baseline')+1] if '--baseline' in sys.argv else None
    cfg = read(rev, 'OptiScaler/misc/GameConfigs.cpp')
    checks = {
        'pbz-entry': re.search(r'\.exes = \{ "pbz\.exe" \},\s*\.quirks = \{ ExtendedSearch \}', cfg) is not None,
        'hellraiser-entry': re.search(r'\.ueExes = \{ "hellraiser" \},\s*\.defaults = \{ FGAlwaysCaptureFSRFGSwapchain = true \}', cfg) is not None,
        'quirk-enum': 'ExtendedSearch,' in read(rev, 'OptiScaler/misc/Quirks.h'),
        'quirk-printed': 'GameQuirk::ExtendedSearch' in read(rev, 'OptiScaler/dllmain.cpp'),
        'search-uses-quirk': 'GameQuirk::ExtendedSearch' in read(rev, 'OptiScaler/Util.cpp'),
    }
    for k, v in checks.items(): print(('PASS ' if v else 'FAIL ') + k)
    ok = all(checks.values())
    if rev:
        print('RED reproduced' if not any(checks.values()) else 'RED NOT reproduced'); return 0 if not any(checks.values()) else 1
    return 0 if ok else 1
if __name__ == '__main__': sys.exit(main())
