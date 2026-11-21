"""Pin and copy the user's original vendor setup; never install or unpack it."""
import hashlib
import json
from pathlib import Path
import shutil


ARCHIVE_BYTES = 46927379
ARCHIVE_SHA256 = '0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e'
RELATIVE_PATH = Path('Ekler/NeuralHub_v0.10.0-pre.1.zip')


def metadata():
    return dict(version='v0.10.0-pre.1', archive=RELATIVE_PATH.as_posix(),
                bytes=ARCHIVE_BYTES, sha256=ARCHIVE_SHA256,
                bundled=True, auto_install=False, runtime_installed=False, model_bundled=False)


def validate(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink() or path.stat().st_size != ARCHIVE_BYTES:
        raise RuntimeError('Daniel setup archive identity differs: ' + str(path))
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    if digest.hexdigest() != ARCHIVE_SHA256:
        raise RuntimeError('Daniel setup archive identity differs: ' + str(path))


def stage(source, tree):
    validate(source)
    target = Path(tree) / RELATIVE_PATH
    if target.exists() or target.is_symlink():
        raise RuntimeError('Daniel setup companion destination already exists')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    validate(target)
    return metadata()


def verify(tree, record):
    # JSON preserves the bool/int distinction that ordinary dict equality loses.
    if json.dumps(record, sort_keys=True) != json.dumps(metadata(), sort_keys=True):
        raise RuntimeError('Daniel setup companion metadata differs')
    validate(Path(tree) / RELATIVE_PATH)
