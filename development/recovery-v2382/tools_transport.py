"""Return the exact pinned PowerShell Linux archive in two bounded private transfers."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import checked_bytes, regular_file, require, sha, write_json
from transfer import github_post, publish, workflow_context

ARCHIVE = 'powershell-7.4.6-linux-x64.tar.gz'
PIN = {'bytes': 71645796, 'sha256': '6f6015203c47806c5cc444c19d8ed019695e610fbd948154264bf9ca8e157561'}
HALF = 40 * 1024 * 1024


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    spec = json.loads((Path(__file__).resolve().parent / 'source.json').read_text())
    context = workflow_context(spec['product']['revision'])
    path = regular_file(root, 'support/tools/downloads/' + ARCHIVE)
    raw = checked_bytes(path.read_bytes(), PIN, ARCHIVE)
    halves = [raw[:HALF], raw[HALF:]]
    require(all(halves) and len(halves) == 2, 'Unexpected pinned tool archive shape')
    post = github_post()
    receipts = []
    for index, data in enumerate(halves):
        summary = dict(schema=1, passed=True, artifact='powershell-7.4.6-linux-x64',
                       payload_format='original-tar-slice', index=index, parts=2,
                       original_archive={'name': ARCHIVE, **PIN},
                       slice={'offset': index * HALF, 'bytes': len(data), 'sha256': sha(data)},
                       product_revision=spec['product']['revision'])
        result = publish(data, context, summary, post=post, output_kind='pwsh-' + str(index))
        receipts.append(result)
        print('LEMMYLEVNI_PRIVATE_PWSH ' + json.dumps(result, sort_keys=True), flush=True)
    write_json(root / 'delivery/pwsh-transfer-receipt.json',
               {'passed': True, 'archive': {'name': ARCHIVE, **PIN}, 'parts': receipts})


if __name__ == '__main__':
    main()
