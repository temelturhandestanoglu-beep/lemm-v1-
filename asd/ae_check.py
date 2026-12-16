"""AE. Run the reader on one catalog at a time and compare its output with AD."""
from pathlib import Path
from struct import unpack_from
from subprocess import run
import sys

import ab_source
import phase28 as ae
from f_select import require


def unpack(data):
    require(unpack_from('<I',data)[0]==24, 'AE count')
    offset,items = 4,[]
    for i in range(24):
        n, = unpack_from('<I',data,offset)
        offset += 4
        wire = data[offset:offset+n]
        offset += n
        size = 48 if i<20 else 616
        require(len(wire)==n and unpack_from('<cI',wire,n-size-5)==(b'C' if i<20 else b'G',size),
                'AE record')
        items.append((wire,wire[-size:]))
    require(offset==len(data),'AE trailing bytes')
    return items


def trial(exe, label, programs, other, col):
    work = ab_source.init_folder('ae-'+label)
    # Generate the five known engine roots from the fixed source recipe, without a device.
    out = run([str(exe),'ae-roots'],cwd=work,timeout=30,capture_output=True,check=True)
    require(b'AE ROOTS count=5 device=0' in out.stdout, 'AE roots')
    files = [work/f'{i}.bin' for i in range(25)]
    for path,blob in zip(files,sorted(programs,key=lambda b:ae.stamp(b'AE'+b))):
        path.write_bytes(blob)
    dest = work/'result.batch'

    def call(issue=''):
        result = run([sys.executable,'-I','-B',str(Path(ae.__file__).resolve())],cwd=work,
                     capture_output=True,text=True,timeout=30)
        if issue:
            require(result.returncode==1 and 'ValueError: AE '+issue in result.stderr
                    and not dest.exists(), 'AE negative control '+issue)
            return
        if result.returncode:
            raise ValueError('AE worker '+result.stderr[-1200:])
        print(result.stdout.strip())
        data = dest.read_bytes()
        require(ae.stamp(data)==ae.BATCHES[col], 'AE worker output')
        return unpack(data)

    saved = files[0].read_bytes()
    files[0].write_bytes(other[0])
    call('mixed or unknown build')
    files[0].write_bytes(files[1].read_bytes())
    call('duplicate or missing program')
    files[0].write_bytes(saved[:-1]+bytes([saved[-1]^1]))
    call('mixed or unknown build')
    files[0].unlink()
    call('directory')
    files[0].write_bytes(saved)
    root = work/'ssao.rs'
    original = root.read_bytes()
    root.write_bytes((work/'common.rs').read_bytes())
    call('engine signature')
    root.write_bytes(original)
    print(f'AE CONTROLS {label} rejected=5/5 output_on_error=0')
    return call()


def compare(tag, items, prepared, expected, oracle, groups):
    require(items==expected and prepared==oracle, 'AE key, value or wire mismatch')
    for t in prepared:
        require(groups('ae-'+tag,t,items) == groups('ad-'+tag,t,expected), 'AE group mismatch')
        print(f'AE MATCH {tag} {t} raw=24/24 groups=24/24 values=48/48')
