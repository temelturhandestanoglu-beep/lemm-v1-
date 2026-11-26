#!/usr/bin/env python3
"""Apply the hash-bound 1.02 delta to the already verified delivered 1.0 source."""
from pathlib import Path
import argparse
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import git, materialize_bundle, require, verify_identity, write_json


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
    with tempfile.TemporaryDirectory(dir=path.parent, prefix='.v102-receipt-') as directory:
        staged = Path(directory) / 'receipt.json'
        write_json(staged, report)
        os.link(staged, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--receipt', type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    spec = json.loads((here / 'source.json').read_text(encoding='utf-8'))
    require(spec.get('schema') == 1 and spec.get('finalized') is True and
            spec.get('product_version') == '1.02', 'Frozen 1.02 recovery specification is required')
    repo = args.repo.resolve()
    receipt = receipt_destination(args.receipt, repo) if args.receipt else None
    current = git(repo, 'rev-parse', 'HEAD').decode('ascii').strip()
    target = spec['product']
    previous = spec['previous_product']
    require(current in (previous['revision'], target['revision']), 'Restore the exact preceding product first')
    result = verify_full_history(repo, target if current == target['revision'] else previous)
    with tempfile.TemporaryDirectory(prefix='lemmylevni-v102-delta-') as directory:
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
            git(repo, 'checkout', '--detach', target['revision'])
            result = verify_full_history(repo, target)
    report = dict(passed=True, source=result, delta_sha256=spec['delta']['sha256'],
                  native_build_executed=False, physical_gpu_executed=False, game_executed=False)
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
