#!/usr/bin/env python3
"""Apply the hash-bound 1.04 rc1 unreleased development delta to the exact preceding verified development source."""
from pathlib import Path
import argparse
import json
import os
import re
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import git, materialize_bundle, require, verify_identity, write_json

BASE_REVISION = '22987b6ece6f3682afacdbfeeead997368ae122e'
TARGET_REVISION = '1eb4c77e1252eed6b360142b54aef11b9c1fcfca'
PARENT_CONTROL_COMMIT = '29730611298d7d08a09a5f8a629b6581b159b4bc'
PARENT_CONTROL_TREE = '648e7bf2ecc8552ee6a20588d3fdd5104f14b152'
RAW_PART_BYTES = 8192
MAX_BUNDLE_BYTES = 16 * 1024 * 1024


def validate_recovery_spec(spec):
    require(isinstance(spec, dict) and spec.get('schema') == 1 and spec.get('finalized') is True and
            spec.get('product_version') == '1.04' and spec.get('release_build') == 'rc1' and
            spec.get('release_channel') == 'development' and spec.get('delivery_blocked') is True,
            'Frozen 1.04 rc1 unreleased development recovery specification is required')
    require(TARGET_REVISION is not None and spec['previous_product']['revision'] == BASE_REVISION and
            spec['product']['revision'] == TARGET_REVISION,
            'Exact preceding 1.04 work base and frozen 1.04 target revisions are required')
    require(spec.get('parent_control_commit') == PARENT_CONTROL_COMMIT and
            spec.get('parent_control_tree') == PARENT_CONTROL_TREE and
            spec.get('preserve_parent_control_tree') is True,
            'The complete preceding checkpoint/delivery tree must be retained')
    require(spec.get('build_script') == 'packaging/v104/build-product.sh' and
            spec.get('cpu_workflow') == '.github/workflows/birim-testleri.yml' and
            spec.get('expected_cpu_groups') == 45,
            'Frozen unreleased development build/workflow entry points differ')
    for key in ('previous_product', 'product'):
        identity = spec[key]
        require(isinstance(identity, dict), 'Missing source identity: ' + key)
        for field in ('revision', 'tree', 'canonical_manifest_sha256'):
            length = 64 if field == 'canonical_manifest_sha256' else 40
            require(isinstance(identity.get(field), str) and
                    re.fullmatch('[0-9a-f]{' + str(length) + '}', identity[field]),
                    'Invalid source identity: ' + key + '.' + field)
        require(identity.get('history_shallow') is False and
                type(identity.get('reachable_commits')) is int and identity['reachable_commits'] > 0,
                'Complete source history is required: ' + key)
        require(type(identity.get('tracked_files')) is int and identity['tracked_files'] > 0 and
                type(identity.get('file_content_bytes')) is int and identity['file_content_bytes'] > 0,
                'Positive tracked source file/byte counts are required: ' + key)
    for field in ('build_script_sha256', 'cpu_workflow_sha256'):
        require(isinstance(spec.get(field), str) and re.fullmatch('[0-9a-f]{64}', spec[field]),
                'Missing frozen entry point hash: ' + field)
    delta = spec['delta']
    require(delta.get('name') == 'work-1.04-after-22987b6.bundle' and delta.get('ref') == 'HEAD' and
            type(delta.get('bytes')) is int and 0 < delta['bytes'] <= MAX_BUNDLE_BYTES and
            delta.get('raw_part_bytes') == RAW_PART_BYTES and isinstance(delta.get('parts'), list),
            'A bounded 8192-byte-fragment source delta is required')
    require(isinstance(delta.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', delta['sha256']),
            'Invalid source delta SHA256')
    require(len(delta['parts']) == (delta['bytes'] + RAW_PART_BYTES - 1) // RAW_PART_BYTES,
            'Source fragment count differs from the complete delta')
    for index, part in enumerate(delta['parts']):
        remaining = delta['bytes'] - index * RAW_PART_BYTES
        size = min(RAW_PART_BYTES, remaining)
        require(part.get('path') == f'part-{index:03d}.b64' and
                type(part['decoded'].get('bytes')) is int and
                type(part['encoded'].get('bytes')) is int and
                part['decoded'].get('bytes') == size and
                part['encoded'].get('bytes') == 4 * ((size + 2) // 3),
                'Fragment order or encoded/decoded byte count differs')
        for encoding in ('encoded', 'decoded'):
            require(isinstance(part[encoding].get('sha256'), str) and
                    re.fullmatch('[0-9a-f]{64}', part[encoding]['sha256']),
                    'Invalid fragment ' + encoding + ' SHA256')
    return spec


def verify_full_history(repo, expected):
    require(expected.get('history_shallow') is False and
            type(expected.get('reachable_commits')) is int and expected['reachable_commits'] > 0,
            'Full history and a reachable commit count are required in the specification')
    actual = verify_identity(repo, expected)
    require(actual['history_shallow'] is False and actual['reachable_commits'] == expected['reachable_commits'],
            'Source history differs from the complete frozen history')
    return actual


def receipt_destination(path, repo):
    # Reject linked directories as well as a link in the final component.
    # Resolve before testing containment, including paths containing "..".
    path = path.absolute()
    parent = path.parent.resolve()
    require(parent == path.parent and not path.is_symlink(), 'Receipt path must not contain links or aliases')
    destination = parent / path.name
    require(not destination.is_relative_to(repo), 'Recovery receipt must stay outside the clean source')
    require(not destination.exists(), 'Receipt must be a new path')
    return destination


def publish_receipt(path, report, repo):
    path.parent.mkdir(parents=True, exist_ok=True)
    path = receipt_destination(path, repo)
    # Publish complete bytes without a replace operation. A concurrent writer
    # that won this path keeps its receipt, even between the check and link.
    with tempfile.TemporaryDirectory(dir=path.parent, prefix='.v104-receipt-') as directory:
        staged = Path(directory) / 'receipt.json'
        write_json(staged, report)
        os.link(staged, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--receipt', type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    spec = validate_recovery_spec(json.loads((here / 'source.json').read_text(encoding='utf-8')))
    repo = args.repo.resolve()
    receipt = receipt_destination(args.receipt, repo) if args.receipt else None
    current = git(repo, 'rev-parse', 'HEAD').decode('ascii').strip()
    target = spec['product']
    previous = spec['previous_product']
    require(current in (previous['revision'], target['revision']), 'Restore the exact preceding product first')
    result = verify_full_history(repo, target if current == target['revision'] else previous)
    with tempfile.TemporaryDirectory(prefix='lemmylevni-v104-delta-') as directory:
        bundle = materialize_bundle(here / 'parts', spec['delta'], Path(directory) / spec['delta']['name'])
        heads = git(repo, 'bundle', 'list-heads', str(bundle)).decode('ascii').strip()
        require(heads == target['revision'] + ' HEAD', 'Bundle advertised ref differs')
        git(repo, 'bundle', 'verify', str(bundle))
        if current != target['revision']:
            git(repo, 'fetch', '--no-tags', str(bundle), 'HEAD')
            require(git(repo, 'rev-parse', 'FETCH_HEAD').decode('ascii').strip() == target['revision'],
                    'Fetched product revision differs')
            require(git(repo, 'rev-parse', 'FETCH_HEAD^{tree}').decode('ascii').strip() == target['tree'],
                    'Fetched product tree differs')
            git(repo, 'checkout', '--no-overwrite-ignore', '--detach', target['revision'])
            result = verify_full_history(repo, target)
    git(repo, 'fsck', '--full', '--strict', '--no-reflogs')
    report = dict(passed=True, source=result, delta_sha256=spec['delta']['sha256'],
                  product_version='1.04', release_build='rc1', release_channel='development', delivery_blocked=True,
                  source_preservation_only=True, git_fsck_strict_passed=True,
                  native_build_executed=False, cpu_workflow_executed=False,
                  physical_gpu_executed=False, game_executed=False)
    if receipt:
        publish_receipt(receipt, report, repo)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        raise SystemExit(1)
