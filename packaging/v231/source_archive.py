#!/usr/bin/env python3
"""Create a readable, restorable source ZIP from the exact 2.3.1 checkout."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import zipfile

if __name__ == '__main__':
    sys.dont_write_bytecode = True

RELEASE_HELPER = Path(__file__).resolve().with_name('release_identity.py')
spec = importlib.util.spec_from_file_location('release231_identity', RELEASE_HELPER)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
VERSION, RELEASE_BUILD = release.VERSION, release.RELEASE_BUILD
PREFIX = f'Lemmylevni-{VERSION}-{RELEASE_BUILD}-Kaynak'
IDENTITY_HELPER = Path(__file__).resolve().parents[1] / 'h025/rebuild/source_identity.py'
ZIP_TIME = (2026, 11, 22, 0, 0, 0)
GIT_ENV = {**os.environ, 'GIT_NO_REPLACE_OBJECTS': '1'}

README = f'''# Lemmylevni {VERSION}-{RELEASE_BUILD} kaynak arşivi

`source/` dizininde teslim revizyonunun tüm izlenen dosyalarını doğrudan açabilirsiniz.
`SOURCE-IDENTITY.json` kaynak ağacının, dosya manifestinin ve Git bundle'ının kimliklerini içerir.

Geçmişiyle birlikte yeni bir Git çalışma ağacı kurmak için arşivi açın ve Python 3.11+ ile Git bulunan ortamda çalıştırın.

```sh
python3 restore.py --out /yeni/bos/hedef
```

Hedef yol henüz mevcut olmamalıdır. Betik kaynak dosyalarının ve bundle'ın SHA-256 özetlerini, Git commit ve ağaç kimliklerini doğrular. Git geçmişi `history/source.bundle` içinden çevrimdışı kurulur.
'''

RESTORE = r'''#!/usr/bin/env python3
"""Doğrulanmış kaynak arşivinden Git çalışma ağacını geri kur."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata


HERE = Path(__file__).resolve().parent
GIT_ENV = {**os.environ, 'GIT_NO_REPLACE_OBJECTS': '1'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], env=GIT_ENV)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_bytes(root, rows):
    for row in rows:
        name = row['path']
        path = root / name
        require(path.is_file() and not path.is_symlink() and path.resolve() == path,
                'Geçersiz kaynak dosyası: ' + name)
        require(path.stat().st_size == row['bytes'] and sha(path) == row['sha256'],
                'Kaynak baytları uyuşmuyor: ' + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.absolute()
    require(not out.exists() and not out.is_symlink(), 'Mevcut hedefe yazılmaz: ' + str(out))
    identity = json.loads((HERE / 'SOURCE-IDENTITY.json').read_bytes())
    source = HERE / 'source'
    marker = source / 'SOURCE_REVISION.txt'
    manifest_file = source / 'SOURCE-SHA256.json'
    bundle = HERE / 'history/source.bundle'
    for path in (marker, manifest_file, bundle):
        require(path.is_file() and path.resolve() == path, 'Geçersiz arşiv yolu: ' + str(path))
    manifest = json.loads(manifest_file.read_bytes())
    revision, tree = identity['revision'], identity['tree']
    require(identity['schema'] == manifest['schema'] == 1 and manifest['revision'] == revision and
            all(re.fullmatch('[0-9a-f]{40}', value) for value in (revision, tree)) and
            marker.read_bytes() == (revision + '\n').encode('ascii'), 'Kaynak kimliği uyuşmuyor.')
    require(sha(marker) == identity['source_revision_marker_sha256'] and
            sha(manifest_file) == identity['source_manifest_sha256'], 'Kaynak manifest özeti uyuşmuyor.')
    rows = manifest['files']
    hashes, modes, portable = {}, {}, {}
    for row in rows:
        name = row['path']
        parts = name.split('/')
        require(all(part and part.casefold() not in {'.', '..', '.git'} and
                    not re.search(r'[\x00-\x1f\\:*?"<>|]', part) and not part.endswith((' ', '.'))
                    for part in parts) and name not in hashes and row['mode'] in ('100644', '100755'),
                'Geçersiz kaynak yolu: ' + name)
        for length in range(1, len(parts) + 1):
            relative = '/'.join(parts[:length])
            key = unicodedata.normalize('NFC', relative).casefold()
            require(portable.setdefault(key, relative) == relative, 'Çakışan kaynak yolu: ' + name)
        hashes[name] = row['sha256']
        modes[name] = row['mode']
    snapshot = dict(schema=1, revision=revision, files=hashes)
    encoded = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    require(len(rows) == identity['source_file_count'] and
            hashlib.sha256(encoded).hexdigest() == identity['snapshot_digest'], 'Kaynak envanteri uyuşmuyor.')
    verify_bytes(source, rows)
    require(bundle.stat().st_size == identity['bundle_bytes'] and sha(bundle) == identity['bundle_sha256'],
            'Git bundle SHA-256 uyuşmuyor.')
    out.mkdir(parents=True)
    try:
        out = out.resolve()
        git(out, 'init', '-q', '--object-format=sha1')
        git(out, 'bundle', 'verify', str(bundle))
        git(out, 'fetch', '--quiet', '--no-tags', str(bundle), 'HEAD')
        git(out, '-c', 'core.autocrlf=false', '-c', 'core.hooksPath=' + str(out / '.git/no-hooks'),
            'checkout', '--quiet', '--detach', 'FETCH_HEAD')
        require(git(out, 'rev-parse', 'HEAD').decode().strip() == revision and
                git(out, 'rev-parse', 'HEAD^{tree}').decode().strip() == tree, 'Geri kurulan Git ağacı uyuşmuyor.')
        tracked = {}
        for entry in git(out, 'ls-tree', '-rz', revision).split(b'\0'):
            if entry:
                meta, path = entry.split(b'\t', 1)
                tracked[path.decode('utf-8')] = meta.decode('ascii').split()[0]
        require(tracked == modes, 'Geri kurulan dosya yolları veya Git kipleri uyuşmuyor.')
        verify_bytes(out, rows)
        require(not git(out, 'status', '--porcelain=v1'), 'Geri kurulan Git çalışma ağacı temiz değil.')
        git(out, 'fsck', '--full', '--strict')
    except BaseException:
        shutil.rmtree(out)
        raise
    print(json.dumps(dict(revision=revision, tree=tree, files=len(rows),
                          snapshot_digest=identity['snapshot_digest'], restored_to=str(out)), ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
'''


def git(repository, *args):
    return subprocess.check_output(['git', '-C', str(repository), *args], env=GIT_ENV, stderr=subprocess.PIPE)


def source_identity():
    spec = importlib.util.spec_from_file_location('recovery_source_identity', IDENTITY_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git_tree(repository, revision):
    paths = {}
    portable = {}
    reserved = {'source_revision.txt', 'source-sha256.json'}
    for item in git(repository, 'ls-tree', '-rz', '--full-tree', revision).split(b'\0'):
        if not item:
            continue
        metadata, name = item.split(b'\t', 1)
        mode, kind, _ = metadata.decode('ascii').split()
        path = name.decode('utf-8')
        require(mode in {'100644', '100755'} and kind == 'blob', 'Unsupported source mode: ' + path)
        parts = path.split('/')
        require(parts[0].casefold() not in reserved, 'Reserved source archive path: ' + path)
        for length, part in enumerate(parts, start=1):
            require(part and part.casefold() not in {'.', '..', '.git'} and
                    not re.search(r'[\x00-\x1f\\:*?"<>|]', part) and not part.endswith((' ', '.')) and
                    not re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])', part.split('.')[0]),
                    'Invalid portable source path: ' + path)
            relative = '/'.join(parts[:length])
            key = unicodedata.normalize('NFC', relative).casefold()
            require(portable.setdefault(key, relative) == relative, 'Source path case collision: ' + path)
        paths[path] = mode
    return paths


def require_clean(repository, revision):
    require(Path(os.fsdecode(git(repository, 'rev-parse', '--show-toplevel')).rstrip('\n')).resolve() == repository,
            'Source must be the Git worktree root')
    require(git(repository, 'rev-parse', 'HEAD').decode().strip() == revision, 'Source revision must equal HEAD')
    require(not git(repository, 'status', '--porcelain=v1', '--untracked-files=all'), 'Source worktree must be clean')


def bundle(repository, revision, output, verification_repo):
    # Fix pack settings and discard old representations so a repository repack
    # cannot change this archive. The SHA-1 v2 bundle advertises only HEAD.
    with output.open('wb') as stream:
        stream.write(f'# v2 git bundle\n{revision} HEAD\n\n'.encode('ascii'))
        stream.flush()
        subprocess.run(['git', '-C', str(repository), '-c', 'pack.compression=6',
                        '-c', 'pack.window=10', '-c', 'pack.depth=50', '-c', 'pack.useSparse=false',
                        '-c', 'pack.useBitmaps=false', 'pack-objects', '--stdout', '--revs', '--threads=1',
                        '--no-reuse-object', '--no-reuse-delta'], input=(revision + '\n').encode('ascii'),
                       stdout=stream, stderr=subprocess.PIPE, check=True, env=GIT_ENV)
    subprocess.run(['git', 'init', '--bare', '-q', '--object-format=sha1', str(verification_repo)],
                   check=True, stderr=subprocess.PIPE, env=GIT_ENV)
    git(verification_repo, 'bundle', 'verify', str(output))
    require(git(verification_repo, 'bundle', 'list-heads', str(output)) == f'{revision} HEAD\n'.encode('ascii'),
            'Bundle HEAD does not match source revision')


def zip_info(relative, mode, compression=zipfile.ZIP_DEFLATED):
    info = zipfile.ZipInfo(f'{PREFIX}/{relative}', ZIP_TIME)
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.compress_type = compression
    return info


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def source_archive(repository, revision, output):
    repository = repository.resolve()
    output = output.absolute()
    require(not output.exists() and not output.is_symlink(), 'Output already exists: ' + str(output))
    require(re.fullmatch('[0-9a-f]{40}', revision) is not None, 'Full SHA-1 source revision required')
    require_clean(repository, revision)
    require(git(repository, 'rev-parse', '--is-shallow-repository') == b'false\n', 'Source Git history is shallow')
    tree = git(repository, 'rev-parse', f'{revision}^{{tree}}').decode().strip()
    modes = git_tree(repository, revision)
    identity_helper = source_identity()
    snapshot = identity_helper.source_snapshot(repository)
    require(snapshot['revision'] == revision and snapshot['files'].keys() == modes.keys(),
            'Source snapshot differs from the requested tree')
    release.require_release_header(repository / release.RESOURCE, snapshot)
    file_count = len(modes)
    digest = identity_helper.snapshot_digest(snapshot)
    marker = (revision + '\n').encode('ascii')
    with tempfile.TemporaryDirectory(prefix='lemmylevni-source22-') as directory:
        work = Path(directory)
        history = work / 'source.bundle'
        bundle(repository, revision, history, work / 'empty.git')
        with history.open('rb') as stream:
            bundle_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        staged = work / 'source.zip'
        rows = []
        with zipfile.ZipFile(staged, 'w') as archive:
            for name, expected in snapshot['files'].items():
                file = repository / name
                require(file.is_file() and file.resolve() == file, 'Invalid source file: ' + name)
                data = file.read_bytes()
                require(hashlib.sha256(data).hexdigest() == expected, 'Source bytes changed: ' + name)
                mode = modes[name]
                archive.writestr(zip_info('source/' + name, int(mode[-3:], 8)), data, compresslevel=6)
                rows.append(dict(path=name, sha256=expected, bytes=len(data), mode=mode))
            manifest = json_bytes(dict(schema=1, revision=revision, files=rows))
            identity = dict(schema=1, product_version=VERSION, release_build=RELEASE_BUILD,
                            revision=revision, tree=tree, source_file_count=file_count, snapshot_digest=digest,
                            source_revision_marker_sha256=hashlib.sha256(marker).hexdigest(),
                            source_manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                            bundle_sha256=bundle_sha, bundle_bytes=history.stat().st_size,
                            standalone_bundle=True)
            for name, data in [('source/SOURCE_REVISION.txt', marker), ('source/SOURCE-SHA256.json', manifest),
                               ('SOURCE-IDENTITY.json', json_bytes(identity)), ('README.md', README.encode()),
                               ('restore.py', RESTORE.encode())]:
                archive.writestr(zip_info(name, 0o644), data, compresslevel=6)
            with history.open('rb') as stream, archive.open(zip_info('history/source.bundle', 0o644, zipfile.ZIP_STORED),
                                                           'w', force_zip64=True) as target:
                shutil.copyfileobj(stream, target, 1 << 20)
        require_clean(repository, revision)
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix='.source-archive-', delete=False) as target:
            temporary_output = Path(target.name)
            try:
                with staged.open('rb') as stream:
                    checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
                    stream.seek(0)
                    shutil.copyfileobj(stream, target, 1 << 20)
                target.close()
                os.link(temporary_output, output)
            finally:
                target.close()
                temporary_output.unlink()
    return dict(source_zip=str(output), sha256=checksum, **identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = source_archive(args.repo, args.revision, args.out)
    except subprocess.CalledProcessError as error:
        raise SystemExit((error.stderr or b'').decode(errors='replace').strip() or str(error)) from error
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from error
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
