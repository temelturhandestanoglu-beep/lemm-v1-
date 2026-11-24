#!/usr/bin/env python3
"""Restore an exact source delta on a verified, complete-history base checkout."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
GIT_ENV = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
GIT_ENV.update(GIT_NO_REPLACE_OBJECTS='1', GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS='0')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(repo, *arguments):
    result = subprocess.run(
        ['git', '-C', str(repo), '-c', 'core.autocrlf=false', '-c', 'core.filemode=true',
         '-c', 'core.hooksPath=' + os.devnull, *arguments],
        env=GIT_ENV, check=True, capture_output=True)
    return result.stdout


def digest_record(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def checked_bytes(data, expected, label):
    require(digest_record(data) == {'bytes': expected['bytes'], 'sha256': expected['sha256']},
            'Size or SHA-256 differs: ' + label)
    return data


def inspect_source(repo, allow_shallow=False):
    """Verify every tracked file against its Git blob; preserve the established canonical format."""
    repo = Path(repo).resolve()
    require(Path(os.fsdecode(git(repo, 'rev-parse', '--show-toplevel')).strip()).resolve() == repo,
            'Expected the root of a source checkout')
    shallow = git(repo, 'rev-parse', '--is-shallow-repository').strip() == b'true'
    require(allow_shallow or not shallow,
            'Complete history is required unless --allow-shallow-base is explicit')
    require(git(repo, 'rev-parse', '--show-object-format').strip() == b'sha1',
            'Expected the pinned SHA-1 Git object format')
    revision = git(repo, 'rev-parse', 'HEAD').decode('ascii').strip()
    tree = git(repo, 'rev-parse', 'HEAD^{tree}').decode('ascii').strip()
    require(not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'),
            'Source checkout is not clean')
    files, content_bytes = {}, 0
    for entry in git(repo, 'ls-tree', '-rz', '--full-tree', 'HEAD').split(b'\0'):
        if not entry:
            continue
        metadata, encoded_name = entry.split(b'\t', 1)
        mode, kind, blob = metadata.decode('ascii').split()
        name = encoded_name.decode('utf-8')
        path = repo / name
        require(kind == 'blob' and mode in ('100644', '100755'),
                'Unsupported source entry: ' + name)
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(repo),
                'Missing or linked source file: ' + name)
        data = path.read_bytes()
        blob_digest = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
        require(blob_digest == blob, 'Source bytes differ from Git: ' + name)
        require(bool(path.stat().st_mode & 0o111) == (mode == '100755'),
                'Source executable mode differs: ' + name)
        files[name] = hashlib.sha256(data).hexdigest()
        content_bytes += len(data)
    canonical = json.dumps({'schema': 1, 'revision': revision, 'files': files},
                           sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return {'revision': revision, 'tree': tree, 'tracked_files': len(files),
            'file_content_bytes': content_bytes,
            'canonical_manifest_sha256': hashlib.sha256(canonical).hexdigest(),
            'history_shallow': shallow,
            'reachable_commits': int(git(repo, 'rev-list', '--count', 'HEAD'))}


def verify_source(repo, expected, compatibility=None, role='base', allow_shallow=False):
    actual = inspect_source(repo, allow_shallow=allow_shallow)
    chosen = dict(expected)
    if actual['history_shallow']:
        require(compatibility is not None, 'This checkpoint does not specify shallow compatibility')
        shallow_path = Path(os.fsdecode(git(repo, 'rev-parse', '--git-path', 'shallow')).strip())
        if not shallow_path.is_absolute():
            shallow_path = Path(repo) / shallow_path
        require(shallow_path.read_text(encoding='ascii') == compatibility['boundary'] + '\n',
                'Shallow history boundary differs from the previous checkpoint')
        chosen['history_shallow'] = True
        chosen['reachable_commits'] = compatibility[role + '_reachable_commits']
    require(actual == chosen, 'Source identity differs: ' + json.dumps(actual, sort_keys=True))
    return actual


def materialize_bundle(checkpoint, record, bundle):
    require(record['name'] == bundle.name and record['ref'] == 'HEAD',
            'Unexpected bundle name or ref')
    require(record['parts'], 'Empty bundle part inventory')
    with bundle.open('xb') as stream:
        for index, part in enumerate(record['parts']):
            name = f'part-{index:03d}.b64'
            require(part['path'] == name, 'Unexpected bundle part or order')
            path = checkpoint / name
            require(path.is_file() and not path.is_symlink(), 'Missing or linked bundle part: ' + name)
            encoded = checked_bytes(path.read_bytes(), part['encoded'], name)
            decoded = base64.b64decode(encoded, validate=True)
            stream.write(checked_bytes(decoded, part['decoded'], name))
    checked_bytes(bundle.read_bytes(), record, bundle.name)


def require_new_output(out, *protected):
    chosen = Path(out).absolute()
    require(not chosen.exists() and not chosen.is_symlink(), 'Output must be a new directory')
    out = chosen.resolve()
    for root in protected:
        require(not out.is_relative_to(Path(root).resolve()), 'Output must be outside the source and checkpoint')
    return out


def restore(base, out, checkpoint=HERE, allow_shallow=False):
    base, checkpoint = Path(base).resolve(), Path(checkpoint).resolve()
    out = require_new_output(out, base, checkpoint)
    manifest = json.loads((checkpoint / 'manifest.json').read_text(encoding='utf-8'))
    require(manifest['schema'] == 1 and manifest['finalized'] is True,
            'A finalized checkpoint manifest is required')
    for identity in (manifest['base'], manifest['product']):
        require(all(re.fullmatch('[0-9a-f]{40}', identity[key] or '') for key in ('revision', 'tree')),
                'Invalid pinned source identity')
    compatibility = manifest.get('shallow_compatibility')
    before = verify_source(base, manifest['base'], compatibility, allow_shallow=allow_shallow)
    git(base, 'fsck', '--full', '--strict')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='restore-source-delta-', dir=out.parent) as directory:
        work = Path(directory)
        bundle = work / 'after-v237.bundle'
        materialize_bundle(checkpoint, manifest['delta'], bundle)
        restored = work / 'source'
        restored.mkdir()
        git(restored, 'init', '--quiet', '--object-format=sha1')
        # Fetch copies the reachable objects; no alternates, hard links, or retained origin are created.
        shallow_arguments = ('--update-shallow',) if before['history_shallow'] else ()
        git(restored, '-c', 'protocol.file.allow=always', 'fetch', '--quiet', '--no-tags',
            '--no-recurse-submodules', *shallow_arguments, str(base), before['revision'])
        git(restored, 'checkout', '--quiet', '--detach', 'FETCH_HEAD')
        git(restored, 'bundle', 'verify', str(bundle))
        heads = git(restored, 'bundle', 'list-heads', str(bundle)).decode('ascii').splitlines()
        require(heads == [manifest['product']['revision'] + ' HEAD'], 'Bundle advertises an unexpected target')
        git(restored, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', str(bundle), 'HEAD')
        git(restored, 'checkout', '--quiet', '--detach', 'FETCH_HEAD')
        git(restored, 'merge-base', '--is-ancestor', before['revision'], 'HEAD')
        after = verify_source(restored, manifest['product'], compatibility, role='product',
                              allow_shallow=allow_shallow)
        require(after['history_shallow'] == before['history_shallow'], 'History mode changed unexpectedly')
        git(restored, 'fsck', '--full', '--strict')
        require(not (restored / '.git/objects/info/alternates').exists(), 'Restored objects are not standalone')
        require(git(base, 'rev-parse', 'HEAD').decode('ascii').strip() == before['revision'] and
                not git(base, 'status', '--porcelain=v1', '--untracked-files=all'),
                'Base checkout changed during restoration')
        require(not out.exists() and not out.is_symlink(), 'Output appeared during restoration')
        restored.rename(out)
    return {'schema': 1, 'passed': True, 'source': str(out), 'product': after,
            'base_verified': before, 'git_fsck_full_strict': True,
            'all_tracked_bytes_and_modes_verified': True, 'standalone_objects': True,
            'full_history': not after['history_shallow']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-repo', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--allow-shallow-base', action='store_true',
                        help='Accept only the pinned previous-checkpoint boundary; preserves its partial history')
    arguments = parser.parse_args()
    print(json.dumps(restore(arguments.base_repo, arguments.out,
                             allow_shallow=arguments.allow_shallow_base), indent=2))


if __name__ == '__main__':
    main()

