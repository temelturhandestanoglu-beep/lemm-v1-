#!/usr/bin/env python3
"""Restore pinned official tool artifacts, without modifying recovered sources."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import time
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
BASE = args.out.resolve()
ORIGINAL = Path(__file__).resolve().parent / 'locks'
DEST = BASE / 'windows-cross'
CACHE = BASE / 'downloads'
EVIDENCE = BASE / 'bootstrap-evidence'
for p in [DEST, CACHE, EVIDENCE]: p.mkdir(parents=True, exist_ok=True)
for name in ['cross-toolchain-lock.json', 'dxc-lock.json', 'portable-tools.json', 'vs-manifest-17.14.44.json']:
    shutil.copyfile(ORIGINAL / name, EVIDENCE / name)

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def install(spec):
    url, expected, kind = spec['url'], spec['sha256'], spec['kind']
    name = url.rsplit('/', 1)[-1]
    archive = CACHE / name
    started = time.time()
    result = {**spec, 'archive': str(archive), 'status': 'started'}
    try:
        if not archive.is_file():
            print('DOWNLOAD', name, flush=True)
            temp = archive.with_name(name + '.part')
            req = urllib.request.Request(url, headers={'User-Agent':'Lemmylevni-pinned-toolchain-restore/1.0'})
            with urllib.request.urlopen(req, timeout=180) as response, temp.open('wb') as output:
                result['resolved_url'] = response.geturl()
                shutil.copyfileobj(response, output, 1024 * 1024)
            actual = digest(temp)
            if actual != expected:
                raise RuntimeError('SHA256 mismatch: expected ' + expected + ' got ' + actual)
            temp.replace(archive)
        actual = digest(archive)
        result.update(sha256_actual=actual, bytes=archive.stat().st_size)
        if actual != expected: raise RuntimeError('Cached SHA256 mismatch')
        if kind == 'deb':
            subprocess.run(['dpkg-deb', '-x', str(archive), str(DEST)], check=True)
        else:
            target = BASE / 'pwsh-7.4.6' if kind == 'pwsh' else DEST / 'dxc' if kind == 'dxc' else DEST
            target.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive) as tar: tar.extractall(target, filter='data')
            if kind == 'pwsh': (target / 'pwsh').chmod(0o755)
        result['status'] = 'verified_and_extracted'
        print('READY', spec['name'], actual, flush=True)
    except Exception as exc:
        result.update(status='failed', error=str(exc))
        print('FAILED', spec['name'], repr(exc), flush=True)
    result['elapsed_seconds'] = round(time.time() - started, 2)
    return result

specs = []
for row in json.loads((ORIGINAL / 'cross-toolchain-lock.json').read_text()):
    specs.append({'name':row.get('Package',row.get('name')), 'version':row.get('Version',row.get('version')),
                  'url':row['url'], 'sha256':row['SHA256'], 'kind':'deb' if 'Package' in row else 'xwin'})
dxc = json.loads((ORIGINAL / 'dxc-lock.json').read_text())
specs.append({'name':'dxc', 'version':'1.9.2609', 'url':dxc['browser_download_url'],
              'sha256':dxc['digest'].split(':',1)[1], 'kind':'dxc'})
pwsh = next(x for x in json.loads((ORIGINAL / 'portable-tools.json').read_text()) if x['name']=='powershell')
specs.append({'name':'powershell', 'version':'7.4.6', 'url':pwsh['url'], 'sha256':pwsh['sha256'], 'kind':'pwsh'})
results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for item in pool.map(install, specs):
        results.append(item)
        (EVIDENCE / 'download-results.json').write_text(json.dumps(results,indent=2)+'\n')
manifest = EVIDENCE / 'vs-manifest-17.14.44.json'
assert digest(manifest) == 'b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6'
print('MANIFEST', digest(manifest), flush=True)
raise SystemExit(1 if any(x['status']=='failed' for x in results) else 0)
