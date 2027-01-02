"""File accounting for release, generated files, unpacked and actual clean install trees."""
from hashlib import sha256
from pathlib import Path
import csv
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import layout222
RETIRED = set(layout222.retired())


def role(name):
    n = name.lower().removeprefix('optiscaler64/')
    if n.startswith('dlssnr-amd/'):
        if n in RETIRED:
            return 'legacy', 'legacy variants only'
        return ('model' if n.endswith('.bin') else 'NR'), 'MochizukiNrRuntime'
    if n.startswith(('opensr/', 'openfg/')):
        return 'kernel', n.split('/')[0]
    if n.startswith('licenses/'):
        return 'license', 'distribution'
    if n.endswith(('.ps1', '.bat', '.txt', '.sha256')):
        return 'setup', 'installer and recovery'
    if n.endswith('.ini'):
        return 'settings', 'loader and menu'
    if n.endswith(('.dll', '.exe')):
        return 'PE', 'proxy, host or provider'
    return 'resource', 'distribution'


def digest(data, source, compressed=''):
    return len(data), sha256(data).hexdigest(), source, compressed


def tree(folder, source, skip=()):
    return {p.relative_to(folder).as_posix(): digest(p.read_bytes(), source)
            for p in folder.rglob('*') if p.is_file() and p.relative_to(folder).as_posix() not in skip}


def report(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter='\t', lineterminator='\n')
        writer.writerow(['relative_path', 'role', 'bytes', 'sha256', 'source', 'consumer', 'deflated_bytes'])
        for name, (size, h, source, compressed) in sorted(rows.items()):
            category, user = role(name)
            writer.writerow((name, category, size, h, source, user, compressed))
    print('INVENTORY', path.stem, 'files', len(rows), 'bytes', sum(v[0] for v in rows.values()))


def archive(path, output, label):
    with ZipFile(path) as z:
        rows = {i.filename: digest(z.read(i), label, i.compress_size) for i in z.infolist() if not i.is_dir()}
        if len({n.casefold() for n in rows}) != len(z.infolist()):
            raise ValueError('duplicate, directory or case collision')
        report(output / (label + '.tsv'), rows)
        print('ARCHIVE', label, path.stat().st_size, sha256(path.read_bytes()).hexdigest())
        return rows


def compare(old_zip, new_zip, output):
    old = archive(old_zip, output, '220')
    new = archive(new_zip, output, '223')
    with ZipFile(old_zip) as z:
        lines = z.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines()
        assert (len(old), len(lines), sum('I' in line.split('*', 1)[-1] for line in lines)) == (2003, 2002, 37)
        pairs = [line.split('\t') for line in z.read('kurulum/nr-copies.txt').decode().splitlines()]
    aliases = {}
    for expected, src, dst in pairs:
        name, source = 'dlssnr-amd/' + dst, 'dlssnr-amd/' + src
        assert old[source][1] == expected.lower() and name not in old and name not in aliases
        aliases[name] = (*old[source][:2], source, '')
    report(output / '220-copies.tsv', aliases)
    active = {k: v for k, v in new.items() if k.startswith('dlssnr-amd/')}
    logical = {k: v for k, v in {**old, **aliases}.items() if k.startswith('dlssnr-amd/')}
    assert (len(aliases), len(new), len(active), len(active.keys() & aliases.keys())) == (863, 1337, 793, 27)
    assert {k: v[1] for k, v in logical.items() if k not in active} == layout222.retired()
    assert all(logical[k][:2] == v[:2] for k, v in active.items())
    # The pre-cleanup tree is a projection, never a releasable build or a second physical ZIP.
    pre = {k: v for k, v in new.items() if k not in (layout222.RECEIPT, 'SHA256SUMS.txt') and k not in aliases}
    pre.update({k: v for k, v in old.items() if k in layout222.OLD or k in RETIRED})
    report(output / 'pre-cleanup-projection-no-manifest.tsv', pre)
    removed = RETIRED | layout222.OLD
    print('REMOVED logical NR bytes', sum(logical[k][0] for k in RETIRED),
          'ZIP payload bytes', sum(v[3] for k, v in old.items() if k in removed) -
          sum(new[k][3] for k in active.keys() & aliases.keys()) - new[layout222.RECEIPT][3])
    pkg = output.parent / 'pkg'
    if pkg.is_dir():
        unpacked = tree(pkg, '223')
        report(output / '223-unpacked.tsv', unpacked)
        assert {k: v[:2] for k, v in new.items()} == {k: v[:2] for k, v in unpacked.items()}
        report(output / 'open-runtimes.tsv', tree(output.parent / 'open-runtimes', 'open-runtimes'))
        archive(output.parent / 'build/dist/Lemmylevni-2.1.23.zip', output, 'model-free')


if __name__ == '__main__':

    if sys.argv[1] == '--installed':
        # Only relative names from the clean CI fixture. No game executables, saves or settings.
        installed = tree(Path(sys.argv[2]), sys.argv[3], {'Game.exe', 'TestGame.exe', 'CoDWaW.exe',
                         'ReShade.ini', 'reframework.ini', 'Player.sav', 'Uninstall_OptiScaler_NR.bat'})
        report(Path(sys.argv[4]) / (sys.argv[3] + '.tsv'), installed)
    else:
        compare(*map(Path, sys.argv[1:]))
