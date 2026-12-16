"""AE. A fixed MiniEngine 6.2 profile. No PSO captures or shader sources in the reader."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import os
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))

from ab_plan import Shader, graphics
from f_select import require
from o_select import packet
from u_library import compute_record

# Pinned to job 153255434229, AD. Never learn a new profile from a failed match.
MANIFEST = Path(__file__).resolve().with_name('ae_profile.txt')
STAMP = 'c1cb64f656fadfc85ec6fe7ba8f39430d9811d19c4f7451b71b8375fad20e1cc'
ROOTS = {
    'ssao':'83ab7702a7c7c0d8b67ed9acbbc1035865c7f4a29a43cc8d5cf56d123f743f89',
    'bitonic':'0c72b2880ed61804b60f583deac03bfb1fce866cfdec7c3101ffd96c6b9e70d7',
    'common':'9f1b8ab6cae8b2970608498648e62628895e9df59d72b6474d472508c8dbc95f',
    'post':'3d0761796123162f16e88237958ab2a22a3c86f0a4d4e28f2f6316011a5932b1',
    'display':'7fbdfab3762bc322c301cbcd80d1b1e7255ef7c0a1965bc39111541a761099a7',
}
BATCHES = {3:'103b7634e1d9bd95543629a2c21e3e3aa2d4f5e594800dda43c3b1788cf335d1',
           4:'99e311c3fa0dd5b71617b5cd7f2305d38b0c2577be6ab4c9b4a42d63439e6179'}


def stamp(data):
    return sha256(data).hexdigest()


def parse(raw):
    require(stamp(raw) == STAMP, 'AE profile revision')
    rows = [line.split() for line in raw.decode('ascii').splitlines()]
    require(len(rows)==25 and len({x for r in rows for x in r[3:]})==50, 'AE profile count')
    return rows


def profile():
    return parse(MANIFEST.read_bytes().replace(b'\r\n',b'\n'))


def recognize(rows, keys):
    have = set(keys)
    require(len(keys) == len(have) == 25, 'AE duplicate or missing program')
    matches = [c for c in BATCHES if {r[c] for r in rows} == have]
    require(len(matches)==1, 'AE mixed or unknown build')
    return matches[0]


def assemble(blobs, roots):
    rows = profile()
    require(roots.keys()==ROOTS.keys() and all(stamp(b)==ROOTS[k] for k,b in roots.items()),
            'AE engine signature')
    hashes = [stamp(b) for b in blobs]
    col = recognize(rows, hashes)
    bank = dict(zip(hashes,blobs))
    vs, = [Shader(bank[row[col]],b'',1,{},False) for row in rows if row[0]=='vs']
    items = []
    for row in rows:
        if row[0]=='cs':
            raw = compute_record(roots[row[1]],bank[row[col]])[:-8]+pack('<II',1,0)
            items.append(raw)
    for row in rows:
        if row[0]=='ps':
            ps = Shader(bank[row[col]],b'',0,{},row[2]=='1')
            items.append(graphics(vs,ps,roots[row[1]],24,ps.alpha)[0])
    data = packet(items)
    require(len(items)==24 and stamp(data)==BATCHES[col], 'AE prior batch mismatch')
    return col,data


def reader():
    # Dedicated CI fixture directory. No plugin, GPU, compiler, oracle names or file search.
    here = Path.cwd()
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd'
            and here.parent == Path(os.environ['RUNNER_TEMP'])/'asd'
            and here.name in ('ae-full','ae-strip'), 'AE CI only')
    names = [f'{i}.bin' for i in range(25)]
    rs = {key:key+'.rs' for key in ROOTS}
    require({p.name for p in here.iterdir()}==set(names+list(rs.values())), 'AE directory')
    def read(name):
        with Path(name).open('rb') as f:
            data = f.read(1048577)
        require(32 <= len(data) <= 1048576, 'AE file size')
        return data
    col,data = assemble([read(n) for n in names], {k:read(n) for k,n in rs.items()})
    with Path('result.batch').open('xb') as f:
        f.write(data)
    print(f'AE READER programs=25 roots=5 records=24 column={col} sha256={stamp(data)}')


if __name__ == '__main__':
    reader()
