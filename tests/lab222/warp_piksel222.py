"""Explain differences in the W3 changed-pixel count between two WARP runtimes."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghost_replay as replay

# Compare only the separate product path after the original reference checks and readback.
SNAP = '''
        if (mode < 4)
        {
            std::ofstream file("mode-" + std::to_string(mode) + ".bin", std::ios::binary | std::ios::app);
            if (!file.write(reinterpret_cast<const char*>(scene.nr.data()), width*height*8) ||
                !file.write(reinterpret_cast<const char*>(output.data()), width*height*8)) Fail("capture");
        }
'''


def compare(left, right, mode):
    n = 144*56
    assert len(left) == len(right) == 25*n*16
    count = toggles = 0
    peak = 0.0
    changed = [0, 0]
    for t in range(25):
        base = t*n*16
        ref = left[base:base+8*n]
        if ref != right[base:base+8*n]:
            raise ValueError('Driver comparison changed its input')
        for i in range(n):
            pos = base+8*n+8*i
            a,b = left[pos:pos+8], right[pos:pos+8]
            prior = ref[8*i:8*i+8]
            flags = a != prior, b != prior
            changed[0] += flags[0]
            changed[1] += flags[1]
            if a == b:
                continue
            count += 1
            peak = max(peak, max(abs(x-y) for x,y in zip(struct.unpack('<4e',a),struct.unpack('<4e',b))))
            if flags[0] != flags[1]:
                toggles += 1
                if toggles <= 5:
                    print('TOGGLE',mode,t,i%144,i//144,'NR',prior.hex(),'system',a.hex(),'signed',b.hex())
    print('DRIVER-DELTA',mode,'changed',*changed,'different',count,'mask_flips',toggles,'max_abs',peak)


def main(out):
    signed = Path(os.environ['GHOST_WARP']).resolve(strict=True)
    if replay.digest(signed) != '8b8b327d7c8afad4b0af38a0720b218194947e861d3bf2853bfb79c45d40377d':
        raise ValueError('WARP mismatch')
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        replay.generate(tmp,False)
        token = '        const auto& packed=snapshots[1].bytes[4];'
        text = (replay.here/'ghost_replay.cpp').read_text(encoding='utf8')
        (tmp/'capture.cpp').write_text(replay.once(text,token,SNAP+token),encoding='utf8')
        exe = out/'capture.exe'
        subprocess.run(['cl','/nologo','/std:c++20','/O2','/EHsc','/MT','/utf-8','/DNOMINMAX','/bigobj',
                        *['/I'+str(p) for p in [tmp,replay.root/replay.amd,replay.here]],
                        'capture.cpp','/Fe:'+str(exe)],cwd=tmp,check=True)
        for x in ['system','signed']:
            d = tmp/x
            d.mkdir()
            env = dict(os.environ)
            env.pop('W3_SIGNED_WARP',None)
            if x == 'signed':
                env['W3_SIGNED_WARP'] = str(signed)
            raw = subprocess.check_output([exe],cwd=d,env=env,timeout=480,text=True,errors='replace')
            if (raw.count('W3 guarded GBV mode=') != 6 or 'PASS WARP independent chain and fallback.' not in raw or
                    raw.count('d0cff78/61846f32/current bit exact') != 6):
                raise ValueError('Incomplete reference run')
            for line in raw.splitlines():
                if line.startswith('mode=') and 'changed=' in line:
                    print(x,line)
        for mode in range(4):
            compare(*[(tmp/x/f'mode-{mode}.bin').read_bytes() for x in ('system','signed')],mode)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(strict=True))
