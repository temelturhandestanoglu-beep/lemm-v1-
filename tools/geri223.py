#!/usr/bin/env python3
"""2.1.23's reviewed product changes as one reversible layer over the frozen 2.1.22 source.

    python3 tools/geri223.py write    renew tests/lemmylevni2/geri223.json from the staged tree
    python3 tools/geri223.py check    fail if a product file changed without the record being renewed

The historical tests (timing_review217.py, visual220.py, smooth_lock.py and the ones that compile an older source)
undo later edits before they compare. The layers up to 2.1.22 were written by hand and passed at 63312fbb. From 2.1.23 on
this tool writes the undo edits, so they cannot be mistyped. What is reviewed is the product diff of the commit: a
changed file whose record was not renewed has another blob id and fails every one of those tests.
"""
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / 'tests/lemmylevni2/geri223.json'
BASE = '63312fbb6eed0e4ce8f803119dc171c88f5ac9be'   # kaynak/2.1.22
PRODUCT = ['OptiScaler', 'OptiScaler.ini', 'third_party/mochizuki', 'tools/dx9-x86', 'lemmylevni',
           'tools/install-amd-presr.ps1', 'tools/uninstall-amd-presr.ps1']


def git(*args, data=None):
    return subprocess.run(['git', *args], cwd=ROOT, input=data, stdout=subprocess.PIPE, check=True).stdout


def oid(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def text(data):
    return data.decode('utf-8', 'surrogateescape')


def spans(new, old):
    # (first, end, original): lines [first, end) of the new file were `original` in 2.1.22.
    a, b = new.splitlines(True), old.splitlines(True)
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [[i1, i2, text(b''.join(b[j1:j2]))] for op, i1, i2, j1, j2 in matcher.get_opcodes() if op != 'equal']


def undo(new, edits):
    lines = new.splitlines(True)
    for first, end, original in reversed(edits):
        lines[first:end] = [original.encode('utf-8', 'surrogateescape')]
    return b''.join(lines)


def record():
    if subprocess.run(['git', 'cat-file', '-e', BASE + '^{commit}'], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
        git('fetch', '-q', '--no-tags', '--depth', '1', 'origin', BASE)
    out = {'base': BASE, 'changed': {}, 'added': {}, 'removed': {}}
    tree = git('write-tree').decode().strip()
    rows = git('diff-tree', '-r', '-z', '--no-renames', BASE, tree, '--', *PRODUCT).split(b'\0')
    for meta, name in zip(rows[::2], rows[1::2]):
        before_mode, after_mode, before, after, kind = meta.decode().lstrip(':').split()
        path = name.decode()
        if after_mode == '160000' or before_mode == '160000':
            raise SystemExit('a submodule moved: ' + path)
        if kind == 'A':
            out['added'][path] = after
        elif kind == 'D':
            out['removed'][path] = before
        else:
            if before_mode != after_mode:
                raise SystemExit('file mode changed: ' + path)
            new, old = git('cat-file', 'blob', after), git('cat-file', 'blob', before)
            edits = spans(new, old)
            if undo(new, edits) != old or oid(old) != before or oid(new) != after:
                raise SystemExit('the edits do not restore ' + path)
            out['changed'][path] = [before, after, edits]
    return json.dumps(out, ensure_ascii=True, indent=1, sort_keys=True) + '\n'


if __name__ == '__main__':
    if sys.argv[1:] not in (['write'], ['check']):
        raise SystemExit(__doc__)
    if git('diff', '--name-only', '--', *PRODUCT).strip():
        raise SystemExit('stage the product files first (git add)')
    found = record()
    if sys.argv[1] == 'write':
        RECORD.write_text(found, encoding='ascii')
    elif not RECORD.is_file() or RECORD.read_text(encoding='ascii') != found:
        raise SystemExit('tests/lemmylevni2/geri223.json does not match the product diff against 2.1.22')
    count = json.loads(found)
    print(f"PASS geri223: {len(count['changed'])} changed, {len(count['added'])} added, {len(count['removed'])} removed "
          f"product files against {BASE[:8]}")
