"""Run the capture request gate and exact RGB file/HTML writer against padded synthetic inputs on Linux."""
import re
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
header = (AMD / 'FrameCapture216.h').read_text(encoding='utf-8')
present = (AMD / 'PresentExperimental.h').read_text(encoding='utf-8')
menu = (ROOT / 'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text(encoding='utf-8')

assert not any(t in header for t in ('WaitForSingleObject', 'SetEventOnCompletion', 'ExecuteCommandLists', '->Signal('))
assert menu.count('LemmyCapture216::Request();') == 1
assert 'if (!modified || foveated || !pair.Allowed())' in present
assert 'input.Get(), runtimeAnswer, back,' in present
assert present.index('Compose(back, backState, result') < present.index('neuralTimer->End(') < present.index('comparison.Record(')
assert present.index('comparison.Record(') < present.index('Check(queue->Signal(fence.Get(), ++serial))') < present.index('comparison.job->ticket = serial')
assert 'done == UINT64_MAX' in header and 'done < job->ticket' in header and 'GetDeviceRemovedReason' in header
assert 'FreeLibraryWhenCallbackReturns(instance, j->owner)' in header

code = r"""
#include "FrameCompare216.h"
#include "SceneSdr.h"
#include <cassert>
#include <atomic>
uint64_t now = 10;
uint64_t GetTickCount64() { return now; }
namespace LemmyCapture216 {
""" + header[header.index('enum Status'):header.index('struct Job')] + r"""
}
int main() {
    using namespace LemmyCapture216;
    assert(!Take());
    Request(); now += 2001; assert(!Take() && Current() == Unsupported);
    Request(); assert(Take()); assert(!Take()); Request(); assert(!Take());
    state.store(Saved); Request(); assert(Current() == Pending);
    now += 2001; assert(Current() == Unsupported && !Take());
    for (unsigned mode : {0u,1u,2u,3u}) {
        LemmySdr::ScenePath p{true,false,false,true,true,true,mode,0,0};
        assert(p.Allowed() == (mode==1 || mode==2));
        p.reuse=false; assert(p.Allowed());
        p.hasUpscaler=true; assert(!p.Allowed());
        p.hasUpscaler=false; p.sdr8=false; assert(!p.Allowed());
    }
    // Two rows, odd width, mixed channel order, sentinel alpha and uninitialized-area stand-in.
    uint8_t src[] = {32,32,32,253,100,100,100,253,192,192,192,253,254,254,254,254,
                     255,0,0,253,0,255,0,253,0,0,255,253,254,254,254,254};
    uint8_t nr[] = {22,22,22,253,90,90,90,253,202,202,202,253,254,254,254,254,
                    0,0,255,253,0,255,0,253,255,0,0,253,254,254,254,254};
    Plane p[] = {{src,16,false},{nr,16,true},{src,16,false}};
    assert(!Compare("bad",p,5,2));
    assert(Compare("test",p,3,2));
    assert(!Compare("test",p,3,2));
    assert(Luma(p[0],0,1)==255*2126 && Luma(p[1],0,1)==255*2126);
    assert(Luma(p[0],2,1)==255*722 && Luma(p[1],2,1)==255*722);
}
"""
with tempfile.TemporaryDirectory() as path:
    d = Path(path)
    (d / 'test.cpp').write_text(code, encoding='utf-8')
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-no-pie',
                    '-I', str(AMD), 'test.cpp', '-o', 'test.exe'], cwd=d, check=True)
    subprocess.run([str(d / 'test.exe')], cwd=d, check=True)
    assert not (d / 'bad').exists()
    for name in ['oyun', 'nr', 'sonuc']:
        bitmap = (d / 'test' / (name + '.bmp')).read_bytes()
        assert bitmap[:2] == b'BM' and len(bitmap) == 78 and struct.unpack_from('<ii', bitmap, 18) == (3,-2)
        assert bitmap[54:66] == bytes(v for x in ([22,90,202] if name=='nr' else [32,100,192]) for v in [x]*3) + bytes(3)
        assert bitmap[66:] == bytes([0,0,255,0,255,0,255,0,0,0,0,0])
    html = (d / 'test/karsilastir.html').read_text(encoding='utf-8')
    assert '<script' not in html and 'https:' not in html and 'http:' not in html
    assert re.findall(r'<td>(\d+)</td><td>([-.0-9]+)</td><td>([-.0-9]+)</td>', html) == [
        ('2', '-5.00', '0.00'), ('3', '-3.33', '0.00'), ('1', '10.00', '0.00')]
print('PASS capture216: one-shot + expiry, eligibility, mixed BGRA/RGBA bytes, top-down RGB, padding, tone bands, no overwrite')
