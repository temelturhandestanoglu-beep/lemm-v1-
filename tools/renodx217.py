"""Verify the 2.1.17 shared/depth programs and the two Sade programs shipped in 5dba0cd5.

All five binaries must match both the reviewed SHA-256 digests and the Windows build.
"""
from hashlib import sha256
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

SHADERS = Path(__file__).resolve().parents[1] / 'third_party/mochizuki/windows/shaders'
SOURCES = {
    # With the Sade test's lines. IL_217 is c12944ec, unchanged at eb486681, and is checked without them.
    'renodx-fast/il.comp': '1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053',
    'renodx-fast/pair_boost.glsl': '05b8f7776b77489f50fffd9c33ed27c3350a2e440dd63d8a8a3c3585924ef7f6',
    'renodx-fast/st_apply.comp': '121fe0e412b48f6dc3ec5b034e7d7c45452f8119578bcdc67856b07cbba01f24',
    'renodx-fast/st_math.glsl': '89ca6b890a068984188de8fdf6f42c9ab35d07f711b272f6286d5193c942c146',
    'rdna4/include/nr_style_grade.glsl': '0cd4f7ea620cfa96896f07b7fba817bfb6456d3bbfa1cef2586f6f21f93d9115',
    'rdna4/include/nr_style_grade_closed.glsl': '3cc2167dded01a71c503d56160ab52d001bf3923571510926e31da6c91742aef',
}
IL_217 = '1b3ac9337af5d10ae84fd9a3baab11371da411b0a71aaa58d4d4d5f6676605a0'
# Retain the public name used by the assembler, negative tests and ZIP audit.
PAIR = {
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_il.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': ('-DNR_STYLE_GRADE_CLOSED',),
}
SADE = {
    'dlssnr-amd/shaders/renodx/renodx_il_sade.spv': ('-DLEMMY_SADE',),
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ga.spv': ('-DLEMMY_SADE', '-DNR_STYLE_GRADE_CLOSED'),
}
# The bytes in the published 2.1.17 installers (Lemmylevni-2.1.17-Tam-Kurulum.zip, both releases).
PUBLISHED = {
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': '6d2f144b4a5ad7f91390f81f3f2fc1f5ce011ae9494534c8af278bf7c00b56ad',
    'dlssnr-amd/shaders/renodx/renodx_il.spv': '5b6308c9ba5e3b67781ad6774dc88cfb038a50590e5a0ed1c891045a303fb52f',
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': 'e9c51a666c2cfe7e243a5a226f5b6f2400e6ec1f54e4f6c25bc550e2c9ef5bb7',
}
# 5dba0cd5, tested on 24 December. Only the il.comp variant remains.
GIVEN = {
    'dlssnr-amd/shaders/renodx/renodx_il_sade.spv': '9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea',
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ga.spv': '78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71',
}


def without_sade(text):
    # What the preprocessor leaves of il.comp when LEMMY_SADE is not defined, and the comment that goes with it.
    text = re.sub(r'#ifdef LEMMY_SADE\n(?:(?!#(?:else|endif)).*\n)*#else\n((?:(?!#endif).*\n)*)#endif\n', r'\1', text)
    text = re.sub(r'// LEMMY_SADE \(.*\n// the increments.*\n', '', text)
    if 'LEMMY_SADE' in text:
        raise ValueError('unexpected LEMMY_SADE line in il.comp')
    return text


def check_sources():
    for rel, approved in SOURCES.items():
        data = (SHADERS / rel).read_bytes().replace(b'\r\n', b'\n')
        if sha256(data).hexdigest() != approved:
            raise ValueError(f'unreviewed 2.1.17 RenoDX source: {rel}')
        if rel == 'renodx-fast/il.comp' and sha256(without_sade(data.decode()).encode()).hexdigest() != IL_217:
            raise ValueError('the Sade test changed the shared Fast 2 pair in il.comp')


def compile_fresh(compiler):
    # Every shader of this checkout, made by the pinned glslang. The published ones must come out as published.
    check_sources()
    fast, out = SHADERS / 'renodx-fast', {}
    with tempfile.TemporaryDirectory() as tmp:
        for rel, defines in {**PAIR, **SADE}.items():
            dst = Path(tmp) / Path(rel).name
            source = Path(rel).stem.removeprefix('renodx_').removesuffix('_ga').removesuffix('_sade')
            subprocess.run([compiler, '-V', '--target-env', 'vulkan1.3', *defines, '-I' + str(fast),
                            str(fast / (source + '.comp')), '-o', str(dst)], check=True)
            out[rel] = dst.read_bytes()
            if rel in PUBLISHED and sha256(out[rel]).hexdigest() != PUBLISHED[rel]:
                raise ValueError(f'the Sade test changed a published 2.1.17 shader: {rel}')
            if rel in GIVEN and sha256(out[rel]).hexdigest() != GIVEN[rel]:
                raise ValueError(f'Sade differs from the 5dba0cd5 build: {rel}')
    return out


def check_stage(stage, compiler):
    # Never use a shipped SPV or the candidate's manifest as the reference. The pinned
    # Windows glslang recompiles every shader in a fresh directory before PACKAGE_RELEASE.
    for rel, expected in compile_fresh(compiler).items():
        if (Path(stage) / rel).read_bytes() != expected:
            raise ValueError(f'2.1.18 staged shader differs from fresh compilation: {rel}')
        print(f'PASS {rel} SHA256={sha256(expected).hexdigest()}')


def ci_pair(ci, version="2.1.18"):
    check_sources()
    names = ci.namelist()
    if len(names) != len({n.casefold() for n in names}) or any(n in names for n in
            ('dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin')):
        raise ValueError('expected the model-free CI build ZIP with distinct entries')
    if ci.read('OKU.md').decode('utf-8-sig').splitlines()[:1] != [f'# Lemmylevni {version}']:
        raise ValueError(f'expected a {version} CI build')
    approved = PUBLISHED if version == '2.1.17' else PUBLISHED | GIVEN
    if {n for n in names if '/renodx_il_sade' in n} != set(approved) - set(PUBLISHED):
        raise ValueError('unexpected Sade shader list')
    manifest = ci.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines()
    pair = {}
    for name, expected in approved.items():
        body = ci.read(name)
        if len(body) < 20 or len(body) % 4 or body[:4] != b'\x03\x02\x23\x07':
            raise ValueError(f'invalid CI SPIR-V header: {name}')
        digests = [line.partition(' *')[0].lower() for line in manifest if line.partition(' *')[2] == name]
        if digests != [sha256(body).hexdigest()]:
            raise ValueError(f'{version} CI manifest does not verify {name}')
        if sha256(body).hexdigest() != expected:
            raise ValueError(f'unapproved CI shader: {name}')
        pair[name] = body
    if len(set(pair.values())) != len(approved):
        raise ValueError(f'{version} CI shaders are identical')
    return pair


def check_full(new, problems, version='2.1.18'):
    # A full installer with a regenerated manifest must not be its own source of truth.
    path = os.environ.get('LEMMY_217_CI_ZIP')
    if not path:
        problems.append(f'LEMMY_217_CI_ZIP must point to the verified model-free {version} build')
        return
    try:
        with zipfile.ZipFile(path) as ci:
            reference = ci_pair(ci, version)
        names = new.namelist()
        if {n for n in names if '/renodx_il_sade' in n} != set(reference) - set(PUBLISHED):
            problems.append('unexpected Sade shader list')
        compiler = os.environ.get('LEMMY_217_GLSLANG')
        if compiler and version == '2.1.18':
            fresh = compile_fresh(compiler)
            reference |= {n: fresh[n] for n in SADE}
        for name, expected in reference.items():
            if new.namelist().count(name) != 1 or new.read(name) != expected:
                problems.append(f'{version} shader differs from CI build: {name}')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        problems.append(f'{version} shader verification failed: {error}')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: renodx217.py STAGE_DIRECTORY GLSLANG')
    check_stage(*sys.argv[1:])
