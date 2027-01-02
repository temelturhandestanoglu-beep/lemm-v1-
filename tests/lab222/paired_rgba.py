"""Replay the pre-change RenoDX stage independently. Same nonlinear network surrogate, not game output."""
from pathlib import Path
import hashlib, json, os, runpy, subprocess, tempfile
root = Path(__file__).resolve().parents[2]
baseline = json.loads((Path(__file__).parent / 'fps/reference.json').read_text())
old = baseline['sha']
review = '61846f325a507993dc4e08cc1cfc097a398b3105'
task = '780a74201156f2295a0f7774d1ee16286f46c2bd'
released = '9532cdcd5d791e10b106ff6b1c886a3a044bd35a'


pinned = '63312fbb6eed0e4ce8f803119dc171c88f5ac9be'


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def compare(a, b, mode, source):
    size, i = 128 * 72, 0
    for strength in (1, 2, 3):
        for setup, count in [('base', 72), ('loss', 72), ('grade', 72), ('light', 12), ('running', 12)]:
            for frame in range(count):
                def chunk(tag, length, stride):
                    nonlocal i
                    x, y = a[i:i+length], b[i:i+length]
                    i += length
                    if len(x) != length or len(y) != length:
                        raise ValueError(f'truncated {mode} {setup} {tag} {frame}')
                    if x != y:
                        first = next(k for k in range(length) if x[k] != y[k])
                        worst = max(abs(u-v) for u, v in zip(x, y))
                        pos = first // stride
                        raise ValueError(f'{mode} {strength} {setup} frame={frame} {tag} x={pos%128} y={pos//128} '
                                         f'byte={first%stride} max byte delta={worst}')
                    return x
                calls = chunk('calls, version', 2, 2)[0]
                assert calls in (1, 2)
                for k in range(calls):
                    chunk('restart', 1, 1)
                    chunk(f'input {k}', size * 8, 8)
                chunk('RGBA', size * 4, 4)
    assert i == len(a) == len(b)
    print('PASS', source[:7], 'vs HEAD', mode, '1/2/3, 720 frames, inputs, restarts, RGBA exact', hashlib.sha256(b).hexdigest())


def one(src, key, val):
    assert src.count(key) == 1, key
    return src.replace(key, val)


def main():
    os.chdir(root)
    for path, expected in baseline['inputs'].items():
        data = subprocess.check_output(['git','show',old+':'+path])
        assert hashlib.sha256(data).hexdigest() == expected, path
    frozen = ['third_party/mochizuki/windows/src/core','third_party/mochizuki/windows/shaders',
              'tools/build-mochizuki-renodx.py','tests/sade217.cpp','tests/fast217.cpp','tests/fast217.comp',
              'tests/reno_gpu216_vk.cpp']
    run('git','diff','--exit-code',released,old,'--',*frozen)
    run('git','diff','--exit-code',old,review,'--',*frozen)
    run('git','diff','--exit-code',review,task,'--',*frozen)
    run('git','diff','--exit-code',old,pinned,'--','OptiScaler/low_latency')
    timing = runpy.run_path('tests/lemmylevni2/timing_review217.py')
    al2 = 'OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp'
    changed = subprocess.check_output(['git','diff','--name-only',pinned,'HEAD','--','OptiScaler/low_latency'])
    assert changed.decode().splitlines() == [al2]
    restored = timing['undo'](al2, (root/al2).read_bytes(), timing['REVIEW_223'][al2])
    assert restored == subprocess.check_output(['git','show',pinned+':'+al2])
    run('git','diff','--exit-code',old,'HEAD','--',*frozen,'OptiScaler/legacy_motion',
        'OptiScaler/framegen/xefg','OptiScaler/misc/FrameLimit.cpp')
    # Restore only the four reviewed projection edits. Keep modes, file names and
    # all other FG inputs under the original byte-for-byte comparison.
    def fg_tree(rev):
        return subprocess.check_output(['git', 'ls-tree', '-rz', rev, '--', 'OptiScaler/inputs/FG'])
    records = fg_tree('HEAD')
    for suffix in ('.cpp', '.h', '_Sl1_Dx12.cpp', '_Sl1_Dx12.h'):
        path = 'OptiScaler/inputs/FG/Streamline_Inputs' + suffix
        delta = timing['REVIEW_COMPAT222'][path]
        before, after, _ = delta
        entry = b'100644 blob ' + after.encode() + b'\t' + path.encode() + b'\0'
        assert records.count(entry) == 1, path
        actual = subprocess.check_output(['git', 'cat-file', 'blob', after])
        restored = timing['undo'](path, actual, delta)
        assert restored == subprocess.check_output(['git', 'show', old + ':' + path]), path
        records = records.replace(entry, entry.replace(after.encode(), before.encode()))
    assert records == fg_tree(old), 'Unreviewed FG input change'
    print('PASS 2.1.21 and d0cff78 RenoDX + fixture identity, latency and XeFG restored after FG-01 and 4 camera edits', flush=True)
    # Use the exact same build flags and driver as the historical comparison. Keep its original RGB tests intact.
    shell = Path('tests/compare218.sh').read_text().split('if [[ ${1:-} == --compile-only ]]; then exit 0; fi')[0]
    shell = one(shell,'for build in released tested candidate','for build in pre222 tested task release222 candidate')
    shell = one(shell,'470134b9f015f512f67a7b077c7961140f268a57',old)
    shell = one(shell,'5dba0cd57ce243dc2ac42d4a2297559881c7886e',review)
    shell = one(shell, '        git archive', '        if [[ $build == task ]]; then rev=' + task + '; fi\n        if [[ $build == release222 ]]; then rev=' + pinned + '; fi\n        git archive')
    shell = one(shell,'tmp=$(mktemp -d)', 'tmp="$PAIR_ROOT"')
    shell = one(shell, 'trap \'rm -rf -- "$tmp"\' EXIT','')
    shell = one(shell, 'tests/sade217.cpp >', '"$tmp/stage.cpp" >')
    shell = one(shell, 'tests/compare218.inc', '"$tmp/compare.inc"')
    shell = one(shell, 'Real Extrapolation Sade','Sade')
    stage = Path('tests/sade217.cpp').read_text()
    stage = one(stage, 'rgb.insert(rgb.end(), p, p + 3);','rgb.insert(rgb.end(), p, p + 4);')
    stage = one(stage, '        out.shown.emplace_back();', '''        for (unsigned y = 0; y < H; ++y)
            for (unsigned x = 0; x < W; ++x)
                colour.mapped[y * colour.pitch + x * 4 + 3] = uint8_t(x * 13 + y * 29 + i);
        out.shown.emplace_back();''')
    program = one(Path('tests/compare218.inc').read_text(), '{ 2.f, 3.f }','{ 1.f, 2.f, 3.f }')
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp/'stage.cpp').write_text(stage)
        (tmp/'compare.inc').write_text(program)
        (tmp/'build.sh').write_text(shell)
        run('bash',str(tmp/'build.sh'),env={**os.environ,'PAIR_ROOT':folder})
        for path, sha in [('pre222', old), ('tested', review), ('task', task), ('release222', pinned)]:
            compare((tmp/path/'Sade.bin').read_bytes(), (tmp/'candidate'/'Sade.bin').read_bytes(), 'Sade', sha)


if __name__ == '__main__':
    main()
