"""34. Prepare a fixed MiniEngine AE input batch in private lab scratch.

The caller owns a static, local workspace with source/ and stage/ directories
and supplies the expected build independently. Never scan an application tree.
No executable, network, driver, registration or game action. A stage is only an
input to the isolated compiler test, never an indication that a cache is active.
"""
import os
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile

import phase28 as ae
from v_source import link, need, stamp

BUILDS = {'ae-full': 3, 'ae-strip': 4}
PROGRAMS = tuple(f'{i}.bin' for i in range(25))
SIGNATURES = {k: k+'.rs' for k in ae.ROOTS}
EXPECTED = frozenset(PROGRAMS + tuple(SIGNATURES.values()))


def _directory(path):
    info = path.lstat()
    need(stat.S_ISDIR(info.st_mode) and not link(info), 'unsafe directory')
    return info.st_dev, info.st_ino


def _read(path, limit):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not link(before) and before.st_nlink == 1,
         'not a private regular file')
    need(32 <= before.st_size <= limit, 'file size')
    with path.open('rb') as handle:
        opened = os.fstat(handle.fileno())
        # Win32 CRT and pathlib do not necessarily return the same file index.
        need(stat.S_ISREG(opened.st_mode) and opened.st_size == before.st_size, 'changed at open')
        data = handle.read(limit+1)
        need(len(data) == before.st_size and stamp(opened) == stamp(os.fstat(handle.fileno())),
             'changed during read')
    need(stamp(before) == stamp(path.lstat()), 'replaced during read')
    return data


def _inputs(folder):
    found = set()
    for item in folder.iterdir():
        need(item.name in EXPECTED and item.name not in found, 'unexpected input')
        found.add(item.name)
    need(found == EXPECTED, 'incomplete input')
    return {name: stamp((folder/name).lstat()) for name in EXPECTED}


def _snapshot(home, build):
    need(type(build) is str and build in BUILDS, 'unsupported build')
    need(home.is_absolute() and '..' not in home.parts and
         not str(home).startswith(('//', '\\\\')), 'local absolute workspace required')
    source, stage = home/'source', home/'stage'
    dirs = [_directory(p) for p in (home, source, stage)]
    before = _inputs(source)
    blobs = [_read(source/p, 1 << 20) for p in PROGRAMS]
    roots = {k: _read(source/p, 65536) for k, p in SIGNATURES.items()}
    column, data = ae.assemble(blobs, roots)
    need(column == BUILDS[build] and ae.stamp(data) == ae.BATCHES[column], 'wrong build')
    need(before == _inputs(source) and dirs == [_directory(p) for p in (home, source, stage)],
         'changed workspace')
    return stage/(ae.BATCHES[column]+'.batch'), data, dirs


def _publish(temp, final):
    # No replace even if another writer won the race. Same-volume operations.
    if os.name == 'nt':
        os.rename(temp, final)
    else:
        os.link(temp, final)


def prepare(home: Path, build: str, *, stage: bool = False) -> str:
    """Check only unless explicitly staging. Preserve any existing file on error."""
    need(type(stage) is bool, 'invalid mode')
    final, data, dirs = _snapshot(home, build)
    try:
        final.lstat()
    except FileNotFoundError:
        if not stage:
            return 'would-stage'
    else:
        need(_read(final, len(data)) == data, 'conflicting stage')
        return 'already-staged'

    # Only the published name is consumable. A process death may leave a private
    # .tmp file. Never use or clean up a different session's leftovers.
    with NamedTemporaryFile(dir=final.parent, prefix='.ae-', suffix='.tmp', delete=False) as out:
        temp = Path(out.name)
        try:
            need(out.write(data) == len(data), 'short write')
            out.flush()
            os.fsync(out.fileno())
            out.close()
            need(_read(temp, len(data)) == data, 'bad staged bytes')
            need(_snapshot(home, build) == (final, data, dirs), 'changed before publish')
            _publish(temp, final)
        finally:
            out.close()
            temp.unlink(missing_ok=True)
    return 'staged'


def consume(home: Path, build: str) -> bytes:
    """Only hand a fresh, verified in-memory copy to the next step."""
    final, expected, _ = _snapshot(home, build)
    result = _read(final, len(expected))
    need(result == expected, 'changed stage')
    return result
