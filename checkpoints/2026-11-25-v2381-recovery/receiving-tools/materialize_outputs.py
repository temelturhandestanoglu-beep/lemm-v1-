"""Local-only, byte-preserving receiver for the reviewed private CI output format."""
from __future__ import annotations

import argparse
import base64
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import termios
import tty

from common import (BINARIES, BRANCH, JOB, REPOSITORY, checked_bytes, git_blob,
                    redact_text, regular_file, require, safe_relative, sha, verify_identity)
from transfer import CHUNK_BYTES, MAX_BYTES, recover, validate_context
from tools_transport import ARCHIVE, HALF, PIN

HERE = Path(__file__).resolve().parent
KINDS = ('status', 'build', 'pwsh-0', 'pwsh-1')


def encoded_json(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()


def keep(root, name, data):
    """New files or exact repeat only. No rewriting or receipt normalization."""
    path = Path(root) / safe_relative(name)
    require(path.resolve() == path, 'Linked output path')
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.is_file() and path.read_bytes() == data, 'Existing output bytes differ: ' + name)
        return False
    with path.open('xb') as output:
        output.write(data)
    return True


def decode_file(record):
    require(record.get('encoding') in ('utf-8', 'base64') and type(record.get('content')) is str,
            'Unexpected fetched file encoding')
    require(len(record['content']) <= 2 * 1024 * 1024, 'Fetched file exceeds bound')
    data = (record['content'].encode('utf-8') if record['encoding'] == 'utf-8' else
            base64.b64decode(re.sub(r'\s+', '', record['content']), validate=True))
    require(git_blob(data) == record.get('sha'), 'GitHub file blob identity differs')
    return data


def receipt_ref(kind, context):
    prefix = {'status': 'v2381-recovery-status', 'build': 'v2381-recovery',
              'pwsh-0': 'v2381-pwsh-0', 'pwsh-1': 'v2381-pwsh-1'}[kind]
    return 'refs/heads/build/' + prefix + '-' + context['run_id'] + '-' + context['run_attempt']


class Receiver:
    def __init__(self, root):
        self.root = Path(root).absolute()
        require(self.root.resolve() == self.root, 'Linked receiver directory')
        self.root.mkdir(parents=True, exist_ok=True)
        self.state = None

    def initialize(self, message):
        context, job, receipts = message['context'], message['job'], message['receipts']
        validate_context(context)
        require(job['status'] == 'completed' and job['name'] == JOB and
                str(job['run_id']) == context['run_id'] and str(job['run_attempt']) == context['run_attempt'] and
                job['head_sha'] == context['revision'] and job['head_branch'] == BRANCH and
                type(job['id']) is int and job['id'] > 0, 'Independent job identity differs')
        require(type(receipts) is dict and receipts and set(receipts) <= set(KINDS), 'Unknown output receipts')
        for kind, receipt in receipts.items():
            require(receipt.get('passed') is True and receipt.get('output_ref') == receipt_ref(kind, context) and
                    re.fullmatch('[0-9a-f]{40}', receipt.get('output_commit', '')) and
                    re.fullmatch('[0-9a-f]{64}', receipt.get('sha256', '')) and
                    type(receipt.get('bytes')) is int and 0 < receipt['bytes'] <= MAX_BYTES,
                    'Invalid independent job-log receipt: ' + kind)
            if kind != 'status':
                require(receipt.get('context') == context and
                        re.fullmatch('[0-9a-f]{40}', receipt.get('output_tree', '')) and
                        all(re.fullmatch('[0-9a-f]{64}', receipt.get(key, ''))
                            for key in ('manifest_sha256', 'summary_sha256')) and
                        receipt.get('fragments') == (receipt['bytes'] + CHUNK_BYTES - 1) // CHUNK_BYTES,
                        'Transfer receipt scope differs: ' + kind)
        source_bytes = decode_file(message['source_file'])
        source = json.loads(source_bytes)
        require(source['schema'] == 1 and source['finalized'] is True and
                source['product_version'] == '2.3.8.1' and
                source['product']['revision'] == context['product_revision'], 'Frozen source identity differs')
        selected_job = {key: job[key] for key in
                        ('id', 'run_id', 'run_attempt', 'head_sha', 'head_branch', 'name', 'status', 'conclusion')}
        state = dict(context=context, job=selected_job, receipts=receipts,
                     source_blob=message['source_file']['sha'], source_sha256=sha(source_bytes))
        keep(self.root, 'expected-source.json', source_bytes)
        keep(self.root, 'receipt-context.json', encoded_json(state))
        self.state = state
        return dict(ok=True, initialized=True, kinds=sorted(receipts))

    def accept(self, message):
        require(self.state is not None, 'Receiver is not initialized')
        kind, name = message['kind'], message['path']
        require(kind in self.state['receipts'], 'Unreceipted output kind')
        receipt = self.state['receipts'][kind]
        require(message['commit'] == receipt['output_commit'], 'Mutable or different output commit')
        raw = decode_file(message)
        if name == 'manifest.json' and kind != 'status':
            require(len(raw) <= 256 * 1024 and sha(raw) == receipt['manifest_sha256'],
                    'Manifest differs from independent job-log receipt')
            manifest = json.loads(raw)
            require(manifest.get('schema') == 1 and manifest.get('context') == self.state['context'] and
                    manifest.get('bytes') == receipt['bytes'] and manifest.get('sha256') == receipt['sha256'] and
                    manifest.get('chunk_bytes') == CHUNK_BYTES and
                    type(manifest.get('parts')) is list and len(manifest['parts']) == receipt['fragments'],
                    'Manifest archive or context differs')
            for index, row in enumerate(manifest['parts']):
                require(row.get('path') == f'payload/{index:04d}.bin' and row.get('offset') == index * CHUNK_BYTES and
                        row.get('bytes') == min(CHUNK_BYTES, receipt['bytes'] - index * CHUNK_BYTES),
                        'Manifest fragment order differs')
        elif name == 'summary.json':
            expected = receipt['sha256'] if kind == 'status' else receipt['summary_sha256']
            require(len(raw) <= 64 * 1024 and sha(raw) == expected, 'Summary differs from job-log receipt')
            if kind == 'status':
                require(len(raw) == receipt['bytes'], 'Status size differs')
            json.loads(raw)
        else:
            require(kind != 'status' and re.fullmatch(r'payload/[0-9]{4}\.bin', name), 'Unexpected output file')
            manifest = json.loads(regular_file(self.root, f'downloads/{kind}/manifest.json').read_bytes())
            index = int(name[8:12])
            require(index < len(manifest['parts']), 'Unlisted fragment')
            row = manifest['parts'][index]
            require(row['path'] == name and row['git_blob'] == message['sha'], 'Fragment blob or path differs')
            checked_bytes(raw, row, name)
        created = keep(self.root, f'downloads/{kind}/{name}', raw)
        return dict(ok=True, kind=kind, path=name, bytes=len(raw), created=created)

    def missing(self, kind):
        require(self.state is not None and kind in self.state['receipts'] and kind != 'status',
                'Unknown fragment request')
        manifest = json.loads(regular_file(self.root, f'downloads/{kind}/manifest.json').read_bytes())
        missing = []
        for row in manifest['parts']:
            path = self.root / 'downloads' / kind / row['path']
            if not path.exists():
                missing.append(row['path'])
            else:
                raw = regular_file(self.root, f'downloads/{kind}/' + row['path']).read_bytes()
                checked_bytes(raw, row, row['path'])
                require(git_blob(raw) == row['git_blob'], 'Existing fragment blob differs')
        return dict(ok=True, kind=kind, missing=missing)


def recover_kind(root, state, kind):
    receipt = state['receipts'][kind]
    directory = root / 'downloads' / kind
    raw_manifest = regular_file(directory, 'manifest.json').read_bytes()
    raw_summary = regular_file(directory, 'summary.json').read_bytes()
    require(sha(raw_manifest) == receipt['manifest_sha256'] and sha(raw_summary) == receipt['summary_sha256'],
            'Downloaded metadata changed')
    manifest = json.loads(raw_manifest)
    parts = [regular_file(directory, row['path']).read_bytes() for row in manifest['parts']]
    output = io.BytesIO()
    result = recover(manifest, parts, state['context'], receipt['bytes'], receipt['sha256'], output)
    raw = output.getvalue()
    keep(root, 'archives/' + ('build-output.tar.gz' if kind == 'build' else kind + '.slice'), raw)
    return raw, json.loads(raw_summary), result


def read_build_archive(raw, summary, expected_source):
    """Validate every tar member before creating any extracted file."""
    members, paths, total = {}, set(), 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for info in archive:
            name = safe_relative(info.name)
            require(info.isfile() and not info.islnk() and not info.issym(), 'Non-regular build archive member')
            require(name in ('summary.json', 'source-specification.json', 'evidence-inventory.json') or
                    name.startswith(('evidence/', 'binaries/')), 'Unexpected build archive root')
            require(name.casefold() not in paths and not any(
                name.casefold().startswith(path + '/') or path.startswith(name.casefold() + '/') for path in paths),
                'Duplicate or conflicting archive member')
            total += info.size
            require(0 <= info.size <= 128 * 1024**2 and total <= 512 * 1024**2 and len(paths) < 50000,
                    'Expanded build archive exceeds bound')
            paths.add(name.casefold())
            members[name] = archive.extractfile(info).read()
            require(len(members[name]) == info.size, 'Truncated archive member')
    inner = json.loads(members['summary.json'])
    require(inner == {key: value for key, value in summary.items() if key != 'archive'}, 'Inner summary differs')
    checked_bytes(raw, summary['archive'], 'Build archive')
    require(json.loads(members['source-specification.json']) == expected_source, 'Archived frozen source differs')
    inventory = json.loads(members.get('evidence-inventory.json', b'[]'))
    expected = {'summary.json', 'source-specification.json'}
    if 'evidence-inventory.json' in members:
        expected.add('evidence-inventory.json')
    for row in inventory:
        require(row['path'].startswith('evidence/') and row['path'] not in expected, 'Duplicate evidence inventory')
        checked_bytes(members[row['path']], row, row['path'])
        if (summary['passed'] is True and row['path'].endswith('.json') and
                row['path'].startswith(('evidence/build/', 'evidence/package-sources/'))):
            require(row['normalized_or_redacted'] is False and row['original_bytes'] == row['bytes'] and
                    row['original_sha256'] == row['sha256'], 'Package build evidence was transformed')
        expected.add(row['path'])
    require(len(inventory) == summary['evidence_files'], 'Evidence inventory count differs')
    for role, record in summary['native_binaries'].items():
        require(role in BINARIES and record['path'] == 'binaries/' + role + '/' + BINARIES[role][0],
                'Unexpected native binary')
        checked_bytes(members[record['path']], record, role)
        expected.add(record['path'])
    require(set(members) == expected, 'Unlisted or missing archive members')
    return members


def merge_build(root, members, spec):
    """Restore the original build-relative layout, preserving every receipt byte."""
    from pipeline import validate_build
    mapped = {}
    for name, data in members.items():
        if name.startswith(('evidence/build/', 'evidence/package-sources/')):
            target = name[len('evidence/'):]
        elif name.startswith('binaries/'):
            target = 'build/' + name[len('binaries/'):]
        else:
            continue
        require(target not in mapped, 'Build destination collision')
        keep(root, target, data)
        mapped[target] = dict(bytes=len(data), sha256=sha(data), archive_member=name)
    acceptance = validate_build(root, spec)
    return dict(acceptance=acceptance, files=mapped)


def materialize(root, source_repo):
    root = Path(root).resolve()
    state = json.loads(regular_file(root, 'receipt-context.json').read_bytes())
    validate_context(state['context'])
    spec_bytes = regular_file(root, 'expected-source.json').read_bytes()
    require(sha(spec_bytes) == state['source_sha256'] and git_blob(spec_bytes) == state['source_blob'],
            'Local frozen source record changed')
    spec = json.loads(spec_bytes)
    source = verify_identity(source_repo, spec['product'])
    result = dict(context=state['context'], source=source, build_ready=False, powershell_ready=False,
                  physical_gpu_executed=False, game_executed=False)
    if 'status' in state['receipts']:
        raw = regular_file(root, 'downloads/status/summary.json').read_bytes()
        checked_bytes(raw, state['receipts']['status'], 'Job status')
        result['status'] = json.loads(raw)
    if 'build' in state['receipts']:
        raw, summary, transport = recover_kind(root, state, 'build')
        members = read_build_archive(raw, summary, spec)
        for name, data in members.items():
            keep(root, 'extracted/' + name, data)
        result.update(transport=transport, build_summary=summary)
        if summary['passed'] is True:
            require(set(summary['native_binaries']) == set(BINARIES), 'Complete seven-role build is required')
            result['build'] = merge_build(root, members, spec)
            result['build_ready'] = True
    if all(kind in state['receipts'] for kind in ('pwsh-0', 'pwsh-1')):
        slices = []
        for index in range(2):
            raw, summary, _ = recover_kind(root, state, 'pwsh-' + str(index))
            require(summary['schema'] == 1 and summary['passed'] is True and
                    summary['artifact'] == 'powershell-7.4.6-linux-x64' and
                    summary['payload_format'] == 'original-tar-slice' and summary['index'] == index and
                    summary['parts'] == 2 and summary['original_archive'] == dict(name=ARCHIVE, **PIN) and
                    summary['product_revision'] == state['context']['product_revision'] and
                    summary['slice']['offset'] == index * HALF and
                    len(raw) == min(HALF, PIN['bytes'] - index * HALF), 'Pinned PowerShell slice identity differs')
            checked_bytes(raw, summary['slice'], 'PowerShell slice')
            slices.append(raw)
        archive = checked_bytes(b''.join(slices), PIN, ARCHIVE)
        keep(root, 'archives/' + ARCHIVE, archive)
        result['powershell_ready'] = True
        result['powershell_archive'] = dict(path=str(root / 'archives' / ARCHIVE), **PIN)
    keep(root, 'materialization-receipt.json', encoded_json(result))
    return result


def extract_powershell(root):
    root = Path(root).resolve()
    raw = checked_bytes(regular_file(root, 'archives/' + ARCHIVE).read_bytes(), PIN, ARCHIVE)
    destination = root / 'pwsh'
    require(not destination.exists() and not destination.is_symlink(), 'PowerShell extraction must be new')
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        members, names, size = [], set(), 0
        for member in archive:
            name = member.name
            while name.startswith('./'):
                name = name[2:]
            name = name.rstrip('/')
            if name in ('', '.') and member.isdir():
                continue
            safe_relative(name)
            require(name.casefold() not in names and len(names) < 50000, 'Duplicate PowerShell archive member')
            require(member.isfile() or member.isdir() or member.issym() or member.islnk(),
                    'Special PowerShell archive member')
            size += member.size
            require(0 <= member.size <= 128 * 1024**2 and size <= 1024**3, 'Expanded PowerShell archive exceeds bound')
            # Validate once before writing and again during extraction, when
            # earlier internal links exist. The pinned archive is unchanged.
            tarfile.data_filter(member, str(destination))
            names.add(name.casefold())
            members.append(member)
        destination.mkdir()
        archive.extractall(destination, members=members, filter='data')
    executable = regular_file(destination, 'pwsh')
    # The pinned official archive ships pwsh without its executable bit.
    # This changes local permissions only, after archive identity validation.
    if not executable.stat().st_mode & 0o111:
        executable.chmod(0o755)
    require(executable.stat().st_mode & 0o111, 'Pinned PowerShell executable lost executable mode')
    result = dict(passed=True, archive=dict(name=ARCHIVE, **PIN), executable=str(executable),
                  executable_sha256=sha(executable.read_bytes()), members=len(members), expanded_bytes=size)
    keep(root, 'powershell-extraction-receipt.json', encoded_json(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    receiver = sub.add_parser('receive')
    receiver.add_argument('--out', type=Path, required=True)
    materializer = sub.add_parser('materialize')
    materializer.add_argument('--root', type=Path, required=True)
    materializer.add_argument('--source-repo', type=Path, required=True)
    extractor = sub.add_parser('extract-pwsh')
    extractor.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'extract-pwsh':
        print(json.dumps(extract_powershell(args.root), sort_keys=True), flush=True)
        return 0
    if args.command == 'materialize':
        result = materialize(args.root, args.source_repo)
        print(json.dumps({key: result[key] for key in ('build_ready', 'powershell_ready')}), flush=True)
        return 0
    require(args.out.absolute().is_relative_to(HERE / 'recovered-runs'), 'Receiver output is outside reviewed scratch')
    instance = Receiver(args.out)
    original = termios.tcgetattr(sys.stdin.fileno()) if sys.stdin.isatty() else None
    try:
        if original is not None:
            tty.setraw(sys.stdin.fileno())
        print('{"ok": true, "ready": true}', flush=True)
        while True:
            line = sys.stdin.buffer.readline(2 * 1024 * 1024 + 1)
            if not line:
                break
            require(len(line) <= 2 * 1024 * 1024 and line.endswith(b'\n'), 'Receiver line exceeds bound')
            try:
                message = json.loads(line)
                if message['op'] == 'close':
                    print('{"ok": true, "closed": true}', flush=True)
                    break
                if message['op'] == 'init':
                    result = instance.initialize(message)
                elif message['op'] == 'file':
                    result = instance.accept(message)
                elif message['op'] == 'missing':
                    result = instance.missing(message['kind'])
                else:
                    raise ValueError('Unknown receiver operation')
                print(json.dumps(result, sort_keys=True), flush=True)
            except (ValueError, OSError, KeyError, TypeError) as error:
                print(json.dumps(dict(ok=False, error=redact_text(type(error).__name__ + ': ' + str(error)))), flush=True)
    finally:
        if original is not None:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSANOW, original)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
