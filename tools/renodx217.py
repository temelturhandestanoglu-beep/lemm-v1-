"""2.1.17 fast pass. Recompile all three staged shaders, then compare full installers to that CI build."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

SHADERS = Path(__file__).resolve().parents[1] / 'third_party/mochizuki/windows/shaders'
SOURCES = {
    # c12944ec, unchanged at eb486681. Both il variants and st_apply include pair_boost.
    'renodx-fast/il.comp': '1b3ac9337af5d10ae84fd9a3baab11371da411b0a71aaa58d4d4d5f6676605a0',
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


def ci_pair(ci):
    check_sources()
    names = ci.namelist()
    if len(names) != len({n.casefold() for n in names}) or any(n in names for n in
            ('dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin')):
        raise ValueError('expected the model-free CI build ZIP with distinct entries')
    if ci.read('OKU.md').decode('utf-8-sig').splitlines()[:1] != ['# Lemmylevni 2.1.17']:
        raise ValueError('expected a 2.1.17 CI build')
    manifest = ci.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines()
    pair = {}
    for name in PAIR:
        body = ci.read(name)
        if len(body) < 20 or len(body) % 4 or body[:4] != b'\x03\x02\x23\x07':
            raise ValueError(f'invalid CI SPIR-V header: {name}')
        digests = [line.partition(' *')[0].lower() for line in manifest if line.partition(' *')[2] == name]
        if digests != [sha256(body).hexdigest()]:
            raise ValueError(f'2.1.17 CI manifest does not verify {name}')
        pair[name] = body
    if len(set(pair.values())) != len(PAIR):
        raise ValueError('2.1.17 CI shaders are identical')
    return pair


def check_full(new, problems):
    # A full installer with a regenerated manifest must not be its own source of truth.
    path = os.environ.get('LEMMY_217_CI_ZIP')
    if not path:
        problems.append('LEMMY_217_CI_ZIP must point to the verified model-free 2.1.17 build')
        return
    try:
        with zipfile.ZipFile(path) as ci:
            reference = ci_pair(ci)
        for name, expected in reference.items():
            if new.namelist().count(name) != 1 or new.read(name) != expected:
                problems.append(f'2.1.17 shader differs from CI build: {name}')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        problems.append(f'2.1.17 shader verification failed: {error}')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: renodx217.py STAGE_DIRECTORY GLSLANG')
    check_stage(*sys.argv[1:])
