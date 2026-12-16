"""Offline, metadata-only A2 comparison. No decoder, PSO emission or driver.

The source is a third-party reconstruction at a single public repository
revision, not an authenticated shipping build. It has no declared license.
The Git LFS objects are not distributed. Identity overlap alone cannot
determine the meaning of the extra indices or confirm root signatures.
"""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ue_index
from ue_inputs import FORMATS, require

SOURCE = 'dontfuckwithcursor/A2-NETCL-22284@0ad0475a1148092768a78b957e53c4978242ca8e'
# Total bytes, metadata bytes, SHA-256 of the complete LFS object.
PINS = {
    # Content/PipelineCaches/Windows/A2_PCD3D_SM{5,6}.stable.upipelinecache
    'data1.verified': (642,642,'8eabfa4b6f67160699e937cafe5671440086b90bd8add29a4984cd7951302242'),
    'sm6.verified': (642,642,'8c17f329c8beffc208f7b8790e67099dedc27fb94ab3ebc73439fc9f49ef7774'),
    # Content/ShaderArchive-{A2,Global}-PCD3D_SM5-PCD3D_SM5.ushaderbytecode
    'data2.verified': (47507306,468580,'3e30d9ff2a4acb5a1f641d80c3c77a8ddc3df03e81b32f086edf7d53591ebd1c'),
    'data4.verified': (9180073,149514,'e8f4d727f30928379784ddd59e128d0f52b88698d6000d682e78cb3193121adc'),
}
# Shader index, map index, relative payload offset, stored length, declared length.
EXPECTED = ((4743,204,26333471,3603,14758), (4744,205,26337074,3109,10846),
            (4951,216,27473057,3246,12877), (4952,217,27476303,3633,12949))


def verified(path, pin):
    total, keep, expected = pin
    require(0 < keep <= min(1 << 20,total) and total <= 64 << 20, 'pin bounds')
    require(not path.is_symlink() and path.is_file() and path.stat().st_size == total, 'file size')
    with path.open('rb') as f:
        prefix = f.read(keep)
        digest = sha256(prefix)
        left = total-len(prefix)
        while left:
            block = f.read(min(left,1 << 20))
            require(block, 'short file')
            digest.update(block)
            left -= len(block)
        require(len(prefix) == keep and not f.read(1) and digest.hexdigest() == expected,
                'unexpected content')
    return prefix


def cache(blob, platform):
    rows = []
    stats = ue_index._parse(blob,audit=rows)
    require(ue_index._HEADER.unpack_from(blob)[1:4] == (28,22284,platform), 'cache identity')
    require(len(rows) == stats['descriptors']['compute'] == 4 and
            all(first is None and binds == 0 and len(keys) == 1 for first,binds,keys in rows),
            'expected four compute rows without usage data')
    ids = {k for _,_,keys in rows for k in keys}
    require(len(ids) == 4, 'duplicate reference')
    return ids


def inspect(data, total, refs):
    """Read table spans only. Return counts and singleton matches, never code."""
    pos, tables = 4, []
    require(28 <= len(data) <= 1 << 20 and data[:4] == b'\x02\0\0\0', 'v2 prefix')
    for fmt in FORMATS:
        require(pos+4 <= len(data), 'table count')
        n, = unpack_from('<i',data,pos)
        pos += 4
        end = pos+n*fmt.size
        require(0 < n <= 32768 and end <= len(data), 'bounded table')
        tables.append(list(fmt.iter_unpack(data[pos:end])))
        pos = end
    require(pos == len(data) < total <= 64 << 20, 'metadata boundary')
    maps,ids,spans,code,preloads,indices = tables
    require(len(maps) == len(spans) and len(ids) == len(code), 'table sizes')
    for keys in (maps,ids):
        require(len(set(keys)) == len(keys) and (bytes(20),) not in keys, 'invalid identifiers')
    cursor = 0
    # Only the physical coverage check uses sorted extents. References always
    # index the original table, whose order differs from payload order here.
    for offset,size,raw,_ in sorted(code):
        require(cursor == offset and 0 < size <= raw <= 1 << 20, 'code extent')
        cursor += size
    require(cursor == total-pos, 'payload span')
    for offset,size in preloads:
        require(0 <= offset and 0 < size <= cursor-offset, 'preload extent')

    targets = {i for i,(key,) in enumerate(ids) if key in refs}
    order = [i for i, in indices]
    used = loaded = 0
    matches = []
    for m,(start,count,first,n) in enumerate(spans):
        require(start == used and 0 < count <= len(order)-used and first == loaded and
                0 < n <= len(preloads)-loaded, 'map span')
        used += count
        loaded += n
        for i in order[start:used]:
            if i in targets:
                off,size,raw,stage = code[i]
                require(count == n == 1 and stage == 5 and size < raw and
                        preloads[first] == (off,size), 'compute map or preload')
                matches.append((i,m,off,size,raw))

    # The normal reader still rejects this layout. Never treat the unexplained
    # suffix as evidence, even when every index points to a known shader.
    extra = order[used:]
    require(loaded == len(preloads) and set(order[:used]) == set(range(len(ids))), 'map coverage')
    require(extra and len(set(extra)) == len(extra) and max(extra) < len(ids) and
            targets.isdisjoint(extra) and len(matches) == len(targets), 'ambiguous index')
    return (len(maps),len(ids),used,len(order)), tuple(sorted(matches))


def run(root):
    inputs = {name:verified(root/name,pin) for name,pin in PINS.items()}
    sm5 = cache(inputs['data1.verified'],0)
    sm6 = cache(inputs['sm6.verified'],49)
    require(sm5.isdisjoint(sm6), 'model overlap')
    for name, label, counts, expected in (
        ('data2.verified','project',(302,8392,11524,19766),EXPECTED),
        ('data4.verified','global',(265,3022,3032,5913),())):
        args = inputs[name],PINS[name][0]
        require(inspect(*args,sm5) == (counts,expected), 'SM5 reference')
        require(inspect(*args,sm6) == (counts,()), 'SM6 negative')
        maps,programs,used,n = counts
        print(f'PAIR archive={label}_SM5 maps={maps} shaders={programs} indices={used}/{n} '
              f'unknown_surplus={n-used} compute_sm5={len(expected)}/4 compute_sm6=0/4')
    print('PAIR PASS source=third_party_reconstruction revision='+SOURCE.split('@')[1]+
          ' game_version=22284 matched_singleton_preloads=4 graphics=0 usage_known=0 '
          'strict_eligible=0 decoded=0 emitted=0 driver_calls=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected one directory of pinned LFS objects')
    run(Path(sys.argv[1]))
