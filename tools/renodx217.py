"""2.1.17 fast pass. Recompile the staged shaders, then compare full installers to that CI build.

The Sade test adds six shaders: V3's two from il.comp's LEMMY_SADE lines, V1's and V2's from il_sade1.comp and il_sade2.comp.
The three published ones must not notice: il.comp without those lines is still the source approved for 2.1.17 and they still
compile to the published bytes. V1's and V2's compile to the bytes of the test packages the owner already has.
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
    'renodx-fast/il_sade1.comp': '4d1077636cc33b8dd0d7bbd2d91550fe57ca98e8ee83d1eb2c857a4a4f56ebb3',
    'renodx-fast/il_sade2.comp': '462c442b44f377bb83eb526aa2b70005f8af92a2b808792181ebd185ee8334f0',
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
    'dlssnr-amd/shaders/renodx/renodx_il_sade1.spv': ('-DLEMMY_SADE',),
    'dlssnr-amd/shaders/renodx/renodx_il_sade1_ga.spv': ('-DLEMMY_SADE', '-DNR_STYLE_GRADE_CLOSED'),
    'dlssnr-amd/shaders/renodx/renodx_il_sade2.spv': ('-DLEMMY_SADE',),
    'dlssnr-amd/shaders/renodx/renodx_il_sade2_ga.spv': ('-DLEMMY_SADE', '-DNR_STYLE_GRADE_CLOSED'),
}
# The bytes in the published 2.1.17 installers (Lemmylevni-2.1.17-Tam-Kurulum.zip, both releases).
PUBLISHED = {
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': '6d2f144b4a5ad7f91390f81f3f2fc1f5ce011ae9494534c8af278bf7c00b56ad',
    'dlssnr-amd/shaders/renodx/renodx_il.spv': '5b6308c9ba5e3b67781ad6774dc88cfb038a50590e5a0ed1c891045a303fb52f',
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': 'e9c51a666c2cfe7e243a5a226f5b6f2400e6ec1f54e4f6c25bc550e2c9ef5bb7',
}
# Sade V1 and V2: the bytes of renodx_il_sade.spv and renodx_il_sade_ga.spv in ea986d71's package (23 December 2026, tried in
# games) and in f62a7741's (24 December, 05:59).
GIVEN = {
    'dlssnr-amd/shaders/renodx/renodx_il_sade1.spv': '944dcf70c381da5c1765b2d6405aab89795aece0afb9c6917f26d9642304aa9d',
    'dlssnr-amd/shaders/renodx/renodx_il_sade1_ga.spv': '36eef1243fd8d22043affb33f136cd26aa1d888da1a84d7b6456f3185aa43a9e',
    'dlssnr-amd/shaders/renodx/renodx_il_sade2.spv': 'b76fe6406af1450d40279f7bf4c02ec6e4d9fe6c4d51e186c6fecea060f36af2',
    'dlssnr-amd/shaders/renodx/renodx_il_sade2_ga.spv': 'f2611213f3b2d3759b77cfe9cf6cee9378e92fde80d4d4b7af75e26683e9a3de',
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
                raise ValueError(f'Sade V1 or V2 is no longer the shader of the package it is named after: {rel}')
    return out


def check_stage(stage, compiler):
    # Never use a shipped SPV or the candidate's manifest as the reference. The pinned
    # Windows glslang recompiles every shader in a fresh directory before PACKAGE_RELEASE.
    for rel, expected in compile_fresh(compiler).items():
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
    for name in (*PAIR, *SADE):
        body = ci.read(name)
        if len(body) < 20 or len(body) % 4 or body[:4] != b'\x03\x02\x23\x07':
            raise ValueError(f'invalid CI SPIR-V header: {name}')
        digests = [line.partition(' *')[0].lower() for line in manifest if line.partition(' *')[2] == name]
        if digests != [sha256(body).hexdigest()]:
            raise ValueError(f'2.1.17 CI manifest does not verify {name}')
        pair[name] = body
    if len(set(pair.values())) != len(PAIR) + len(SADE):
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
        compiler = os.environ.get('LEMMY_217_GLSLANG')
        if compiler:   # an earlier build of the same DLL sources: the Sade shaders are this checkout's own
            fresh = compile_fresh(compiler)
            reference |= {n: fresh[n] for n in SADE}
        for name, expected in reference.items():
            if new.namelist().count(name) != 1 or new.read(name) != expected:
                problems.append(f'2.1.17 shader differs from CI build: {name}')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        problems.append(f'2.1.17 shader verification failed: {error}')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: renodx217.py STAGE_DIRECTORY GLSLANG')
    check_stage(*sys.argv[1:])
