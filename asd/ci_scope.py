"""Skip only the independent legacy job on known sample-only pushes."""
import os
import re
import subprocess

SAMPLE = frozenset('asd/' + name for name in """
z_ref.cpp z_select.py z_source.py aa_draw.h aa_profile.py aa_replay.h
ab_alt.h ab_gsource.py ab_plan.py ab_ref.h ab_source.py ab_strip.py
ac_ref.h ac_test.py ad_compute.h ad_ref.h ad_test.py ae_check.py ae_profile.txt ae_test.py
phase23.py phase24.py phase25.py phase26.py phase27.py phase28.py
install_prepare.py install_test.py install_ci.py
""".split())


def scope(paths, force=False):
    return 'sample' if paths and not force and set(paths) <= SAMPLE else 'full'


def push_scope(before, after, cwd=None):
    if not all(re.fullmatch('[0-9a-f]{40}', ref) and int(ref, 16) for ref in (before, after)):
        return 'full'
    try:
        # Two commits are fetched. A multi-commit or missing push base falls back to all jobs.
        result = subprocess.run(['git', 'diff', '--no-renames', '--name-only', '-z', before, after, '--'],
                                cwd=cwd, capture_output=True, check=True, timeout=15)
        return scope(result.stdout.decode().rstrip('\0').split('\0'))
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return 'full'


if __name__ == '__main__':
    suite = 'full' if os.getenv('FULL') == 'true' else push_scope(os.getenv('BEFORE', ''), os.getenv('GITHUB_SHA', ''))
    print('ASD suite:', suite)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
        print('suite=' + suite, file=f)
