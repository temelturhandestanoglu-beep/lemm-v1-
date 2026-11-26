"""Small, fail-closed primitives shared by the private recovery build controls."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


REPOSITORY = 'temelturhandestanoglu-beep/lemm-v1-'
BRANCH = 'work/v2382-fixes-20261125'
JOB = 'product-build'
BASE_REVISION = 'db4365a4acaaeae8f4da425e7565c6e4b5c79420'
PREVIOUS_REVISION = 'b3327ed3adf1a177d1e7f2fe4b363a048979b1f5'
PRODUCT_VERSION = '2.3.8.2'
SHALLOW_BOUNDARY = '53b9e562554b82da8e551e7a71b0ae05b99b976a'
IDENTITY_FIELDS = ('revision', 'tree', 'tracked_files', 'file_content_bytes', 'canonical_manifest_sha256')
BINARIES = {
    'core': ('OptiScaler.dll', 'x64'),
    'nr': ('MochizukiNrRuntime.dll', 'x64'),
    'host': ('OptiScalerDx9Host.exe', 'x64'),
    'dxgi': ('dxgi.dll', 'x86'),
    'd3d9': ('d3d9.dll', 'x86'),
    'opengl32': ('opengl32.dll', 'x86'),
    'daniel-carrier': ('amd_fidelityfx_dx12.dll', 'x64'),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_spec(spec):
    require(isinstance(spec, dict) and spec.get('schema') == 1 and spec.get('finalized') is True,
            'Reviewed, finalized product specification is required')
    require(spec.get('product_version') == PRODUCT_VERSION and
            spec.get('build_script') == 'packaging/v2382/build-product.sh' and
            spec.get('cpu_workflow') == '.github/workflows/birim-testleri.yml',
            'Product version or build entry point differs')
    for name in ('base', 'previous_product', 'product'):
        identity = spec.get(name)
        require(isinstance(identity, dict), 'Missing source identity: ' + name)
        for key in ('revision', 'tree', 'canonical_manifest_sha256'):
            size = 64 if key == 'canonical_manifest_sha256' else 40
            require(isinstance(identity.get(key), str) and
                    re.fullmatch('[0-9a-f]{' + str(size) + '}', identity[key]),
                    'Invalid source identity: ' + name + '.' + key)
        for key in ('tracked_files', 'file_content_bytes'):
            require(type(identity.get(key)) is int and identity[key] > 0,
                    'Invalid source count: ' + name + '.' + key)
    require(spec['base']['revision'] == BASE_REVISION and
            spec['previous_product']['revision'] == PREVIOUS_REVISION,
            'Pinned assembly base or previous product differs')
    require(spec['product']['revision'] != PREVIOUS_REVISION and
            spec['product']['tree'] != spec['previous_product']['tree'],
            'A new product commit with actual source changes is required')
    for field in ('build_script_sha256', 'cpu_workflow_sha256'):
        require(isinstance(spec.get(field), str) and re.fullmatch('[0-9a-f]{64}', spec[field]),
                'Missing frozen entry point hash: ' + field)
    require(type(spec.get('expected_cpu_groups')) is int and spec['expected_cpu_groups'] > 0,
            'Actual current CPU groups are required')
    delta = spec.get('delta')
    require(isinstance(delta, dict) and delta.get('name') == 'target-after-v238.bundle' and
            delta.get('ref') == 'HEAD' and isinstance(delta.get('parts'), list) and delta['parts'] and
            type(delta.get('bytes')) is int and 0 < delta['bytes'] <= 16 * 1024 * 1024 and
            isinstance(delta.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', delta['sha256']),
            'A bounded, hash-bound source delta is required')
    return spec


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()


def safe_relative(name):
    require(type(name) is str and name and not name.startswith('/'), 'Unsafe relative path')
    require(all(part not in ('', '.', '..', '.git') for part in name.split('/')) and
            not re.search(r'[\x00-\x1f\\:]', name), 'Unsafe relative path: ' + name)
    require(PurePosixPath(name).as_posix() == name, 'Noncanonical relative path')
    return name


def regular_file(root, name):
    root = Path(root).resolve()
    path = root / safe_relative(name)
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            'Missing or linked file: ' + name)
    return path


def checked_bytes(data, expected, label):
    require(type(expected.get('bytes')) is int and expected['bytes'] >= 0 and
            len(data) == expected['bytes'] and sha(data) == expected['sha256'],
            'Byte identity differs: ' + label)
    return data


def materialize_bundle(root, record, output):
    output = Path(output)
    require(not output.exists() and not output.is_symlink(), 'Bundle output already exists')
    require(record['name'] == output.name and record['ref'] == 'HEAD' and record['parts'],
            'Unexpected bundle name or ref')
    require(record['bytes'] <= 16 * 1024 * 1024, 'Source bundle exceeds the reviewed bound')
    blocks = []
    for index, part in enumerate(record['parts']):
        name = f'part-{index:03d}.b64'
        require(part['path'] == name, 'Unexpected bundle fragment order')
        encoded = checked_bytes(regular_file(root, name).read_bytes(), part['encoded'], name)
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, base64.binascii.Error) as error:
            raise ValueError('Invalid source fragment encoding') from error
        blocks.append(checked_bytes(decoded, part['decoded'], name))
    data = checked_bytes(b''.join(blocks), record, output.name)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as stream:
        stream.write(data)
    return output


def public_env():
    # The compiler, tests and downloads never receive workflow credentials.
    result = {k: v for k, v in os.environ.items()
              if not k.startswith('GIT_') and not re.search(r'(TOKEN|SECRET|PASSWORD|AUTHORIZATION)', k, re.I)}
    result.update(GIT_NO_REPLACE_OBJECTS='1', GIT_CONFIG_NOSYSTEM='1',
                  GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS='0', PYTHONDONTWRITEBYTECODE='1')
    return result


def git(repo, *arguments):
    try:
        return subprocess.check_output(
            ['git', '-C', str(repo), '-c', 'core.autocrlf=false', '-c', 'core.filemode=true',
             '-c', 'core.hooksPath=' + os.devnull, *arguments], env=public_env(), stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as error:
        # Keep the complete diagnostic in the phase log, including strict
        # integrity failures. Do not expose command arguments or credentials.
        if error.output:
            print(redact_text(error.output.decode('utf-8', errors='replace')), file=sys.stderr, end='')
        raise ValueError('Git ' + str(arguments[0]) + ' failed (exit ' + str(error.returncode) +
                         '); diagnostic output written above') from None


def source_identity(repo):
    repo = Path(repo).resolve()
    require(Path(os.fsdecode(git(repo, 'rev-parse', '--show-toplevel')).strip()).resolve() == repo,
            'Expected source repository root')
    require(not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Source is not clean')
    revision = git(repo, 'rev-parse', 'HEAD').decode('ascii').strip()
    files, total = {}, 0
    for entry in git(repo, 'ls-tree', '-rz', '--full-tree', 'HEAD').split(b'\0'):
        if not entry:
            continue
        metadata, encoded = entry.split(b'\t', 1)
        mode, kind, blob = metadata.decode('ascii').split()
        name = encoded.decode('utf-8')
        require(kind == 'blob' and mode in ('100644', '100755'), 'Unsupported source entry: ' + name)
        path = regular_file(repo, name)
        data = path.read_bytes()
        require(git_blob(data) == blob, 'Source differs from Git: ' + name)
        require(bool(path.stat().st_mode & 0o111) == (mode == '100755'), 'Source mode differs: ' + name)
        files[name] = sha(data)
        total += len(data)
    canonical = json.dumps({'schema': 1, 'revision': revision, 'files': files}, sort_keys=True,
                           ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return dict(revision=revision, tree=git(repo, 'rev-parse', 'HEAD^{tree}').decode('ascii').strip(),
                tracked_files=len(files), file_content_bytes=total, canonical_manifest_sha256=sha(canonical),
                history_shallow=git(repo, 'rev-parse', '--is-shallow-repository').strip() == b'true',
                reachable_commits=int(git(repo, 'rev-list', '--count', 'HEAD')))


def verify_identity(repo, expected):
    actual = source_identity(repo)
    for field in IDENTITY_FIELDS:
        require(actual[field] == expected[field], 'Source identity differs: ' + field)
    if actual['history_shallow']:
        path = Path(os.fsdecode(git(repo, 'rev-parse', '--git-path', 'shallow')).strip())
        if not path.is_absolute():
            path = Path(repo) / path
        require(path.read_text(encoding='ascii') == SHALLOW_BOUNDARY + '\n', 'Unexpected shallow boundary')
    return actual


def redact_text(value, secrets=()):
    text = str(value)
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[REDACTED]')
    text = re.sub(r'(?im)(authorization\s*[:=]\s*)(?:bearer\s+|basic\s+)?[^\r\n]+',
                  r'\1[REDACTED]', text)
    text = re.sub(r'(?im)(\b[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD)\s*[:=]\s*)[^\s,;]+',
                  r'\1[REDACTED]', text)
    text = re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b', '[REDACTED]', text)
    # Public version URLs are retained; redirect query strings and URL credentials are discarded.
    text = re.sub(r'(https?://)[^/\s:@]+:[^/\s@]+@', r'\1[REDACTED]@', text)
    text = re.sub(r'(https?://[^\s<>"\'?#]+)[?#][^\s<>"\']*', r'\1[QUERY_REMOVED]', text)
    return text


def sanitize_json(value, secrets=()):
    if isinstance(value, dict):
        return {key: sanitize_json(item, secrets) for key, item in value.items()
                if not re.fullmatch(r'(resolved_url|authorization|github_token|gh_token|access_token|'
                                    r'refresh_token|id_token|client_secret|api_key|password|secret)', key, re.I)
                and not (key.lower() == 'token' and isinstance(item, str))}
    if isinstance(value, list):
        return [sanitize_json(item, secrets) for item in value]
    return redact_text(value, secrets) if isinstance(value, str) else value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(sanitize_json(value), indent=2, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write(raw)
    temporary.replace(path)
    return raw
