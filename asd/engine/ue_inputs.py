"""Read-only inventory of loose UE files in a selected local Content directory.

No game launch, archive extraction, decompression, compilation or registration.
The v2 subset uses 20-byte IDs, packed shader entries and separate map spans.
Only raw, complete SM6 compute containers are inspected. Case-insensitive file
labels are hints. Even matching IDs cannot authenticate a build or prove hits.
Use with an idle installation. Never pass this report to a cache loader.
"""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from struct import Struct, error as StructError, unpack_from
import sys

# Existing lab modules have flat imports. Use this trusted source tree even
# when running via python -I with an unrelated working directory.
if __name__ == '__main__':
    sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ue_index
import ue28
from v_source import link, stamp
from z_select import _parts

# Bounds apply to the entire scan, including all matching files. A failed read
# also spends the budget. In particular, no allocation uses the archive size.
MAX_FILES = 32
MAX_NAMES = 8192
MAX_BYTES = 96 << 20
MAX_TABLE = 24 << 20
MAX_ROWS = 131072
MAX_COMPUTE = 4096
MAX_RAW = 1 << 20
MAX_COMPUTE_BYTES = 48 << 20
MAX_CACHE = 8 << 20
FORMATS = tuple(Struct('<'+fmt) for fmt in ('20s', '20s', '4I', 'QIIB', 'qq', 'I'))


class Blocked(ValueError):
    pass


class Unsupported(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _directory(path):
    info = path.lstat()
    if link(info) or not stat.S_ISDIR(info.st_mode):
        raise Blocked('unsafe-directory')
    return info.st_dev, info.st_ino


def _dirs(content):
    if (not content.is_absolute() or '..' in content.parts or
            content.name.casefold() != 'content' or str(content).startswith(('//', '\\\\'))):
        raise Blocked('local-Content-required')
    if os.name == 'nt' and not re.fullmatch(r'[A-Za-z]:', content.drive):
        raise Blocked('local-volume-required')
    for part in reversed(content.parents):
        _directory(part)
    folders = {content: _directory(content)}
    sub = content
    for name in ('PipelineCaches', 'Windows'):
        sub = sub/name
        try:
            folders[sub] = _directory(sub)
        except FileNotFoundError:
            break
    return folders


def _files(content, folders):
    count, found = 0, []
    for folder in folders:
        if folder not in (content, content/'PipelineCaches'/'Windows'):
            continue
        with os.scandir(folder) as items:
            for entry in items:
                count += 1
                if count > MAX_NAMES:
                    raise Blocked('directory-budget')
                if not entry.name.casefold().endswith(('.ushaderbytecode', '.upipelinecache')):
                    continue
                if len(found) >= MAX_FILES:
                    raise Blocked('file-budget')
                path = folder/entry.name
                info = path.lstat()
                if link(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise Blocked('unsafe-file')
                found.append((path, stamp(info)))
    return sorted(found, key=lambda x: x[0].as_posix())


class Budget:
    def __init__(self, detail=False):
        self.used = self.compute = self.table = self.rows = self.payload = 0
        self.detail = detail
        self.archive = {}


class Reader:
    def __init__(self, stream, size, budget):
        self.stream, self.size, self.budget = stream, size, budget

    def read(self, at, n):
        require(0 <= at <= self.size and 0 <= n <= self.size-at, 'invalid-extent')
        if n > MAX_BYTES-self.budget.used:
            raise Blocked('read-budget')
        self.budget.used += n
        self.stream.seek(at)
        data = self.stream.read(n)
        if len(data) != n:
            raise Blocked('short-read')
        return data


def _labels(path, content):
    n = path.name.casefold()
    tags = set(re.split('[^a-z0-9]+', n))
    aliases = {'amd':'AMD', 'nvd':'NVIDIA', 'nvidia':'NVIDIA', 'itl':'INTEL', 'intel':'INTEL'}
    vendors = sorted({aliases[tag] for tag in tags if tag in aliases})
    vendor = 'other-or-unspecified' if not vendors else (
        vendors[0] if len(vendors) == 1 else 'ambiguous')
    kind = 'library' if n.endswith('.ushaderbytecode') else 'cache'
    if kind == 'library':
        label = 'archive'
    elif n.endswith(('.recorded.upipelinecache', '.rec.upipelinecache')):
        label = 'recorded'
    elif n.endswith('.stable.upipelinecache'):
        label = 'stable'
    else:
        label = 'other'
    return dict(path=path.relative_to(content).as_posix(), kind=kind, label=label,
                vendor_hint=vendor, sm6_name='sm6' in tags)


def _compute(data):
    # Same container walk as Z. Validate both the program and PSV stage,
    # but do not pass code or signatures to a compiler/driver.
    parts = _parts(data)
    dx, psv = (parts[k][1] for k in (b'DXIL', b'PSV0'))
    require(len(dx) >= 28, 'short-DXIL')
    ver, words, magic, _, start, count = unpack_from('<II4sIII', dx)
    require(ver >> 16 == 5 and 0x60 <= (ver & 65535) <= 0x69 and
            words*4 == len(dx) and magic == b'DXIL' and start == 16 and
            4 <= count <= len(dx)-24 and dx[24:28] == b'BC\xc0\xde', 'compute-program')
    require(len(psv) >= 36 and 28 <= unpack_from('<I', psv)[0] <= len(psv)-8 and
            psv[28] == 5, 'compute-PSV')
    require(all(parts[k][1] == b'\0\0\0\0\x08\0\0\0' for k in (b'ISG1', b'OSG1')),
            'compute-signature')
    return b'RTS0' in parts


def _library(r, item, *, details=None):
    version, = unpack_from('<I', r.read(0, 4))
    item['version'] = version
    if version != 2:
        raise Unsupported('archive-version')
    pos, arrays, sizes = 4, [], []
    for fmt, limit in zip(FORMATS, (MAX_ROWS, MAX_ROWS, MAX_ROWS, MAX_ROWS, MAX_ROWS*4, MAX_ROWS*8)):
        n, = unpack_from('<i', r.read(pos, 4))
        pos += 4
        if n > limit:
            raise Unsupported('array-budget-or-layout')
        require(n >= 0, 'negative-array')
        length = n*fmt.size
        if length > MAX_TABLE-r.budget.table:
            raise Blocked('metadata-budget')
        r.budget.table += length
        arrays.append(r.read(pos, length))
        sizes.append(n)
        pos += length
    m, n, spans, codes, preloads, indices = sizes
    require(m == spans > 0 and n == codes > 0 and indices >= n, 'table-counts')
    r.budget.rows += n
    if r.budget.rows > MAX_ROWS:
        raise Blocked('program-budget')
    for i in (0, 1):
        ids = {k for k, in FORMATS[i].iter_unpack(arrays[i])}
        require(len(ids) == sizes[i] and bytes(20) not in ids, 'repeated-or-empty-id')
    payload = r.size-pos
    for offset, size in FORMATS[4].iter_unpack(arrays[4]):
        require(0 <= offset < payload and 0 < size <= payload-offset, 'preload-extent')
    reached = bytearray(n)
    for idx, in FORMATS[5].iter_unpack(arrays[5]):
        require(idx < n, 'shader-index')
        reached[idx] = 1
    require(all(reached), 'unreferenced-shader')
    cursor = 0
    for start, count, first, length in FORMATS[2].iter_unpack(arrays[2]):
        require(start == cursor and 0 < count <= n and start+count <= indices and
                first+length <= preloads, 'map-extent')
        cursor += count
    require(cursor == indices, 'unused-indices')
    # Validate every extent before looking at even one program.
    by_id, cursor = {}, 0
    for i, (offset, size, raw, freq) in enumerate(FORMATS[3].iter_unpack(arrays[3])):
        require(offset == cursor and 0 < size <= raw and size <= payload-offset, 'shader-extent')
        cursor += size
        by_id[arrays[1][20*i:20*i+20]] = freq
    require(cursor == payload, 'payload-length')
    tally = dict(total=0, raw_sm6=0, compressed=0, incompatible=0, uninspected=0,
                 raw_with_rts0_chunk=0)
    for offset, size, raw, freq in FORMATS[3].iter_unpack(arrays[3]):
        if freq != 5:
            continue
        tally['total'] += 1
        if size != raw:
            tally['compressed'] += 1
        elif (size > MAX_RAW or r.budget.compute >= MAX_COMPUTE or
              size > MAX_COMPUTE_BYTES-r.budget.payload or size > MAX_BYTES-r.budget.used):
            tally['uninspected'] += 1
        else:
            r.budget.compute += 1
            r.budget.payload += size
            try:
                embedded = _compute(r.read(pos+offset, size))
            except Blocked:
                raise
            except (ValueError, KeyError, StructError):
                tally['incompatible'] += 1
            else:
                tally['raw_sm6'] += 1
                tally['raw_with_rts0_chunk'] += int(embedded)
    item.update(status='table-v2-20', maps=m, shaders=n, compute=tally)
    if details is not None:
        details.update(start=pos, maps=frozenset(k for k, in FORMATS[0].iter_unpack(arrays[0])),
                       code=arrays[3], ids=arrays[1], spans=arrays[2], indices=arrays[5])
    return by_id


def _cache(r, item):
    magic, version = unpack_from('<QI', r.read(0, 12))
    require(magic == 0x5049504543414348, 'cache-magic')
    item['version'] = version
    if version != 28:
        raise Unsupported('cache-version')
    h, toc, end = ue28._HEADER, ue28._TOC, ue28._END
    _, _, game, platform, guid, at, gc = h.unpack(r.read(0, h.size))
    require(h.size <= at <= r.size-end.size-toc.size, 'toc-offset')
    require(end.unpack(r.read(r.size-end.size, end.size))[0] == 0x454F462D4D41524B, 'cache-eof')
    if r.budget.detail:
        # Separate opt-in metadata pass. Never feed an index to the PSO decoder,
        # compiler or driver. Track distinct files with the same recorded name.
        if r.size > MAX_CACHE:
            raise Unsupported('cache-size-budget')
        raw = r.read(0, r.size)
        try:
            index = ue_index.inspect_index(raw,archive=r.budget.archive)
        except ue_index.UnsupportedLayout as exc:
            raise Unsupported(str(exc)) from exc
        item.update(status='index-only', game_version=game, platform=platform,
                    sha256=sha256(raw).hexdigest(), index=index)
        return []
    marker, shared, order, count = toc.unpack(r.read(at, toc.size))
    require(marker == 0x544F435354415232, 'toc-marker')
    item.update(game_version=game, platform=platform, sort_order=order)
    if shared != 0:
        raise Unsupported('shared-guid-layout')
    require(0 < count and at+toc.size+count*94 <= r.size-end.size, 'toc-count')
    item.update(status='header-only', declared_rows=count)
    # Only the existing v28 parser can attest to a supported graphics layout.
    # Do not clear unknown flags, reinterpret a recorded cache as stable, or
    # treat an unparsed count as resolved graphics PSOs.
    if game or platform or any(guid) or gc or order:
        item['reason'] = 'v28-metadata-outside-subset'
        return []
    if r.size > MAX_CACHE:
        item['reason'] = 'cache-size-budget'
        return []
    if at != h.size+count*ue28._BODY or at+toc.size+count*ue28._ENTRY.size+end.size != r.size:
        item['reason'] = 'v28-layout-outside-subset'
        return []
    try:
        rows = ue28.parse(r.read(0, r.size))
    except Blocked:
        raise
    except (ValueError, StructError):
        item['reason'] = 'unverified-v28-records'
        return []
    item['status'] = 'graphics-v28-subset'
    return [(row.vs, row.ps) for row in rows]


def _inspect(path, before, item, budget):
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    flags |= getattr(os, 'O_NONBLOCK', 0)
    seen = path.lstat()
    if stamp(seen) != before or link(seen):
        raise Blocked('changed-file')
    with os.fdopen(os.open(path, flags), 'rb', buffering=0) as stream:
        current = os.fstat(stream.fileno())
        if (not stat.S_ISREG(current.st_mode) or current.st_size != before[2] or
                (os.name != 'nt' and stamp(current) != before)):
            raise Blocked('changed-file')
        r = Reader(stream, current.st_size, budget)
        try:
            result = _library(r, item) if item['kind'] == 'library' else _cache(r, item)
        except Blocked:
            raise
        except Unsupported as exc:
            item.update(status='unsupported', reason=str(exc))
            result = None
        except (KeyError, StructError):
            item.update(status='invalid', reason='incomplete-field')
            result = None
        except ValueError as exc:
            item.update(status='invalid', reason=str(exc))
            result = None
        if stamp(os.fstat(stream.fileno())) != stamp(current) or stamp(path.lstat()) != before:
            raise Blocked('changed-file')
    return result


def scan(content: Path, *, detail=False) -> dict:
    """Summarize named local files. Any link or detected mutation blocks the scan."""
    content = Path(content)
    budget = Budget(detail)
    report = dict(schema=1, scope='loose-files-only', build_verified=False,
                  graphics_ready=False, cache_active=False)
    try:
        folders = _dirs(content)
        files = _files(content, folders)
        ids, caches, inventory = budget.archive, [], []
        # Inspect every available archive before correlating references. Keep
        # the original result order, read bound and before/after snapshots.
        order = (sorted(files, key=lambda p: p[0].name.casefold().endswith('.upipelinecache'))
                 if detail else files)
        for path, before in order:
            item = _labels(path, content)
            item['size'] = before[2]
            data = _inspect(path, before, item, budget)
            if item['kind'] == 'library' and data:
                for key, freq in data.items():
                    ids[key] = freq if key not in ids else None
            elif data:
                caches.append((item, data))
            inventory.append(item)
        inventory.sort(key=lambda i:i['path'])
        if folders != _dirs(content) or files != _files(content, folders):
            raise Blocked('changed-tree')
        for item, rows in caches:
            item['graphics_id_pairs'] = sum(ids.get(v) == 0 and ids.get(p) == 3 for v,p in rows)
        report.update(status='inspected' if files else 'no-loose-inputs', files=inventory,
                      labels=dict(Counter(i['label'] for i in inventory)))
        totals = Counter()
        for item in inventory:
            totals.update(item.get('compute', {}))
        report['compute'] = dict(totals)
        report['ambiguous_shader_ids'] = sum(v is None for v in ids.values())
    except Blocked as exc:
        report.update(status='blocked', reason=str(exc))
    except OSError:
        report.update(status='blocked', reason='filesystem')
    report['bytes_read'] = budget.used
    return report


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ['--index']):
        raise SystemExit('usage: python -I -B ue_inputs.py <absolute-Content-directory> [--index]')
    result = scan(Path(sys.argv[1]), detail=len(sys.argv)==3)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(2 if result['status'] == 'blocked' else 0)
