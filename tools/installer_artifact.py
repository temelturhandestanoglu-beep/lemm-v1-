"""Get an original full installer and prove its bytes before anything reads it.

2.1.20 comes from its permanent GitHub release. It alone supplies the two models and the package baseline, so a build never
depends on a file with an expiry date. The releases of 2.1.19, 2.1.21 and 2.1.22 were withdrawn on 30 December 2026. Their
original ZIPs survive as copies made by .github/workflows/paket-koru.yml, kept by GitHub until 2 April 2027. Such a copy is an
artifact holding the untouched installer ZIP as its single entry. They feed the historical upgrade tests only.

Exit codes: 0 verified; 3 that temporary copy no longer exists, the caller must report its test as not run; 1 any other failure.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

REPO = 'temelturhandestanoglu-beep/lemm-v1-'
GONE = 3

# version -> (size in bytes, SHA-256) of the installer the players got
PINS = {
    '2.1.19': (425732672, '1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda'),
    '2.1.20': (425753596, '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'),
    '2.1.21': (425775609, 'c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea'),
    '2.1.22': (392057798, '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759'),
}
# version -> release tag. Permanent: removing it is a mistake, never an expected state.
RELEASES = {'2.1.20': 'lemmylevni-2.1.20'}
# version -> (artifact id, size, SHA-256) of the copy around the installer. Run 53290070776, until 2027-04-02T11:19:55Z.
COPIES = {
    '2.1.19': (18462926364, 425732852, '9f2b286c2af2fe05191c292f0d3e4a526047f51b0baffaab593cd27a07965c31'),
    '2.1.21': (18461514744, 425775789, 'c035f22a2d0ec998331b9428f50cb7839cd727cc9c9ace34e9a86a7a92efa49d'),
    '2.1.22': (18462536751, 392057978, '99365c3986b43a2592848b70220437ad17ea8bb9d98670e0c88dda83b7f0c40c'),
}


class CopyGone(RuntimeError):
    """The temporary copy expired or was deleted, and the repository itself still answers."""


def name(version):
    return f'Lemmylevni-{version}-Tam-Kurulum.zip'


def check_bytes(path, size, expected, what):
    if path.stat().st_size != size:
        raise RuntimeError(f'{what}: size mismatch')
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise RuntimeError(f'{what}: SHA-256 mismatch')


def verify(path, size, expected):
    check_bytes(path, size, expected, 'Installer')
    with zipfile.ZipFile(path) as archive:
        if not {'KUR.bat', 'SHA256SUMS.txt'}.issubset(archive.namelist()):
            raise RuntimeError('Expected a full installer at the ZIP root')


def ask(path):
    done = subprocess.run(['gh', 'api', path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    return done.returncode, done.stdout


def copy_gone(artifact_id):
    """True only when GitHub itself says so: marked expired, or unknown while the same access lists other artifacts."""
    code, body = ask(f'repos/{REPO}/actions/artifacts/{artifact_id}')
    if code == 0:
        return json.loads(body)['expired'] is True
    return b'"404"' in body and ask(f'repos/{REPO}/actions/artifacts?per_page=1')[0] == 0


def release_asset(version):
    """The REST command for the installer in its release. Looked up by tag and name: a re-uploaded file gets another id."""
    done = subprocess.run(['gh', 'api', f'repos/{REPO}/releases/tags/{RELEASES[version]}'], stdout=subprocess.PIPE,
                          check=True, timeout=60)
    ids = [a['id'] for a in json.loads(done.stdout)['assets'] if a['name'] == name(version)]
    if len(ids) != 1:
        raise RuntimeError(f'{RELEASES[version]} must hold exactly one {name(version)}')
    return ['gh', 'api', '-H', 'Accept: application/octet-stream', f'repos/{REPO}/releases/assets/{ids[0]}']


def unwrap(wrapped, version, candidate):
    artifact_id, size, digest = COPIES[version]
    check_bytes(wrapped, size, digest, f'Copy {artifact_id}')
    with zipfile.ZipFile(wrapped) as outer:
        entries = outer.infolist()
        if [e.filename for e in entries] != [name(version)] or entries[0].file_size != PINS[version][0]:
            raise RuntimeError(f'Copy {artifact_id} must hold only {name(version)}')
        with outer.open(entries[0]) as src, candidate.open('wb') as out:
            shutil.copyfileobj(src, out, 1024 * 1024)


def fetch(version, destination):
    size, digest = PINS[version]
    permanent = version in RELEASES
    source = f'release {RELEASES[version]}' if permanent else f'copy {COPIES[version][0]}'
    # A binary file handle avoids shell encoding and redirection differences on Windows.
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        arrived, candidate = Path(temp) / 'arrived.zip', Path(temp) / 'candidate.zip'
        for attempt in range(1, 5):
            try:
                command = release_asset(version) if permanent else [
                    'gh', 'api', f'repos/{REPO}/actions/artifacts/{COPIES[version][0]}/zip']
                with arrived.open('wb') as out:
                    subprocess.run(command, stdout=out, check=True, timeout=600)
                break
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as err:
                if not permanent and copy_gone(COPIES[version][0]):
                    raise CopyGone(f'{version}: the {source} no longer exists on GitHub') from err
                if attempt == 4:
                    raise RuntimeError(f'Cannot fetch {version} from the {source}. Require the original {size}-byte ZIP, '
                                       f'SHA-256 {digest}.') from err
                time.sleep(10 * attempt)
        if permanent:
            candidate = arrived
        else:
            unwrap(arrived, version, candidate)
        verify(candidate, size, digest)
        candidate.replace(destination)
    print(f'Verified {version} from the {source}, {size} bytes, SHA-256 {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=sorted(PINS))
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        fetch(args.version, args.destination)
    except CopyGone as gone:
        print(f'NOT RUN {gone}', file=sys.stderr)
        sys.exit(GONE)
