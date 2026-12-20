"""Immutable 2.2 latency, XeFG, optical flow, NR and 2.00 source references. No network or history needed."""
from pathlib import Path
import subprocess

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
for name, expected in pins.items():
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD:' + name], cwd=root).decode().strip()
    if actual != expected:
        raise RuntimeError("2.2 source changed: " + name)
subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', *pins], cwd=root, check=True)
print("PASS 2.2.1:", len(pins), "unchanged 2.2 timing, XeFG, optical flow and NR source files or trees")
