"""Prepare the same pinned Windows cross toolchain used by the successful FPS build."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import urllib.request

from common import checked_bytes, public_env, redact_text, require, sha, write_json

HERE = Path(__file__).resolve().parent
GLSLANG_URL = ('https://github.com/KhronosGroup/glslang/releases/download/16.5.0/'
               'glslang-16.5.0-linux-x86_64-release.tar.gz')
GLSLANG_ARCHIVE_SHA = 'b9b1f96acb898a62251b171f7695efcecfc206a530299054071919b06820f657'
GLSLANG_EXE_SHA = '6f7b6b2a89822998094393c3561f3f60add01311885cd72b53b500a625de9f24'
VS_MANIFEST_SHA = 'b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6'


def source_bootstrap_without_redirect_locations(script, output):
    """Keep the source recipe byte-identical; omit private redirect telemetry before receipt writes."""
    original = urllib.request.urlopen
    class PublicLocation:
        def __init__(self, response, public_url):
            self.response, self.public_url = response, public_url
        def __enter__(self):
            self.response.__enter__()
            return self
        def __exit__(self, *arguments):
            return self.response.__exit__(*arguments)
        def __getattr__(self, name):
            return getattr(self.response, name)
        def geturl(self):
            return self.public_url
    def public_open(request, *args, **kwargs):
        url = request.full_url if isinstance(request, urllib.request.Request) else str(request)
        return PublicLocation(original(request, *args, **kwargs), redact_text(url))
    urllib.request.urlopen = public_open
    sys.argv = [str(script), '--out', str(output)]
    try:
        runpy.run_path(str(script), run_name='__main__')
    finally:
        urllib.request.urlopen = original


def bootstrap(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    require(not output.exists(), 'Build support directory must be new')
    output.mkdir(parents=True)
    tools = output / 'tools'
    env = public_env()
    subprocess.run([sys.executable, '-B', str(HERE / 'bootstrap_tools.py'), 'source-bootstrap',
                    '--source', str(source), '--out', str(tools)], check=True, env=env)
    manifest = tools / 'bootstrap-evidence/vs-manifest-17.14.44.json'
    require(sha(manifest.read_bytes()) == VS_MANIFEST_SHA, 'Microsoft SDK manifest differs')
    xwin = tools / 'windows-cross/xwin-0.10.0-x86_64-unknown-linux-musl/xwin'
    subprocess.run([str(xwin), '--accept-license', '--arch', 'x86,x86_64',
                    '--manifest', str(manifest), '--cache-dir', str(tools / 'windows-cross/xwin-cache'),
                    '--http-retry', '1', '--timeout', '120s', 'splat',
                    '--output', str(tools / 'windows-cross/msvc')], check=True, env=env)
    subprocess.run([sys.executable, '-B', str(HERE / 'bootstrap-sm5.py'), '--source', str(source),
                    '--tools', str(tools), '--out', str(output / 'sm5')], check=True, env=env)
    archive = output / 'glslang-16.5.0.tar.gz'
    request = urllib.request.Request(GLSLANG_URL, headers={'User-Agent': 'Lemmylevni-pinned-build'})
    with urllib.request.urlopen(request, timeout=180) as response, archive.open('xb') as stream:
        count = 0
        while block := response.read(1024 * 1024):
            count += len(block)
            require(count <= 64 * 1024 * 1024, 'Oversized glslang archive')
            stream.write(block)
    require(sha(archive.read_bytes()) == GLSLANG_ARCHIVE_SHA, 'Pinned glslang archive differs')
    destination = tools / 'glslang-16.5.0'
    destination.mkdir()
    with tarfile.open(archive) as stream:
        stream.extractall(destination, filter='data')
    candidates = [destination / 'glslang', destination / 'bin/glslang']
    matched = [path for path in candidates if path.is_file() and not path.is_symlink() and
               sha(path.read_bytes()) == GLSLANG_EXE_SHA]
    require(bool(matched), 'Pinned glslang executable missing')
    executable = destination / 'glslang'
    if matched[0] != executable:
        require(not executable.exists(), 'Unexpected top-level glslang file')
        shutil.copyfile(matched[0], executable)
    executable.chmod(0o755)
    version = subprocess.check_output([str(executable), '--version'], text=True, env=env)
    require('16.5.0' in version, 'Unexpected glslang version')
    write_json(output / 'tools-result.json', dict(schema=1, passed=True,
        microsoft_manifest_sha256=VS_MANIFEST_SHA, glslang_archive_sha256=GLSLANG_ARCHIVE_SHA,
        glslang_executable_sha256=GLSLANG_EXE_SHA, glslang_version=version,
        redirected_locations_retained=False, source_recipe_modified=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('all', 'source-bootstrap'))
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    if args.mode == 'source-bootstrap':
        source_bootstrap_without_redirect_locations(
            args.source.resolve() / 'packaging/toolchain/bootstrap-pinned.py', args.out.resolve())
    else:
        bootstrap(args.source, args.out)


if __name__ == '__main__':
    main()
