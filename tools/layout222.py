"""2.1.22 installer inventory, independent of the installer-provided manifest."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import shutil

INDEX = Path(__file__).resolve().parents[1] / 'lemmylevni/nr-retired.txt'
RECEIPT = 'kurulum/nr-retired.txt'
PIN = '17542cf4f3a1f06f5bc9dbea83f7a20171ec734e0776ad83078f91d5ddd8b5eb'
OLD = {'kurulum/nr-copies.txt', 'kurulum/NrCopies.ps1',
       'experimental_lighting/GatherCS.cso', 'experimental_lighting/ResolveCS.cso'}
TILES = {'opensr/hl_input_' + part + 't_v.spv' for part in ('', 'ldr_', 'mvhi_', 'mvhi_ldr_')}


def retired():
    raw = INDEX.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('unreviewed retirement list')
    rows = {}
    for line in raw.decode('ascii').splitlines():
        digest, name = line.split(' *')
        if not re.fullmatch(r'dlssnr-amd/(aco|int4(-performance|-ultra)?)/[A-Za-z0-9._/-]+', name) or '..' in name:
            raise ValueError(name)
        rows[name] = digest
    if len(rows) != 1531:
        raise ValueError('incomplete retirement list')
    return rows


def stage(source, destination):
    # Never prune a user's tree. Copy from the build into a new, empty package subtree.
    root = source.resolve(strict=True)
    retired_files = retired()
    payload = {p.relative_to(root).as_posix(): p for p in (root / 'dlssnr-amd').rglob('*') if p.is_file()}
    if len(payload) != 2322 or any(p.resolve(strict=True) != p for p in payload.values()):
        raise ValueError('unexpected model-free NR input')
    for name, expected in retired_files.items():
        if name not in payload or sha256(payload[name].read_bytes()).hexdigest() != expected:
            raise ValueError('unexpected generated legacy file ' + name)
    (destination / 'dlssnr-amd').mkdir()
    for name in sorted(payload.keys() - retired_files.keys()):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(payload[name], target)
    print('NR staging: 1531 obsolete files omitted, 791 physical files retained before models')


if __name__ == '__main__':
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
