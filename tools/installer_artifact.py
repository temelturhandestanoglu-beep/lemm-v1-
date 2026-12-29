"""Download a pinned full installer, without relying on a public release.

The exact ZIP returned by the Actions endpoint was published as the installer.
It is NOT an archive containing another ZIP. Never unpack an unverified input.
The calling job needs actions: read and the usual gh CLI authentication.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time
import zipfile


# version -> (Actions artifact id, published size in bytes, published SHA-256)
PINS = {
    # Run 51842246547, 08e6440e, retained until 2027-01-08 UTC.
    '2.1.19': (17873061821, 425732672,
               '1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda'),
    # Run 52145065267, ad0e36ff, retained until 2027-01-10 UTC.
    '2.1.20': (17996271026, 425753596,
               '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'),
    # Run 52257634392, 9532cdcd, retained until 2027-01-11 UTC.
    '2.1.21': (18039665034, 425775609,
               'c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea'),
    # Run 52541181277, 63312fbb, retained until 2027-01-12 UTC.
    '2.1.22': (18159712774, 392057798,
               '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759'),
}


def verify(path, size, expected):
    if path.stat().st_size != size:
        raise RuntimeError('Installer size mismatch')
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise RuntimeError('Installer SHA-256 mismatch')
    with zipfile.ZipFile(path) as archive:
        if not {'KUR.bat', 'SHA256SUMS.txt'}.issubset(archive.namelist()):
            raise RuntimeError('Expected a full installer at the ZIP root')


def fetch(version, destination):
    artifact_id, size, digest = PINS[version]
    endpoint = f'repos/temelturhandestanoglu-beep/lemm-v1-/actions/artifacts/{artifact_id}/zip'
    # A binary file handle avoids shell encoding and redirection differences on Windows.
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        candidate = Path(temp) / 'candidate.zip'
        for attempt in range(1, 5):
            try:
                with candidate.open('wb') as out:
                    subprocess.run(['gh', 'api', endpoint], stdout=out, check=True, timeout=600)
                break
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as err:
                if attempt == 4:
                    raise RuntimeError(
                        f'Cannot fetch {version} artifact {artifact_id}. Check Actions read access '
                        f'and retention. Require the original {size}-byte ZIP, SHA-256 {digest}.'
                    ) from err
                time.sleep(10 * attempt)
        verify(candidate, size, digest)
        candidate.replace(destination)
    print(f'Verified {version} artifact {artifact_id}, {size} bytes, SHA-256 {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=sorted(PINS))
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    fetch(args.version, args.destination)
