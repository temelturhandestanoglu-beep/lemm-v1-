#!/usr/bin/env python3
"""Bind native WARP fixtures to exact original/fixed production source bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', type=Path, required=True)
    p.add_argument('--baseline', required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists():
        raise SystemExit('Refusing to reuse a native evidence source directory')
    git = lambda *a: subprocess.check_output(['git', '-C', str(repo), *a])
    fixed = git('rev-parse', 'HEAD').decode().strip()
    baseline = git('rev-parse', args.baseline).decode().strip()
    paths = ['OptiScaler/dlssnr/amd/LegacyFsrStage.cpp', 'OptiScaler/dlssnr/amd/LegacyFsrStage.h',
             'OptiScaler/dlssnr/backend/LegacyFrameHistory.h']
    paths += sorted(p.relative_to(repo).as_posix() for p in (repo/'OptiScaler/upscalers/legacy_fsr').iterdir()
                    if p.suffix in ('.cpp', '.hpp') and p.name != 'runtime_binding141.cpp')
    paths += sorted(p.relative_to(repo).as_posix() for p in (repo/'external/fsr-sdk-2.4.0-recording').rglob('*') if p.is_file())
    fixture_path = 'tests/legacy_fsr_warp237/probe.cpp'
    fixture = (repo/fixture_path).read_bytes()
    if git('show', f'{fixed}:{fixture_path}') != fixture:
        raise SystemExit('Commit the native fixture before binding evidence')
    manifest = {'schema': 1, 'scope': 'Full production Stage/runtime on native Windows D3D12 WARP; synthetic AMD SDK boundary',
                'physical_gpu': False, 'amd_inference': False, 'fixture_commit': fixed,
                'fixture_sha256': sha(fixture), 'variants': {}}
    for label, commit in [('baseline', baseline), ('fixed', fixed)]:
        records = []
        for rel in paths:
            data = git('show', f'{commit}:{rel}')
            if label == 'fixed' and data != (repo/rel).read_bytes():
                raise SystemExit(f'Production file differs from fixed commit: {rel}')
            dest = out/label/rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            records.append({'path': rel, 'bytes': len(data), 'sha256': sha(data)})
        dest = out/label/fixture_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(fixture)
        records.append({'path': fixture_path, 'bytes': len(fixture), 'sha256': sha(fixture)})
        manifest['variants'][label] = {'source_commit': commit, 'files': records,
                                       'sources': [r['path'] for r in records if r['path'].endswith('.cpp')]}
    script = repo/'tests/legacy_fsr_warp237/run.ps1'
    shutil.copyfile(script, out/'run.ps1')
    manifest['runner_sha256'] = sha(script.read_bytes())
    (out/'source-identity.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'baseline': baseline, 'fixed': fixed, 'files_per_variant': len(records),
                      'manifest_sha256': sha((out/'source-identity.json').read_bytes())}))


if __name__ == '__main__':
    main()
