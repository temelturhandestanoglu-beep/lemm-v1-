"""One isolated synthetic source selection per process. No WARP or D3DSCR calls."""
import json
import os
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from compare import rows
from experiment import TARGETS, lab, plugin, run, soc
from phase2 import checked
from phase11 import BASE, check_desc, field, metadata, version_matches
from phase19 import reflected
from u_library import Profile, check, digest, emit
from v_source import Blocked, Release, Source, need, select


GUID = '{10ee162c-3c8b-477e-9a53-548b4876bad5}'


def unpack(obj):
    # Trusted control pipe from the producer, never a file under the input root.
    if obj is None:
        return None
    raw = bytes.fromhex
    loose = obj['loose']
    if loose is not None:
        loose = Profile(raw(loose['build']), raw(loose['cache']),
                        tuple((raw(k), f, raw(h)) for k, f, h in loose['inventory']), loose['depth'])
    sources = tuple(Source(raw(v['sha']), v['graphics'], v['compute'],
                           frozenset(raw(h) for h in v['compute_hashes'])) for v in obj['ready'])
    return Release(raw(obj['exe']), raw(obj['revision']), sources, loose)


def scope(data, graphics, compute):
    # Never run the SDK or SQLite against the source path. Provide three
    # different copies so that inspection cannot alter the bytes compiled.
    cli, sdk = Path('check-id.sodb'), Path('check-types.sodb')
    for temp in (cli, sdk):
        with temp.open('xb') as f:
            f.write(data)
    info = checked(soc, 'get-identity', cli)
    try:
        check_desc(info, BASE)
        need(field(info, 'App ID').lower() == GUID, 'app-guid')
    except RuntimeError as exc:
        raise Blocked('app-fields') from exc
    output = checked(lab, 'v-inspect', sdk)
    counted = [line for line in output.splitlines() if line.startswith('V SDK ')]
    need(counted == [f'V SDK graphics={graphics} compute={compute}'], 'scope')
    need('WARP name=' not in output, 'unexpected-device')
    return graphics + compute


def check_output(path, target, count):
    version, family, abi = TARGETS[target]
    check(rows(path, 'PRAGMA quick_check') == [('ok',)], 'V integrity')
    compiler = metadata(path, 'compiler_id')
    app = metadata(path, 'app_id')
    check(compiler['family'] == family and compiler['abi'] == int(abi) and
          version_matches(compiler['version'], version), 'V compiler identity')
    check(app['exe_path'] == BASE['--exe-filename'] and app['app_name'] == BASE['--name'] and
          app['engine_name'] == BASE['--engine'] and
          version_matches(app['app_version'], BASE['--app-version']) and
          version_matches(app['engine_version'], BASE['--engine-version']) and
          app['app_profile_version'] == 0, 'V PSDB identity')
    links = rows(path, 'SELECT count(*),count(DISTINCT a.keyid),count(DISTINCT b.keyid) '
                       'FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid '
                       'JOIN keys b ON b.keyid=g.valuekeyid')
    # The specific fixtures here use a different key for every PSO within each database.
    check(links == [(count, count, count)], 'V group cardinality')


def prepare(root, release, ownership, plugins):
    chosen = select(root, release, ownership)
    g, c = chosen.graphics, chosen.compute
    print(f'V SELECT route={chosen.route} graphics={g} compute={c}')
    if chosen.route == 'sodb':
        data = chosen.data
    else:
        batch = emit(chosen.data, reflected(chosen.data))
        with Path('input.batch').open('xb') as f:
            f.write(batch)
        status = checked(lab, 'u-import', 'input.batch', 'derived.sodb')
        check(status.count('roundtrip=ok') == g+c and
              f'D IMPORT count={g+c}' in status, 'V import')
        checked(soc, 'checkpoint-db', 'derived.sodb')
        wal = Path('derived.sodb-wal')
        check(not wal.exists() or not wal.stat().st_size, 'V active WAL')
        data = Path('derived.sodb').read_bytes()
    count = scope(data, g, c)
    print(f'V APPROVED bytes={len(data)} sha256={digest(data).hex()} count={count}')
    for tag, (version, family, abi) in TARGETS.items():
        src = Path(f'input-{tag}.sodb')
        dst = Path(f'output-{tag}.psdb')
        with src.open('xb') as f:
            f.write(data)
        check(not dst.exists(), 'V stale output')
        rc, log, seconds = run(soc, 'compile', '--plugin', plugins[tag],
                               '--adapter-family', family, '--abi', abi, src, dst)
        check(not rc and dst.is_file() and f'Create PSO: {count} (0 failed)' in log, 'V compile')
        check_desc(log, BASE)
        check(tuple(field(log, x) for x in ('Compiler Version', 'Adapter Family', 'ABI Version'))
              == (version, family, abi), 'V compiler selection')
        check_output(dst, tag, count)
        payload = dst.read_bytes()
        print(f'V BUILD {tag} inputs={count} bytes={len(payload)} seconds={seconds:.4f} '
              f'sha256={digest(payload).hex()}')
    print('V DONE', chosen.route, g, c)


def main():
    check(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
          os.environ.get('GITHUB_ACTIONS') == 'true' and
          Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'V CI only')
    plugins = {tag: plugin(version) for tag, (version, _, _) in TARGETS.items()}
    root = Path.cwd()/'v-session'/'input'
    work = root.parent/'work'
    check(work.is_dir() and not list(work.iterdir()), 'V fresh scratch')
    os.chdir(work)
    request = json.loads(sys.stdin.buffer.read(32768))
    try:
        prepare(root, unpack(request['release']), request['ownership'], plugins)
    except Blocked as exc:
        check(not list(work.glob('*.psdb')), 'V unexpected result')
        print('V BLOCK', str(exc))


if __name__ == '__main__':
    main()
