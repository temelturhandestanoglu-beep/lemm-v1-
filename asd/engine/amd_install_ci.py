"""Disposable SDK 621 trial. Only original graphics/compute programs, no registration."""
from contextlib import chdir
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import amd_install as amd
import graphic
import record
from compare import ids, rows
from experiment import TARGETS, lab, plugin, soc
from o_select import packet
from packages import kits
from phase2 import checked
from phase11 import BASE, check_desc, field
from shaders import chunks
from u_fixture import table
from u_library import check, compute_record
from v_consumer import scope
from w_baseline import witness


def probe():
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++20', '/O2', '/utf-8',
                    '/I1.621.0/build/native/include', HERE/'amd_install_probe.cpp',
                    '/Fe:amd-probe.exe'], check=True, timeout=90)
    data = subprocess.check_output([Path('amd-probe.exe').resolve()], timeout=60).strip()
    if data:
        vendor, device, name, driver, family, lo, hi = data.decode('ascii').split('|')
        return amd.Adapter(int(vendor), int(device), name, driver, family, int(lo), int(hi))
    return None


def compute(work):
    profile, shaders = record.build(work)
    archive = table([(record.token(i), 5, shaders[i]) for i in (1, 3, 0, 2)])
    ordered = record.plan(profile, record.capture(), archive, 4)
    check(len(ordered) == 4, 'compute inventory')
    src, rs = work/'compute.hlsl', work/'compute.rs'
    src.write_text('#define RS "UAV(u0)"\n', encoding='ascii')
    subprocess.run([kits()[0], '/nologo', '/T', 'rootsig_1_0', '/E', 'RS', '/Fo', rs, src],
                   cwd=work, check=True, timeout=30)
    check(chunks(rs)[b'RTS0'], 'compute signature')
    return tuple(compute_record(rs.read_bytes(), blob) for _, blob in ordered)


def graphics(pairs, root, depth):
    data = graphic.packet(pairs, root, depth)
    check(struct.unpack_from('<I', data)[0] == 32, 'graphics inventory')
    pos, records = 4, []
    for _ in range(32):
        n, = struct.unpack_from('<I', data, pos)
        pos += 4
        records.append(data[pos:pos+n])
        pos += n
    check(pos == len(data) and packet(records) == data, 'graphics framing')
    return tuple(records)


def compile_checked(work, records, dll, compute_states):
    n = len(records)
    c = sum(r in compute_states for r in records)
    g = n-c
    version, family, abi = TARGETS['RDNA4']
    with chdir(work):
        Path('input.batch').write_bytes(packet(records))
        status = checked(lab, 'u-import', 'input.batch', 'local.sodb')
        check(status.count('roundtrip=ok') == n and f'D IMPORT count={n}' in status and
              status.count('gc tag=C ') == c and status.count('gc tag=G ') == g, 'import')
        checked(soc, 'checkpoint-db', 'local.sodb')
        check(scope(Path('local.sodb').read_bytes(), g, c) == n, 'identity and stages')
        out = Path('local.psdb')
        log = checked(soc, 'compile', '--plugin', dll, '--adapter-family', family,
                      '--abi', abi, 'local.sodb', out)
        check(f'Create PSO: {n} (0 failed)' in log, 'AMD compilation')
        check_desc(log, BASE)
        check(tuple(field(log, k) for k in ('Compiler Version', 'Adapter Family', 'ABI Version'))
              == (version, family, abi), 'AMD compiler metadata')
        proof = witness(out, 'RDNA4', n)
        check(not Path('local.psdb-wal').exists() or Path('local.psdb-wal').stat().st_size == 0,
              'uncheckpointed PSDB')
        print(f'AMD_INSTALL graphics={g} compute={c} groups={n} values={2*n} '
              f'payload_sha256={proof["payload"]}')
        return ids('local')


def values(path):
    return {(k, kind, sha256(blob).digest()) for k, kind, blob in rows(
        path, 'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')}


def trial(home, gpu):
    version, family, abi = TARGETS['RDNA4']
    check(family == amd.FAMILY and abi == str(amd.ABI), 'compiler target changed')
    dll = plugin(version)
    lock = json.loads((HERE.parent/'w_lock.json').read_text(encoding='utf-8'))
    tools = (amd.tool_digest(soc), amd.tool_digest(dll))
    check(tools[0].hex() == lock['soc'] and tools[1].hex() == lock['plugins'][version],
          'compiler binary pins')
    pairs, root = graphic.build(home)
    cs = compute(home)
    batches = {depth: graphics(pairs, root, depth) + cs for depth in (24, 32)}
    shared = frozenset(batches[24]).intersection(batches[32])
    check(len(shared) == 20 and all(len(set(b)) == 36 for b in batches.values()), 'state inventory')
    calls, source = [], []

    def backend(directory, records):
        calls.append(len(records))
        source.append(compile_checked(directory, records, dll, cs))

    def identity(depth):
        build = sha256(amd.tool_digest(lab) + graphic.build_id(depth) + record.BUILD).digest()
        return (build, *tools)

    def run(depth, owned=None):
        pins = identity(depth)
        # Add one duplicate request. A repeated installation must invoke no compiler.
        args = (home, gpu, pins, batches[depth] + cs[:1], backend, owned)
        result = amd.install(*args)
        check(result and amd.install(*args, previous=result) == result, 'repeat install')
        return values(home/(result.key+'.psdb'))

    old = run(24)
    full = run(32)
    # An independent lab producer represents the application's prepared shard.
    # It must compile and validate the file before the selective install starts.
    print('AMD_INSTALL producer=lab shard=20')
    with TemporaryDirectory(dir=home) as ref:
        prior = tuple(r for r in batches[32] if r in shared)
        refs = []
        def produce(directory, records):
            refs.append(compile_checked(directory, records, dll, cs))
        receipt = amd.install(Path(ref), gpu, identity(32), prior, produce)
        owned = amd.Owned(prior, receipt, Path(ref)/(receipt.key+'.psdb'))
        common, = refs
        rest = run(32, owned)
        prepared = values(owned.path)
    # DSV format is significant to D3D12 even when the offline compiler emits
    # identical binaries. Compare source identities before any deduplication.
    check(calls == [36, 36, 16] and len(source[0] & source[1]) == 20 and
          source[2] == source[1]-source[0], 'missing or redundant D3D12 states')
    check(common == source[0] & source[1] and len(old) == len(full) == 72 and old == full
          and len(rest) == 32 and len(prepared) == 40 and not (prepared & rest)
          and prepared | rest == full, 'AMD partition or values')
    print('AMD_INSTALL source_overlap=20/36 amd_overlap=36/36 reconstructed_values=72/72')


def main():
    check(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true' and
          os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
          Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'research job only')
    host = probe()
    # Exercise the real offline plugin on GPU-less CI, with explicit simulated
    # adapter facts. A missing adapter never triggers compilation in install().
    use_host = amd.compatible(host)
    target = host if use_host else amd.Adapter(0x1002, 0x7550, 'AMD Radeon RX 9070 XT',
                                               '32.0.32029.2010', amd.FAMILY, amd.ABI, amd.ABI)
    print('AMD_INSTALL adapter=' + ('detected' if use_host else 'simulated') +
          f' family={target.family} abi={amd.ABI}')
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        trial(Path(tmp), target)
    check(not Path(tmp).exists(), 'cleanup')
    print('AMD_INSTALL PASS targets_per_install=1 repeat_compiles=0 lab_snapshot=20 '
          'remaining=16/36 exact_keys=1 registration=0 game=0 cleanup=1')


if __name__ == '__main__':
    main()
