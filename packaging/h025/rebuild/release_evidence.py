"""Read bounded, explicitly named inputs for the HF6 release evidence and delivery checks."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

HELPERS = ('build-core.py', 'run-workflow.py', 'cpu_parallel_hf6.py', 'workflow-config.json',
           'validate-delivery.py', 'make-source-checkpoint.py', 'prepare-publication.py')
SMALL = 1_048_576
HISTORY = 'reviews/historical-publication-inventory.json'
HISTORY_SHA = 'a20382541b1f3e31f0bdbb68568c44c3923acc52762e20df095956ac48e7c844'
FIX = 'validation/final-fix/'
SCOPED = 'reviews/final-rereview/'
SCOPED_FILES = {'reviews/final-rereview.md', 'reviews/final-rereview.json',
                'notes/controller-rulings-final.md', 'notes/final-controller-status.md'}
FIX_INDEX = FIX + 'inventory.json'
SCOPED_INDEX = 'reviews/final-rereview-inventory.json'
TEXT_EXT = {'.md', '.json', '.jsonl', '.log', '.txt', '.diff', '.d', '.py', '.cpp', '.h', '.in', '.sh'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def relative_path(name):
    require(isinstance(name, str) and '\\' not in name and '\x00' not in name, f'invalid evidence path: {name!r}')
    path = Path(name)
    require(path.parts and not path.is_absolute() and '..' not in path.parts and name == path.as_posix(),
            f'invalid evidence path: {name!r}')
    return path

def read_direct(root, name, limit=SMALL):
    """Hold the directory chain until opening its final child. Never follow an indirect component."""
    path = relative_path(name)
    dirs = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    require(root.is_absolute() and root.resolve(strict=True) == root, f'indirect evidence root: {root}')
    parent = os.open(root, dirs)
    try:
        for component in path.parts[:-1]:
            child = os.open(component, dirs, dir_fd=parent)
            os.close(parent)
            parent = child
        entry = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        require(stat.S_ISREG(entry.st_mode) and entry.st_size <= limit, f'indirect, special or oversized input: {name}')
        child = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            opened = os.fstat(child)
            require(stat.S_ISREG(opened.st_mode) and os.path.samestat(entry, opened) and opened.st_size <= limit,
                    f'changed or invalid evidence file: {name}')
            chunks = bytearray()
            while len(chunks) <= limit:
                part = os.read(child, min(65536, limit + 1 - len(chunks)))
                if not part:
                    break
                chunks.extend(part)
            require(len(chunks) == opened.st_size and len(chunks) <= limit, f'evidence size changed: {name}')
        finally:
            os.close(child)
    finally:
        os.close(parent)
    data = bytes(chunks)
    data.decode('utf-8')
    return data

def json_table(data):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), 'duplicate evidence JSON key')
        return result
    return json.loads(data, object_pairs_hook=unique)

def inventory_files(index, allowed, read):
    require(isinstance(index, dict) and set(index) == {'schema','files'} and type(index['schema']) is int and
            index['schema'] == 1 and isinstance(index['files'], dict) and index['files'], 'invalid evidence inventory')
    result = {}
    for name, row in index['files'].items():
        relative_path(name)
        require(allowed(name), f'unrecognized evidence reference: {name}')
        require(isinstance(row, dict) and set(row) == {'bytes','sha256'} and type(row['bytes']) is int and
                row['bytes'] >= 0 and isinstance(row['sha256'], str) and re.fullmatch('[0-9a-f]{64}', row['sha256']),
                f'invalid evidence row: {name}')
        data = read(name)
        require(len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'],
                f'evidence digest or size mismatch: {name}')
        result[name] = data
    return result

def children(root, directory):
    """Enumerate entries without descending through links. The bounded reader independently opens the named bytes."""
    directory = root / directory
    require(directory.is_dir() and directory.resolve() == directory, f'missing or indirect evidence directory: {directory}')
    for entry in directory.iterdir():
        kind = entry.lstat().st_mode
        if stat.S_ISDIR(kind):
            yield from children(root, entry.relative_to(root))
        else:
            require(stat.S_ISREG(kind), f'indirect or special evidence entry: {entry}')
            yield entry.relative_to(root).as_posix()

def verified_inventories(root, read):
    history_bytes = read(HISTORY)
    require(hashlib.sha256(history_bytes).hexdigest() == HISTORY_SHA, 'historical evidence inventory changed')
    history = inventory_files(json_table(history_bytes), lambda _: True, read)
    def scoped(name):
        return name in SCOPED_FILES or (name.startswith(SCOPED) and Path(name).suffix in TEXT_EXT)
    def fixed(name):
        return name.startswith(FIX) and name != FIX_INDEX and Path(name).suffix in TEXT_EXT
    fix = inventory_files(json_table(read(FIX_INDEX)), fixed, read)
    review = inventory_files(json_table(read(SCOPED_INDEX)), scoped, read)
    require(set(fix) == set(children(root, FIX)) - {FIX_INDEX}, 'unlisted final-fix evidence')
    required = set(SCOPED_FILES)
    if os.path.lexists(root / SCOPED):
        required.update(children(root, SCOPED))
    require(set(review) == required, 'missing or unlisted final review evidence')
    for name in (FIX+'final-fix-report.md', FIX+'helper-inputs.json', FIX+'helper-changes.diff'):
        require(name in fix, f'missing final fix artifact: {name}')
    retained = {**history, **fix, **review}
    references = json_table(review['reviews/final-rereview.json']).get('required_publication_evidence')
    require(isinstance(references, dict), 'missing scoped review evidence references')
    for name, digest in references.items():
        require(name in retained and hashlib.sha256(retained[name]).hexdigest() == digest,
                f'unrecognized or changed scoped review reference: {name}')
    return {**retained, HISTORY: history_bytes,
            FIX_INDEX: read(FIX_INDEX), SCOPED_INDEX: read(SCOPED_INDEX)}

def check_helpers(root, table, read):
    paths = {'notes/' + name for name in HELPERS}
    require(isinstance(table, dict) and set(table) == {str(root / name) for name in paths},
            'reviewed delivery helper paths differ from execution inputs')
    for name in sorted(paths):
        require(hashlib.sha256(read(name)).hexdigest() == table[str(root / name)],
                f'reviewed helper digest differs: {name}')

def check_revision(image, revision):
    require(isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision), 'invalid full source revision')
    require(b'base-r5-hf6' in image and revision.encode() + b'\0' in image, 'full embedded HF6 source revision missing')
