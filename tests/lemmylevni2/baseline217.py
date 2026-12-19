"""Compare the full timing/config and legacy bridge trees with the accepted source."""
import hashlib
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[2]
paths = ['OptiScaler/framegen', 'OptiScaler/low_latency', 'OptiScaler/proxies/XeFGPacing.h',
         'OptiScaler.ini', 'OptiScaler/Config.h', 'OptiScaler/Config.cpp',
         'tools/dx9-x86', 'lemmylevni/Kur.ps1']
# Derived once from git ls-tree -rz 1a44bfe290282808d79ccdfa20b86d04b3a36e81.
pinned = 'df2cb36241c2b86f382be4bc2fb89bd29c610a14ec2e14d59814bf7c668e7f59'
def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)
tree = git('write-tree', '--missing-ok').strip().decode()
entries = git('ls-tree', '-rz', tree, '--', *paths)
if hashlib.sha256(entries).hexdigest() != pinned or git('diff', '--name-only', '--', *paths):
    raise SystemExit('Unreviewed timing, FG, DX9, configuration or installer change against 2.1.16')
print('PASS baseline217:', entries.count(bytes(1)), 'blobs unchanged against 2.1.16')
