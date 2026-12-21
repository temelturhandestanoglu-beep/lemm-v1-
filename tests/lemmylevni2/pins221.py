"""Immutable 2.2 latency, XeFG, optical flow, NR and 2.00 source references. No network or history needed."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
# Published 2.2, 8c747e7a8a5c932aa93c804cdf5f04defe63a5f1
pins = {
    'OptiScaler/low_latency': '7fe6a5f88a075cd03a2abb5bcf3c216eaec8025e',
    'OptiScaler/framegen/xefg': 'b45548d9a62007f181dda1195c286e0e7da9b2b0',
    'OptiScaler/proxies/XeFGPacing.h': '77110feed4a281861e8988385ec140ddf85da409',
    'OptiScaler/dlssnr/backend': 'f20b2eb7f76a11fbaeae394d014aea9c0fca3cb0',
    'third_party/mochizuki/windows/shaders': '2168bcfd1cd40ccb6b53ba26bec49f2a7e6ac927',
    'OptiScaler/dlssnr/amd/PresentExperimental.h': 'dd4d6795a06c5b7fa4dd8af55d13c6df2ce6e37f',
    'tools/dx9-x86': '88bc9b3acfe919e2d8bfb07007a1af1d2917ec25',
    'OptiScaler.ini': '6b20662a7074d3de6711a779b4f0fa39bbd6e7d3',
    'OptiScaler/legacy_motion': '4df9d98d1387f3bbf02a990f06ecdfe4821591fa',
    'OptiScaler/Config.h': 'a62194f43520f3f4b0761b6ec92c645494359401',
    'OptiScaler/Config.cpp': '055ab7a3817ad068a51ba05312623a39a4bbe89e',
    'OptiScaler/framegen/IFGFeature.cpp': '524a89e85616c72c0e83b21f38e6c68a59d9d383',
    'OptiScaler/framegen/IFGFeature.h': '5748cf80ce87e2476dc1fda18096a9fbab5e3e1d',
    'OptiScaler/misc/FrameLimit.cpp': '192b191e185b658f54bbc907d6ab45d62b103ca8',
    'OptiScaler/proxies/XeFG_Proxy.h': '1f1c8e2f69235ca0f06280417150a4ae7377cb1d',
    'OptiScaler/dlssnr/amd/AmdBridge.cpp': 'e149262e1621f59f13966c04a8b526f2df8ac95b',
    'OptiScaler/framegen/openfg': '9f20cd3ba6005b04e4cf9b03ba964f3ea2d2069a',
}
# Check the whole 2.2.1 OptiScaler tree before reusing the older 2.2 references.
# The temporary index undoes only the byte-for-byte reviewed 2.2.2 spans.
os.chdir(root)
review = runpy.run_path(str(root / 'tests/lemmylevni2/timing_review217.py'))
git = review['git']
added = {
    'OptiScaler/dlssnr/amd/F5Warm222.h': '6a576daa5031d2f4da15dd760e380d5a255fa224',
    'OptiScaler/dlssnr/AmdMfgStats222.h': 'e5c86ea290b77851decec7ce3df22ed00be55d21',
}
# Remove only reviewed Fast pair changes before rechecking the original trees.
fast_pair = {
    'third_party/mochizuki/windows/shaders/renodx-fast/il.comp': (
        'c2cc0ce49adaa8fb4c81e2594998f33253231bbd', '4da983781a2809dfb33f0ed3244883f96472bb3b', (
            (4, 7, b''),
            (294, 303, b''),
            (317, 318, b''),
            (326, 334, b''),
            (338, 341, b'        st=vec2(old.a>.5?1:0,1); // P1 private metadata = current stay, not P2 confidence.\n'),
            (383, 390, b''),
            (412, 416, b''),
            (467, 470, b'shared vec4 s_pp[256];\nshared vec2 s_dp[256];\n'),
            (509, 511, b'// Two-slot quality path. Correct ONLY the displayed estimate. A prediction written back into\n// D0/D1 would become its own feedback, progressively exaggerating both contrast and chroma.\n'),
            (549, 839, b''),
            (843, 854, b'    if(STEP==6u){stable_reduce(px,live);return;}\n'),
            (873, 931, b"        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)\n"),
            (940, 942, b'            const vec4 old=ld4(i,ip);\n            const vec3 v=mix(pull(i,vec2(px)+0.5,bil,wl),old.rgb,trust);\n'),
            (952, 957, b'        if ((pc.flags & 2u) != 0u) {\n'),
            (997, 1000, b''),
            (1005, 1007, b'            float l = 0.0, em = 0.0, es = 0.0;\n'),
            (1012, 1014, b''),
            (1015, 1019, b'                    es += dot(texelFetch(BasePrev, c, 0).rgb, lw);\n'),
            (1031, 1050, b''),
            (1124, 1125, b''),
            (1126, 1158, b''),
            (1170, 1178, b''),
            (1182, 1187, b'            st_meta(i,ip,v,i==pc.slot?stay:i==(pc.slot+1u)%pc.n?-(age+1):0);\n'),
            (1207, 1209, b'        float repair = 0.0;\n'),
            (1218, 1234, b''),
            (1235, 1254, b'        float history_lead=0; // fresh store deferred; same RGB, lead metadata only\n'),
            (1255, 1256, b''),
            (1263, 1264, b''),
            (1266, 1269, b''),
            (1270, 1271, b''),
            (1274, 1275, b'        if((pc.flags&16u)!=0u)o+=(1.0-repair)*stable_at(vec2(px)+.5);\n'),
            (1292, 1297, b'        st_meta(pc.slot,ip,fresh,history_lead);\n'),
        )),
    'third_party/mochizuki/windows/src/core/nr_renodx.cpp': (
        '1bc06fe58cd27b1e33898b0048a5de2188dd6541', '6e5dad57ddafe2d7a0cf4f338093d6472654f0e7', (
            (2575, 2580, b''),
            (2600, 2602, b'                ip.flags = (move ? 1u : 0u) | (mode == 0u && move && il_fresh_history ? 2u : 0u) | (move && il_trust ? 4u : 0u) |\n'),
            (2614, 2615, b''),
            (2699, 2710, b''),
            (2722, 2725, b'            invoke_network(k, p, n, reset);\n'),
        )),
}
with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
    git('read-tree', 'HEAD', env=env)
    for path, change in {**review['REVIEW222'], **fast_pair}.items():
        if not git('ls-tree', 'HEAD', '--', path).startswith(b'100644 blob '):
            raise RuntimeError('Unexpected source mode: ' + path)
        data = review['undo'](path, git('show', 'HEAD:' + path), change)
        before = git('hash-object', '-w', '--stdin', data=data).strip().decode()
        git('update-index', '--cacheinfo', '100644', before, path, env=env)
    for path, expected in added.items():
        if not git('ls-tree', 'HEAD', '--', path).startswith(('100644 blob ' + expected + '\t').encode()):
            raise RuntimeError('Unreviewed 2.2.2 header: ' + path)
        git('update-index', '--force-remove', '--', path, env=env)
    restored = git('write-tree', env=env).strip().decode()
if git('rev-parse', restored + ':OptiScaler').strip().decode() != 'ce0bb6058c5bd54619ec881fa88fd006b31ec49e':
    raise RuntimeError('Unreviewed source delta vs 2.2.1')
for name, expected in pins.items():
    actual = git('rev-parse', restored + ':' + name).decode().strip()
    if actual != expected:
        raise RuntimeError('2.2 source changed: ' + name)
subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', 'OptiScaler', *pins, *fast_pair, *review['REVIEW222']], check=True)
print('PASS 2.2.2 vs 2.2.1 OptiScaler tree and', len(pins), 'original 2.2 source references')
