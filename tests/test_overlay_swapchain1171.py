#!/usr/bin/env python3
"""0x0 game swapchains are not overlays (upstream 0753c44a / IsOverlaySwapchain).

RED: the 1.1.7 expression `Height < 100 || Width < 100` treats a 0x0 swapchain
(DXGI then uses the window's client size) as an overlay, so OptiScaler skips the
game's real swapchain. GREEN: misc/OverlaySwapchain.h. Also checks every
game-swapchain site in DxgiFactory_*.cpp uses Util::IsOverlaySwapchain.
"""
import re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CASES = [((0, 0), False), ((0, 1080), False), ((1920, 0), False), ((1920, 1080), False),
         ((64, 64), True), ((1, 1), True), ((99, 1080), True), ((1920, 99), True), ((100, 100), False)]
def main():
    red = '--baseline' in sys.argv
    expr = '(h < 100 || w < 100)' if red else 'Lemmylevni::Overlay::TinySwapchain(w, h)'
    prog = '#include "misc/OverlaySwapchain.h"\n#include <cstdio>\nint main(){int f=0;\n'
    for (w, h), want in CASES:
        prog += f'{{unsigned w={w},h={h}; bool got={expr}; if(got!={str(want).lower()}){{std::printf("FAIL %ux%u\\n",w,h);++f;}}}}\n'
    prog += 'std::printf("failures=%d\\n",f);return f?1:0;}\n'
    with tempfile.TemporaryDirectory() as t:
        src = Path(t)/'o.cpp'; exe = Path(t)/'o'; src.write_text(prog)
        subprocess.run(['c++','-std=c++20','-Wall','-Werror','-fsanitize=undefined','-I'+str(ROOT/'OptiScaler'),str(src),'-o',str(exe)],check=True)
        run = subprocess.run([str(exe)],capture_output=True,text=True); print(run.stdout.strip())
    if red:
        ok = run.returncode != 0 and 'FAIL 0x0' in run.stdout
        print('RED reproduced' if ok else 'RED NOT reproduced'); return 0 if ok else 1
    text = ''.join((ROOT/'OptiScaler/hooks'/f).read_text(encoding='utf-8', errors='replace')
                   for f in ('DxgiFactory_Hooks.cpp', 'DxgiFactory_WrappedCalls.cpp'))
    raw = re.findall(r'if \(\(?(?:localDesc\.|pDesc->)(?:BufferDesc\.)?Height (?:!= 0 && )?.{0,40}< 100', text)
    uses = text.count('Util::IsOverlaySwapchain(')
    print('raw size checks left:', len(raw), 'IsOverlaySwapchain sites:', uses)
    return 0 if run.returncode == 0 and not raw and uses == 9 else 1
if __name__ == '__main__':
    sys.exit(main())
