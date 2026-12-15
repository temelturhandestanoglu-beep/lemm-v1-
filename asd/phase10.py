"""D3DSCR in a disposable Windows runner. No persistent registration, no installer."""
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

from packages import run
from experiment import TARGETS

ROOT = Path.cwd()
MARK = ROOT / 'j-owned.txt'
DBS = [file for label in ['full', 'single']
       for file in [f'c-{label}.sodb', *(f'c-{label}-{t}.psdb' for t in TARGETS)]]


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def invoke(folder, mode, side='A'):
    rc, output, _ = run(folder / side / 'lab.exe', 'j', mode, timeout=40)
    require(rc == 0, f'J {side} {mode}: {rc}')
    return output


def cleanup():
    if not MARK.exists():
        print('J CLEAN no pending application')
        return
    name = MARK.read_text(encoding='ascii')
    require(re.fullmatch(r'ASDJ[0-9a-f]{32}', name), 'namespace')
    folder = ROOT / name
    # Windows can expand an 8.3 alias in the *parent* of TemporaryDirectory.
    # Resolve the trusted parent independently while rejecting redirected children.
    require(folder.resolve(strict=True) == ROOT.resolve(strict=True) / name and
            not folder.is_symlink() and not folder.is_junction(), 'not a private directory')
    # Never let a failed helper strand the other owner. Keep the journal
    # until each removal was verified by a fresh process. A retry can
    # safely repeat removal when a timeout happened after the mutation.
    failures = []
    secondary = folder / 'separate'
    for prefix in (['other-', ''] if secondary.exists() else ['']):
        try:
            remove_owned(folder, prefix)
            if prefix:
                secondary.unlink()
        except Exception as exc:
            print('J CLEAN failed', prefix or 'primary', exc, flush=True)
            failures.append(exc)
    if len(failures) == 1:
        raise failures[0]
    if failures:
        raise ExceptionGroup('J cleanup incomplete', failures)
    MARK.unlink()
    print('J CLEAN confirmed apps=0')


def remove_owned(folder, prefix=''):
    invoke(folder, prefix+'remove')
    require('action=empty apps=0' in invoke(folder, prefix+'empty'), 'registration remained')


def collisions(folder):
    # Vary the basename on disk, the declared exe filename and application
    # name independently. The SODB/PSDBs are kept fixed: these are name
    # resolution controls only. Never use the altered descriptions at runtime.
    for mask in range(8):
        if mask:
            require('J ADDED' in invoke(folder, 'add'), 'restore baseline')
        require('J ADDED' in invoke(folder, f'put{mask}'), 'second registration')
        view = invoke(folder,'scan')
        found = re.findall(r'J OBS side=([AB]) payload=(full|single)',view)
        require(len(found) in (1,2), 'unclassified view')
        print('J MATRIX mask=' + str(mask), 'paths=' + str(len(found)), 'observed=' + str(found))
        if len(found) == 2:
            require(found == [('A','full'),('B','single')], 'overlapping components')
            require('J REMOVED' in invoke(folder,'remove-b'), 'selective removal')
            require('J VERIFIED explorer=0 mask=7' in invoke(folder,'read'), 'primary changed')
            print('J RETAINED primary mask=' + str(mask))
        remove_owned(folder)
    # Same basename, description and version, now two random user clients.
    require('J ADDED' in invoke(folder, 'add'), 'restore baseline')
    require('action=empty apps=0' in invoke(folder, 'other-empty'), 'second namespace collision')
    (folder/'separate').touch(exist_ok=False)
    require('J ADDED' in invoke(folder, 'other-put0'), 'second owner')
    for op in ['read','other-read']:
        require('J VERIFIED explorer=0 mask=7' in invoke(folder,op), 'owner mapping')
    remove_owned(folder,'other-')
    (folder/'separate').unlink()
    require('J VERIFIED explorer=0 mask=7' in invoke(folder,'read'), 'other removal damaged primary')
    print('J ISOLATED owners=2 paths=2 files=6 retained=1')


def main():
    print('J START')
    require(not MARK.exists(), 'existing marker')
    folder = ROOT / ('ASDJ' + uuid4().hex)
    folder.mkdir()
    for side in ['A', 'B']:
        tree = folder / side
        (tree / 'D3D12').mkdir(parents=True)
        for file in ['lab.exe', 'D3D12/D3D12Core.dll']:
            shutil.copyfile(file, tree / file)
    shutil.copyfile(folder/'B'/'lab.exe', folder/'B'/'alternate.exe')
    for file in DBS:
        shutil.copyfile(file, folder / file)
    def hashes():
        return {file: sha256((folder / file).read_bytes()).hexdigest() for file in DBS}
    before = hashes()
    print('J SHA256', before)
    require('action=empty apps=0' in invoke(folder, 'empty'), 'pre-existing app')
    invoke(folder, 'control')
    invoke(folder, 'plain')
    with MARK.open('x', encoding='ascii') as flag:
        flag.write(folder.name)
    try:
        require('J ADDED' in invoke(folder, 'add'), 'register')
        reports = {}
        failures = []
        for op, side in [('read','A'), ('runtime','A'), ('unaware','A'), ('plain','B'), ('control','B')]:
            try:
                reports[op] = invoke(folder, op, side)
            except RuntimeError as exc:
                print('J ERROR', exc)
                failures.append(str(exc))
        require(not failures, failures)
        require('J VERIFIED explorer=0 mask=7' in reports['read'], 'installer view')
        result, unaware = reports['runtime'], reports['unaware']
        collisions(folder)
        require(hashes() == before, 'database content changed')
    finally:
        cleanup()
    invoke(folder, 'control')
    invoke(folder, 'plain')
    require(hashes() == before, 'database content changed at cleanup')
    print('J PASS installer=3 explorer_found=' + str(int('found=1' in result)) +
          ' unaware_found=' + str(int('found=1' in unaware)) + ' warp_default=0 cleanup=verified')


if __name__ == '__main__':
    require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'
            and os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd'
            and ROOT == Path(os.environ['RUNNER_TEMP']) / 'asd', 'dedicated Windows CI only')
    if sys.argv[1:] == ['cleanup']:
        cleanup()
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit('invalid arguments')
