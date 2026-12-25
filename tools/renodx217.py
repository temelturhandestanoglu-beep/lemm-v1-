"""Verify the RenoDX programs of 2.1.19: the four of Fast 2 and Sade are the published ones, six are this version's own.

Each must match both its reviewed SHA-256 digest and the Windows build.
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
    # With Sade's lines. IL_217 is c12944ec, unchanged at eb486681, and is checked without them.
    'renodx-fast/il.comp': '59a1734c8c19e49de6da7d3cd13198462ea2d3e8a76aff192f50ffa017224591',
    'renodx-fast/pair_boost.glsl': '05b8f7776b77489f50fffd9c33ed27c3350a2e440dd63d8a8a3c3585924ef7f6',
    'renodx-fast/st_apply.comp': '91559c665eee54ea90b46063ad5bf84e7f8534c92077f50f826d2503e2a68bb0',
    'renodx-fast/st_prep.comp': '3b47498901b3658c1f42a743402acc24236d135979104e9748decb25d75dfa5f',
    'renodx-fast/st_math.glsl': '2eed737ff9366f966dfa511c72d9e1410bc033c9e4f3703d62360980b1a43463',
    'rdna4/include/nr_style_grade.glsl': '0cd4f7ea620cfa96896f07b7fba817bfb6456d3bbfa1cef2586f6f21f93d9115',
    'rdna4/include/nr_style_grade_closed.glsl': '3cc2167dded01a71c503d56160ab52d001bf3923571510926e31da6c91742aef',
}
IL_217 = '1b3ac9337af5d10ae84fd9a3baab11371da411b0a71aaa58d4d4d5f6676605a0'
# Names the assembler, the negative tests and the ZIP audit use. The values are glslang's defines.
PAIR = {   # Fast 2, as in every installer since 2.1.17, and Sade as in 2.1.18's
    'dlssnr-amd/shaders/renodx/renodx_il.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': ('-DNR_STYLE_GRADE_CLOSED',),
    'dlssnr-amd/shaders/renodx/renodx_il_sade.spv': ('-DLEMMY_SADE',),
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ga.spv': ('-DLEMMY_SADE', '-DNR_STYLE_GRADE_CLOSED'),
}
CHANGED = {   # replaced in 2.1.19: the black of Extrapolation (tests/dark219.sh)
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': (),
    'dlssnr-amd/shaders/renodx/renodx_st_prep.spv': (),
}
GHOST = {   # new in 2.1.19: Sade with its option on, which is off (tests/ghost219.sh)
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ghost.spv': ('-DLEMMY_SADE', '-DLEMMY_SADE_GHOST'),
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ghost_ga.spv': ('-DLEMMY_SADE', '-DLEMMY_SADE_GHOST', '-DNR_STYLE_GRADE_CLOSED'),
}
# New in 2.1.19 as well, HLSL built by Slang (tools/build-mochizuki-renodx.py): the black of the real passes (tests/dark219.sh).
ADDED = (*GHOST, 'dlssnr-amd/shaders/renodx/renodx_legacy_dark_decode.spv',
         'dlssnr-amd/shaders/renodx/renodx_legacy_dark_reduce.spv')
# The bytes in the published 2.1.18 installer (Lemmylevni-2.1.18-Tam-Kurulum.zip).
PUBLISHED = {
    'dlssnr-amd/shaders/renodx/renodx_il.spv': '5b6308c9ba5e3b67781ad6774dc88cfb038a50590e5a0ed1c891045a303fb52f',
    'dlssnr-amd/shaders/renodx/renodx_il_ga.spv': 'e9c51a666c2cfe7e243a5a226f5b6f2400e6ec1f54e4f6c25bc550e2c9ef5bb7',
    'dlssnr-amd/shaders/renodx/renodx_il_sade.spv': '9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea',
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ga.spv': '78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71',
}
# The bytes measured for 2.1.19 (branch arastirma/claude-ogrenilmis-gecis, arastirma/2.1.19).
GIVEN = {
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ghost.spv': 'e0820659e79dec8c5c776896016841d431183cc4f90185185760696b50541928',
    'dlssnr-amd/shaders/renodx/renodx_il_sade_ghost_ga.spv': '6de7e820dfa0257a2587ca8ac0388f4da1f6ded2d17d9517619383a78de3a18a',
    'dlssnr-amd/shaders/renodx/renodx_st_apply.spv': 'ee9e24de74f23b9b8f41d680bba0dd7188b0d298d3b4906659c13e6940e2b301',
    'dlssnr-amd/shaders/renodx/renodx_st_prep.spv': 'a0d391c24baf5ccce4634c8132d509f448346a829239fd9d11197dc072a1f5af',
    'dlssnr-amd/shaders/renodx/renodx_legacy_dark_decode.spv': '69a826292b5e5018b46313fcb9007e032f390d0d979bc9cbfbf798ee00842e3d',
    'dlssnr-amd/shaders/renodx/renodx_legacy_dark_reduce.spv': '926286e170906a986a6431c78fc8e91f70040ced5d2d6e57ce53d9d349077430',
}


def without_sade(text):
    # What the preprocessor leaves of il.comp when neither LEMMY_SADE nor LEMMY_SADE_GHOST is defined, and the comment that goes with it.
    out, open_ = [], []   # for each open condition: None for another's, else whether its lines are kept
    for line in text.splitlines(True):
        word = line.strip()
        if word.startswith('#if'):
            open_.append(False if word in ('#ifdef LEMMY_SADE', '#ifdef LEMMY_SADE_GHOST') else None)
            if open_[-1] is False:
                continue
        elif word.startswith(('#else', '#elif', '#endif')) and open_[-1] is not None:
            if word == '#endif':
                open_.pop()
            elif word in ('#else', '#elif defined(LEMMY_SADE)'):
                open_[-1] = word == '#else'
            else:
                raise ValueError(f'unexpected condition in il.comp: {word}')
            continue
        elif word.startswith('#endif'):
            open_.pop()
        if False not in open_:
            out.append(line)
    text = re.sub(r'// LEMMY_SADE \(.*\n// the increments.*\n', '', ''.join(out))
    if 'LEMMY_SADE' in text:
        raise ValueError('unexpected LEMMY_SADE line in il.comp')
    return text


def own(names):
    # Programs only Lemmylevni has: a retired or an unknown one must not travel along.
    return {n for n in names if '/renodx_il_sade' in n or '/renodx_legacy_dark' in n}


def check_sources():
    for rel, approved in SOURCES.items():
        data = (SHADERS / rel).read_bytes().replace(b'\r\n', b'\n')
        if sha256(data).hexdigest() != approved:
            raise ValueError(f'unreviewed RenoDX source: {rel}')
        if rel == 'renodx-fast/il.comp' and sha256(without_sade(data.decode()).encode()).hexdigest() != IL_217:
            raise ValueError('Sade changed the Fast 2 pair in il.comp')


def compile_fresh(compiler):
    # The GLSL programs of this checkout, made by the pinned glslang. The published ones must come out as published.
    check_sources()
    fast, out = SHADERS / 'renodx-fast', {}
    with tempfile.TemporaryDirectory() as tmp:
        for rel, defines in {**PAIR, **CHANGED, **GHOST}.items():
            dst = Path(tmp) / Path(rel).name
            source = Path(rel).stem.removeprefix('renodx_').removesuffix('_ga').removesuffix('_ghost').removesuffix('_sade')
            subprocess.run([compiler, '-V', '--target-env', 'vulkan1.3', *defines, '-I' + str(fast),
                            str(fast / (source + '.comp')), '-o', str(dst)], check=True)
            out[rel] = dst.read_bytes()
            if rel in PUBLISHED and sha256(out[rel]).hexdigest() != PUBLISHED[rel]:
                raise ValueError(f'a published shader changed: {rel}')
            if rel in GIVEN and sha256(out[rel]).hexdigest() != GIVEN[rel]:
                raise ValueError(f'not the measured shader: {rel}')
    return out


def check_stage(stage, compiler):
    # Never use a shipped SPV or the candidate's manifest as the reference. The pinned
    # Windows glslang recompiles every shader in a fresh directory before PACKAGE_RELEASE.
    for rel, expected in compile_fresh(compiler).items():
        if (Path(stage) / rel).read_bytes() != expected:
            raise ValueError(f'2.1.19 staged shader differs from fresh compilation: {rel}')
        print(f'PASS {rel} SHA256={sha256(expected).hexdigest()}')
    for rel in ADDED:
        found = sha256((Path(stage) / rel).read_bytes()).hexdigest()
        if found != GIVEN[rel]:
            raise ValueError(f'not the measured shader: {rel} SHA256={found}')
        print(f'PASS {rel} SHA256={found}')


def ci_pair(ci, version="2.1.19"):
    check_sources()
    names = ci.namelist()
    if len(names) != len({n.casefold() for n in names}) or any(n in names for n in
            ('dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin')):
        raise ValueError('expected the model-free CI build ZIP with distinct entries')
    if ci.read('OKU.md').decode('utf-8-sig').splitlines()[:1] != [f'# Lemmylevni {version}']:
        raise ValueError(f'expected a {version} CI build')
    approved = PUBLISHED | GIVEN
    if own(names) != own(approved):
        raise ValueError('unexpected list of Lemmylevni shaders')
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


def check_full(new, problems, version='2.1.19'):
    # A full installer with a regenerated manifest must not be its own source of truth.
    path = os.environ.get('LEMMY_217_CI_ZIP')
    if not path:
        problems.append(f'LEMMY_217_CI_ZIP must point to the verified model-free {version} build')
        return
    try:
        with zipfile.ZipFile(path) as ci:
            reference = ci_pair(ci, version)
        names = new.namelist()
        if own(names) != own(reference):
            problems.append('unexpected list of Lemmylevni shaders')
        compiler = os.environ.get('LEMMY_217_GLSLANG')
        if compiler:
            reference |= compile_fresh(compiler)
        for name, expected in reference.items():
            if new.namelist().count(name) != 1 or new.read(name) != expected:
                problems.append(f'{version} shader differs from CI build: {name}')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        problems.append(f'{version} shader verification failed: {error}')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: renodx217.py STAGE_DIRECTORY GLSLANG')
    check_stage(*sys.argv[1:])
