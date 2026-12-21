"""Recompile the 2.1.17 fast shaders and verify the 2.1.17 through 2.2.2 installer against its own CI build."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

SHADERS = Path(__file__).resolve().parents[1] / 'third_party/mochizuki/windows/shaders'
SOURCES = {
    # Both Interleaved variants and the unchanged st_apply include pair_boost.
    'renodx-fast/il.comp': '03c8dc37eb3211df90a0ab2a20bd45a8e8618869a81785d0fe195cd50c4ea3c6',
    'renodx-fast/pair_boost.glsl': '05b8f7776b77489f50fffd9c33ed27c3350a2e440dd63d8a8a3c3585924ef7f6',
    'renodx-fast/st_apply.comp': '121fe0e412b48f6dc3ec5b034e7d7c45452f8119578bcdc67856b07cbba01f24',
    'renodx-fast/st_math.glsl': '89ca6b890a068984188de8fdf6f42c9ab35d07f711b272f6286d5193c942c146',
    'rdna4/include/nr_style_grade.glsl': '0cd4f7ea620cfa96896f07b7fba817bfb6456d3bbfa1cef2586f6f21f93d9115',
    'rdna4/include/nr_style_grade_closed.glsl': '3cc2167dded01a71c503d56160ab52d001bf3923571510926e31da6c91742aef',
}
# Retain the public name used by the assembler, negative tests and ZIP audit.
PAIR = {
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_il.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': ('-DNR_STYLE_GRADE_CLOSED',),
}
# The main and archived 2.2 and 2.2.1 builds share their respective version numbers.
# Bind their different shader and AMD policies to reviewed, LF-normalized guides.
GUIDE_ORIGINAL22 = 'a35220834f10d896a1f41958ce98bc2faac34e441d137e2955d8552120804b99'
GUIDE_FAST22 = 'a2064723ed4db27a17d95541a20743370d552a61155bf7892e79395c5d990aca'
GUIDE_ORIGINAL221 = '5c9e351d28b887b19c1b1d0c1e2a6fd1ca0f20f2f5298e474d8c4e445636cc9a'
GUIDE_FAST221 = '9c8eab6c5cb35e13a394aae09e2c89392664fc543789102b3b838f505e8020d7'

# The spatial fallback must still match the previous installer byte for byte.
INTERLEAVED = frozenset({
    'dlssnr-amd/shaders/renodx/renodx_il.spv',
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv',
})


def guide_digest(archive):
    return sha256(archive.read('OKU.md').replace(b'\r\n', b'\n')).hexdigest()


def fast22(archive):
    return version_of(archive) == '2.2' and guide_digest(archive) == GUIDE_FAST22


def fast221(archive):
    return version_of(archive) == '2.2.1' and guide_digest(archive) == GUIDE_FAST221


def main_fast(archive):
    return fast22(archive) or fast221(archive)


def required_changes(version, current22=False):
    if version == '2.1.17':
        return PAIR.keys()
    if version == '2.2.2' or (version in ('2.2', '2.2.1') and current22):
        return INTERLEAVED
    return ()


def check_sources():
    for rel, approved in SOURCES.items():
        data = (SHADERS / rel).read_bytes().replace(b'\r\n', b'\n')
        if sha256(data).hexdigest() != approved:
            raise ValueError(f'unreviewed 2.1.17 RenoDX source: {rel}')


def check_stage(stage, compiler):
    # Never use a shipped SPV or the candidate's manifest as the reference. The pinned
    # Windows glslang recompiles all three shaders in a fresh directory before PACKAGE_RELEASE.
    check_sources()
    fast = SHADERS / 'renodx-fast'
    with tempfile.TemporaryDirectory() as tmp:
        for rel, defines in PAIR.items():
            dst = Path(tmp) / Path(rel).name
            subprocess.run([compiler, '-V', '--target-env', 'vulkan1.3', *defines, '-I' + str(fast),
                            str(fast / (Path(rel).stem.removeprefix('renodx_').removesuffix('_ga') + '.comp')), '-o', str(dst)], check=True)
            expected = dst.read_bytes()
            if (Path(stage) / rel).read_bytes() != expected:
                raise ValueError(f'2.1.17 staged shader differs from fresh compilation: {rel}')
            print(f'PASS {rel} SHA256={sha256(expected).hexdigest()}')


def version_of(archive):
    if 'OKU.md' not in archive.namelist():
        return None
    header = archive.read('OKU.md').decode('utf-8-sig').splitlines()[:1]
    for version in ('2.1.17', '2.2', '2.2.1', '2.2.2'):
        if header == [f'# Lemmylevni {version}']:
            return version
    return None


def ci_pair(ci, version=None, extra=()):
    check_sources()
    names = ci.namelist()
    normalized = {n.replace('\\', '/').casefold() for n in names}
    if len(names) != len(normalized) or normalized.intersection({'dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin'}):
        raise ValueError('expected the model-free CI build ZIP with distinct entries')
    actual = version_of(ci)
    if not actual or (version and actual != version):
        raise ValueError(f'expected a {version or "2.1.17 through 2.2.2"} CI build')
    if actual == '2.2' and guide_digest(ci) not in (GUIDE_ORIGINAL22, GUIDE_FAST22):
        raise ValueError('unreviewed 2.2 CI guide')
    if actual == '2.2.1' and guide_digest(ci) not in (GUIDE_ORIGINAL221, GUIDE_FAST221):
        raise ValueError('unreviewed 2.2.1 CI guide')
    manifest = {}
    for line in ci.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines():
        digest, sep, name = line.partition(' *')
        if not sep or name in manifest:
            raise ValueError(f'invalid or duplicate CI manifest entry: {name}')
        manifest[name] = digest.lower()
    pair = {}
    for name in (*PAIR, *extra):
        body = ci.read(name)
        if name in PAIR and (len(body) < 20 or len(body) % 4 or body[:4] != b'\x03\x02\x23\x07'):
            raise ValueError(f'invalid CI SPIR-V header: {name}')
        if manifest.get(name) != sha256(body).hexdigest():
            raise ValueError(f'{actual} CI manifest does not verify {name}')
        pair[name] = body
    if len({pair[n] for n in PAIR}) != len(PAIR):
        raise ValueError(f'{actual} CI shaders are identical')
    return pair


def check_full(new, problems, version=None, extra=()):
    # A full installer with a regenerated manifest must not be its own source of truth.
    path = os.environ.get('LEMMY_217_CI_ZIP')
    try:
        actual = version_of(new)
        version = version or actual
        if not version or version != actual:
            raise ValueError('wrong full installer guide')
        if not path:
            problems.append(f'LEMMY_217_CI_ZIP must point to the verified model-free {version} build')
            return
        with zipfile.ZipFile(path) as ci:
            reference = ci_pair(ci, version, extra)
            if version in ('2.2', '2.2.1') and guide_digest(new) != guide_digest(ci):
                raise ValueError(f'wrong {version} installer guide')
        for name, expected in reference.items():
            if new.namelist().count(name) != 1 or new.read(name) != expected:
                kind = 'shader' if name in PAIR else 'file'
                problems.append(f'{version} {kind} differs from CI build: {name}')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        problems.append(f'{version} CI verification failed: {error}')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: renodx217.py STAGE_DIRECTORY GLSLANG')
    check_stage(*sys.argv[1:])
