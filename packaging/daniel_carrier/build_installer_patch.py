#!/usr/bin/env python3
"""Build a five-file installer metadata repair ZIP; never change runtime bytes."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('installer_patch_carrier', HERE / 'release.py')
carrier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(carrier)
hf7, seal = carrier.hf7, carrier.seal
read, write, sha, require = hf7.read, hf7.write, hf7.sha, hf7.require
PARENT = 'd5368aa0348ffbf58882fddabf343a7df85720dd'
BASE = Path('/workspace/library-files/lemmylevni-daniel-carrier-fix-20261129/package')
PINS = {
    'installer/release-manifest.json': 'bca51dcacda4e9a212455696c6afc094b318ac6d3376ac6c888199883221a78d',
    'installer/critical-files.txt': '8422326ec9594c2063b5efafcfc00f75078d566900dcb1f694e180017ba2820f',
}
JSONS = {'BUILD-INFO.json', 'installer/h024/payload.json', 'installer/components.json'}
CHANGED = JSONS | set(PINS)
RUNTIME = 'installer/runtime-files.txt'


def verify_parent(base):
    require(base.is_dir() and not base.is_symlink(), 'Parent must be an extracted package directory')
    for name, digest in PINS.items():
        require(sha(base / name) == digest, 'Published parent seal differs: ' + name)
    manifest = seal.verify_seal(base)
    files = hf7.inventory(base, manifest)
    require(manifest['source_revision'] == PARENT and manifest['release_build'] == 'base-r5-daniel-carrier-fix'
            and len(files) == 4086 and sum(row['bytes'] for row in files.values()) == 1122753652,
            'Published parent identity differs')
    return manifest, files


def frozen_source(revision):
    snapshot, tree = hf7.frozen_source(revision)
    ancestor = subprocess.run(['git', '-C', str(carrier.REPO), 'merge-base', '--is-ancestor', PARENT, revision])
    changed = hf7.git('diff', '--name-only', PARENT, revision).splitlines()
    require(revision != PARENT and ancestor.returncode == 0 and changed
            and all(name.startswith('packaging/daniel_carrier/') for name in changed),
            'Repair source must be a clean descendant changing only Daniel packaging/tests')
    return snapshot, tree


def bridge(catalog):
    rows = [row for row in catalog['components'] if row['id'] == 'bridges']
    require(len(rows) == 1, 'Expected one bridges component')
    return rows[0]


def patch_metadata(base, reference, stage):
    catalog, original = read(base / 'installer/components.json'), read(reference / 'installer/components.json')
    for key in ('helper_host', 'dxgi_proxy'):
        bridge(catalog)[key] = copy.deepcopy(bridge(original)[key])
    write(stage / 'installer/components.json', catalog)
    info, legacy = read(base / 'BUILD-INFO.json'), read(reference / 'BUILD-INFO.json')
    require(info == read(base / 'installer/h024/payload.json')
            and legacy == read(reference / 'installer/h024/payload.json'), 'Info/payload records disagree')
    for key in ('helper_host', 'x86_transport'):
        info[key] = copy.deepcopy(legacy[key])
    for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
        write(stage / name, info)


def verify_changes(stage, baseline, old):
    manifest = seal.verify_seal(stage)
    files = hf7.inventory(stage, manifest)
    require(set(files) == set(old) and len(files) == 4086, 'Package member inventory changed')
    require({name for name in old if old[name] != files[name]} == CHANGED,
            'Repair must change exactly three JSON records and two seals')
    require({k: v for k, v in manifest.items() if k != 'files'} ==
            {k: v for k, v in baseline.items() if k != 'files'} and files[RUNTIME] == old[RUNTIME],
            'Release identity, runtime mappings or runtime list changed')
    return files


def assemble(args):
    outputs = (args.out, args.stage)
    inputs = (args.base, args.hf7_base, carrier.REPO)
    for path in outputs:
        require(not path.exists() and not path.is_symlink(), 'Output already exists: ' + str(path))
        require(all(not path.is_relative_to(root) and not root.is_relative_to(path) for root in inputs),
                'Output overlaps an immutable input')
    require(args.out.suffix.lower() == '.zip' and not args.out.is_relative_to(args.stage)
            and not args.stage.is_relative_to(args.out), 'ZIP and package stage must be separate')
    snapshot, tree = frozen_source(args.revision)
    baseline, old = verify_parent(args.base)
    reference = carrier.verify_base(args.hf7_base)
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.installer-repair-', dir=args.stage.parent) as temporary, \
            tempfile.TemporaryDirectory(prefix='.installer-patch-', dir=args.out.parent) as archives:
        prepared, extracted = Path(temporary) / 'prepared', Path(temporary) / 'extracted'
        prepared.mkdir(); extracted.mkdir()
        # seal() also writes the runtime list. Detach it even though its final
        # bytes must remain unchanged; protected parent hardlinks are read-only.
        hf7.stage_files(args.base, prepared, old, CHANGED | {RUNTIME})
        patch_metadata(args.base, args.hf7_base, prepared)
        seal.seal(prepared, copy.deepcopy(baseline))
        current = verify_changes(prepared, baseline, old)
        changes = {name: {label: {key: values[name][key] for key in ('bytes', 'sha256')}
                         for label, values in (('before', old), ('after', current))}
                   for name in sorted(CHANGED)}
        comment = dict(schema=1, repair_source_revision=args.revision, repair_source_tree=tree,
                       parent_source_revision=PARENT, parent_critical_sha256=PINS[carrier.CRITICAL],
                       repaired_critical_sha256=current[carrier.CRITICAL]['sha256'], changes=changes)
        archive = Path(archives) / args.out.name
        with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
            zipped.comment = json.dumps(comment, sort_keys=True, separators=(',', ':')).encode('utf-8')
            for name in sorted(CHANGED):
                zipped.write(prepared / name, name)
        # The published local fixture is an actual extraction of the repair ZIP
        # onto the unchanged original package, not the producer's prepared tree.
        hf7.stage_files(args.base, extracted, old, CHANGED)
        with zipfile.ZipFile(archive) as zipped:
            members = zipped.infolist()
            require(len(members) == 5 and {row.filename for row in members} == CHANGED
                    and json.loads(zipped.comment) == comment, 'Repair ZIP inventory/comment differs')
            for row in members:
                data = zipped.read(row)  # Full member read checks CRC as well.
                require(len(data) == current[row.filename]['bytes']
                        and hashlib.sha256(data).hexdigest() == current[row.filename]['sha256'],
                        'Repair ZIP member identity differs: ' + row.filename)
                (extracted / row.filename).write_bytes(data)
        require(verify_changes(extracted, baseline, old) == current, 'ZIP extraction differs from prepared repair')
        require(verify_parent(args.base) == (baseline, old), 'Parent changed during patch assembly')
        require(carrier.verify_base(args.hf7_base) == reference, 'HF7 reference changed during patch assembly')
        require(frozen_source(args.revision) == (snapshot, tree), 'Source changed during patch assembly')
        receipt = dict(comment, passed=True, archive=hf7.archive_identity(archive),
                       files=4086, protected_files=4081, patch_members=5,
                       runtime_routes=len(baseline['runtime']), runtime_map_unchanged=True,
                       extracted_patch_verified=True, all_member_crc_and_sha256_verified=True,
                       native_recompiled=False, installer_transaction_executed=False,
                       physical_game_verified=False, observed_5060_dx9_fixed=False, new_f5_features=False)
        os.link(archive, args.out)
        try:
            require(not args.stage.exists(), 'Stage output appeared during assembly')
            extracted.rename(args.stage)
        except Exception:
            args.out.unlink()
            raise
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--hf7-base', type=Path, default=carrier.BASE)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stage', type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink input/output rejected: ' + key)
            setattr(args, key, value.resolve())
    print(json.dumps(assemble(args), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
