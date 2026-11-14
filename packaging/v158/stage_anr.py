"""Stage the B16 OptiScaler addon in an isolated installer tree. Does not make a release archive."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('release155', HERE.parent / 'v155/build.py')
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)


def stage(base, archive, output):
    base, archive, output = (Path(p).resolve() for p in (base, archive, output))
    common.require(not output.exists() and not output.is_relative_to(base), 'choose a new development staging directory')
    lock = common.read(HERE / 'anr-b16.json')
    artifact = lock['artifact']
    common.require(common.sha(archive) == artifact['sha256'], 'B16 addon SHA-256 mismatch')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        root = Path(temp) / 'tree'
        shutil.copytree(base, root)
        catalog = common.read(root / 'installer/components.json')
        manifest = common.read(root / 'installer/release-manifest.json')
        info = common.read(root / 'BUILD-INFO.json')
        payload = common.read(root / 'installer/h024/payload.json')
        section = next(c for c in catalog['components'] if c['id'] == 'anr')
        common.require(section['version'] in ('V.B15', 'V.B16'), 'unsupported starting ANR version')
        files = {row['path']: row for row in section['files']}
        requested = lock['files'] + lock['licenses']
        common.require(set(files) == {r['destination'] for r in requested}, 'ANR file layout mismatch')
        changed = set()
        with zipfile.ZipFile(archive) as z:
            for row in requested:
                dest = row['destination']
                catalog_row = files[dest]
                common.require(catalog_row['source'] == 'bundled/' + dest, 'unexpected ANR catalog source')
                member = row['source'].removeprefix(artifact['extract_to'] + '/')
                contents = z.read(member)
                common.require(common.sha_bytes(contents) == row['sha256'], 'ANR asset hash mismatch: ' + member)
                path = root / catalog_row['source']
                common.require(common.sha(path) == catalog_row['sha256'], 'dirty starting component: ' + dest)
                if catalog_row['sha256'] != row['sha256']:
                    changed.add(catalog_row['source'])
                path.write_bytes(contents)
                identity = common.file_identity(path)
                if dest.endswith('.dll'):
                    common.require(identity['architecture'] == 'x64', 'expected x64 custom provider')
                catalog_row.update(identity)
        section['version'] = artifact['version']
        common.write(root / 'installer/components.json', catalog)
        changed.add('installer/components.json')
        for name, document in [('BUILD-INFO.json', info), ('installer/h024/payload.json', payload)]:
            inventory = document['vendor_lock']
            inventory['artifacts'] = [copy.deepcopy(artifact) if r['id'] == 'anr' else r for r in inventory['artifacts']]
            for key in ('files', 'licenses'):
                inventory[key] = [r for r in inventory[key] if r['artifact'] != 'anr'] + lock[key]
            common.write(root / name, document)
            changed.add(name)
        runtime = root / 'installer/runtime-files.txt'
        updated = []
        seen = set()
        for line in runtime.read_text(encoding='utf-8-sig').splitlines():
            if line and not line.startswith('#'):
                dest, digest, source = line.split('\t')
                if dest in files:
                    common.require(source == files[dest]['source'] and dest not in seen, 'invalid ANR installation route')
                    seen.add(dest)
                    line = '\t'.join((dest, files[dest]['sha256'], source))
            updated.append(line)
        common.require(seen == set(files), 'missing ANR installation route')
        runtime.write_text('\n'.join(updated) + '\n', encoding='utf-8')
        changed.add('installer/runtime-files.txt')
        for record in manifest['runtime']:
            if record['destination'] in files:
                record['sha256'] = files[record['destination']]['sha256']
        manifest['vendor_artifacts'] = [artifact if a['id'] == 'anr' else a for a in manifest['vendor_artifacts']]
        listed = {r['path']: r for r in manifest['files']}
        for name in changed:
            listed[name].update(common.file_identity(root / name))
        common.write(root / 'installer/release-manifest.json', manifest)
        changed.add('installer/release-manifest.json')
        integrity = root / 'installer/critical-files.txt'
        rows = [line.split('\t') for line in integrity.read_text(encoding='utf-8-sig').splitlines() if line]
        common.require(changed <= {name for _,name in rows}, 'unlisted ANR staging changes')
        integrity.write_text(''.join((common.sha(root/name) if name in changed else digest) + '\t' + name + '\n'
                                     for digest, name in rows), encoding='utf-8')
        common.require(not output.exists(), 'staging destination already exists')
        root.rename(output)
    return {'version': artifact['version'], 'component_files': len(files), 'stage': str(output)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'addon', 'out'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.base, args.addon, args.out)))
