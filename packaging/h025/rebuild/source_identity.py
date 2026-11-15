"""Git çalışma ağacında ve teslim kaynak arşivinde aynı sürüm kimliğini okur."""
from pathlib import Path
import hashlib
import json
import re
import subprocess


def source_revision(repo: Path) -> str:
    # A source archive has no .git directory. Do not accidentally identify an
    # unrelated parent repository in which the user extracted that archive.
    marker = repo / 'SOURCE_REVISION.txt'
    if (repo / '.git').exists():
        result = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'],
                                capture_output=True, text=True)
        revision = result.stdout.strip() if result.returncode == 0 else ''
    else:
        revision = marker.read_text(encoding='ascii').strip() if marker.is_file() else ''
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise RuntimeError('Kaynak kimliği bulunamadı: geçerli Git ağacı veya SOURCE_REVISION.txt gerekir.')
    return revision


def snapshot_digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def source_snapshot(repo: Path):
    """Verify each source byte against its commit (or portable archive manifest)."""
    repo = repo.resolve()
    revision = source_revision(repo)
    files = {}
    if (repo / '.git').exists():
        entries = subprocess.check_output(['git', '-C', str(repo), 'ls-tree', '-r', '-z', revision])
        for entry in entries.split(b'\0'):
            if not entry:
                continue
            metadata, name = entry.split(b'\t', 1)
            mode, kind, expected = metadata.decode('ascii').split()
            relative = name.decode('utf-8')
            path = repo / relative
            if mode not in ('100644', '100755') or kind != 'blob' or path.is_symlink() or not path.is_file():
                raise RuntimeError('Unsupported or absent committed source: ' + relative)
            data = path.read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
            if blob != expected:
                raise RuntimeError('Source differs from committed bytes: ' + relative)
            files[relative] = hashlib.sha256(data).hexdigest()
    else:
        manifest = json.loads((repo / 'SOURCE-SHA256.json').read_text(encoding='utf-8'))
        if manifest.get('schema') != 1 or manifest.get('revision') != revision:
            raise RuntimeError('Portable source manifest identity mismatch')
        for row in manifest['files']:
            relative = row['path']
            path = repo / relative
            if not path.resolve().is_relative_to(repo) or path.is_symlink() or not path.is_file() or relative in files:
                raise RuntimeError('Invalid portable source path: ' + relative)
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != row['sha256'] or len(data) != row['bytes']:
                raise RuntimeError('Portable source bytes differ: ' + relative)
            files[relative] = digest
    # An extra include can shadow committed code even when git diff is clean.
    extensions = {'.h', '.hpp', '.hxx', '.inl', '.inc', '.hlsli', '.hlsl', '.cpp', '.cc', '.c', '.lib', '.rc', '.def'}
    for directory in ('OptiScaler', 'external', 'third_party'):
        for path in (repo / directory).rglob('*'):
            if path.is_file() and path.suffix.lower() in extensions and path.relative_to(repo).as_posix() not in files:
                raise RuntimeError('Uncommitted build input: ' + path.relative_to(repo).as_posix())
    return dict(schema=1, revision=revision, files=dict(sorted(files.items())))
