"""Measure logical #503 texture access in Slang's generated CPU code, without changing HLSL."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghost_cost import source, here


def instrument(text):
    # Slang 2026.19 is pinned in tests/ci_vulkan218.sh. Reject a different exit layout.
    paths = ['NoHistory', 'Outside', 'Empty', 'Carry', 'BadEnd', 'Mismatch',
             'BadMid', 'Plane', 'Witness', 'Seed']
    for i, start in enumerate(['static bool guide503_0(', 'static uint32_t age503_0(', 'void _ReduceGhost503(']):
        a = text.index('{', text.index(start))
        b = text.index('\n}', a)
        body = text[a:b]
        # Count only if conditions in these three bodies, excluding Slang runtime helpers.
        body, n = re.subn(r'(?m)^(\s*)if\((.*)\)$', lambda m: f'{m[1]}if(probe({i}, {m[2]}))', body)
        assert n > 0 and n == body.count('if(')
        if i == 0:
            assert body.count(' uv_0 = ') == 1
            body = '{\n    ++pixel.guides;' + body[1:]
            body = body.replace(' uv_0 = ', ' uv_0 = (++pixel.uv, ')
            body = re.sub(r'( uv_0 = [^;]+);', r'\1);', body)
        if i == 1:
            returns = re.findall(r'\breturn ([^;]+);', body)
            assert len(returns) == len(paths) and returns[-1] == '4U'
            assert [j for j, value in enumerate(returns) if value != '0U'] == [3, 9]
            for path in paths:
                body = re.sub(r'\breturn (?!finish\()([^;]+);', rf'return finish({path}, \1);', body, count=1)
        text = text[:a]+body+text[b:]
    return text


def main():
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for old, prefix in [(True, 'before'), (False, 'after')]:
            hlsl = source('Ghost503', old).split('GhostShader503[] = R"(', 1)[1].split(')";', 1)[0]
            (tmp/'ghost.hlsl').write_text(hlsl, encoding='utf8')
            subprocess.run(['slangc', 'ghost.hlsl', '-target', 'cpp', '-entry', 'ReduceGhost503',
                            '-stage', 'compute', '-o', 'cpu.cpp'], cwd=tmp, check=True)
            text = instrument((tmp/'cpu.cpp').read_text(encoding='utf8'))
            if old:
                # The two products export C entry points even when wrapped in a namespace.
                text = text.replace('ReduceGhost503', 'Before503')
            (tmp/(prefix+'.hpp')).write_text(text, encoding='utf8')
        # Exactly the same deterministic scene, padding and changes as the D3D12 replay.
        cpp = (here/'ghost_replay.cpp').read_text(encoding='utf8')
        scene = cpp[cpp.index('        f.width='):cpp.index('        auto cmd=g.cmd.Get();')]
        assert 'f.depthInverted=' in scene and 'nr[4*i+3]' in scene
        (tmp/'scene.inc').write_text(scene, encoding='utf8')
        sdk = Path(shutil.which('slangc')).resolve().parents[1] / 'include'
        subprocess.run(['g++', '-std=c++20', '-O2', '-ffp-contract=off', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-no-pie', '-I'+folder, '-I'+str(sdk),
                        str(here/'ghost_traffic.cpp'),
                        '-o', 'traffic'], cwd=tmp, check=True)
        subprocess.run([tmp/'traffic'], cwd=tmp, check=True)


if __name__ == '__main__':
    main()
