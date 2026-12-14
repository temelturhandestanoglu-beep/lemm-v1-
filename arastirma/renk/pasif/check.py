"""Exercise the meter inside a temporary copy of the existing image-guard WARP harness."""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import koruma_ref as ref
sys.path.insert(0,str(HERE))
import review


def build(work):
    text = (ROOT / "tests/goruntu_koruma_warp.cpp").read_text(encoding="utf-8-sig")
    assert text.count('g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)') == 2
    text = text.replace('g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)',
                        'g.Texture(w, h, (mode & 256) ? DXGI_FORMAT_R10G10B10A2_UNORM : '
                        '(mode & 128) ? DXGI_FORMAT_B8G8R8A8_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM)')
    assert text.count('i == 3), false);') == 1
    text = text.replace('i == 3), false);', 'i == 3), (mode & 256) != 0);')
    # Test-only taps. The pre-existing read of the complete image is the bitwise control.
    def insert(anchor, extra):
        nonlocal text
        assert text.count(anchor) == 1
        text = text.replace(anchor, extra + "\n" + anchor)

    insert("int main(int argc", '#include "../OptiScaler/dlssnr/amd/PassiveSdr.h"\nusing LemmySdr::SdrMeter;')
    insert("    Gpu g;", """
    SdrMeter meter;
    if (meter.timer.Due(0,true)) return 21;
    {
        // 2.1.4 cadence: first sample 15 s after NR starts, then every 30 s; a frame that cannot be sampled waits 30 s.
        LemmySdr::Schedule s;
        s.Start(1000);
        if (s.Due(15999,true) || !s.Due(16000,true) || s.Due(16000,false)) return 34;
        s.Recorded(16000);
        if (s.Due(46000,true)) return 35;
        s.pending = false;
        if (s.Due(45999,true) || !s.Due(46000,true)) return 36;
        s.Skipped(50000);
        if (s.Due(79999,true) || !s.Due(80000,true)) return 37;
    }
    meter.timer.enabled = (mode & 64) != 0;
    SdrMeter::Sample dataBlock {};
""")
    insert("        const auto resultState =", """
        const UINT64 now = UINT64(i)*30000;
        auto tap = [&](bool sdr) {
            return meter.Record(g.device.Get(), g.cmd.Get(), now, w, h, frame.Get(), answer.Get(), result, sdr);
        };
        if (tap(false) || tap(true) != meter.timer.enabled || tap(true)) return 22;
        if (meter.Collect(g.fence.Get(),g.value+1,dataBlock)) return 23;
""")
    insert("        if (i > 0)", """
        if (meter.Collect(g.fence.Get(),g.value,dataBlock) != meter.timer.enabled) return 24;
        if (meter.timer.enabled) {
            if (meter.timer.Due(now+29999,true) || !meter.timer.Due(now+30000,true)) return 25;
            meter.stage = (1u<<26) | (1u<<24) | (1u<<14) | (2u<<15) | (4u<<17) | (3u<<9) | 2u;
            meter.settings = (mode & 256) ? "bits=10" : "bits=8";
            auto line = meter.Line(dataBlock);
            auto broken = dataBlock;
            ++broken[SdrMeter::stride+262];
            try { meter.Line(broken); return 32; } catch (const std::domain_error&) {}
            broken = dataBlock;
            ++broken[SdrMeter::stride*2+261];
            try { meter.Line(broken); return 33; } catch (const std::domain_error&) {}
            if (line.find("passes=2 ") == std::string::npos || line.find("preprocess=0 curve=-1 frameReuse=1 mode=2 cycle=4") == std::string::npos ||
                line.find(char(10)) != std::string::npos || (i == 0 && line.find((mode & 256) ? "p1=12 Y=11.96484" : "p1=12 Y=12.00000") == std::string::npos)) return 30;
            if (i == 0) std::puts(line.c_str());
            std::ofstream summary(dir+"/sample-"+name+".log");
            summary << "[I] test " << line << std::endl;
            std::ofstream counters(dir+"/sample-"+name+".bin",std::ios::binary);
            counters.write(reinterpret_cast<const char*>(dataBlock.data()),sizeof(dataBlock));
            if (!counters) return 26;
        }
""")
    # If the guard is off, its output aliases the answer; no extra texture should be needed.
    insert("    Check(g.cmd->Close(), \"Close\");\n    std::printf", """
    if (meter.timer.enabled) {
        if (!meter.Record(g.device.Get(), g.cmd.Get(),UINT64(frames)*30000,w,h,frame.Get(),answer.Get(),answer.Get(),true)) return 27;
        Check(g.cmd->Close(),"Close alias");
        ID3D12CommandList* lists[] = {g.cmd.Get()};
        g.queue->ExecuteCommandLists(1,lists);
        g.Wait();
        if (!meter.Collect(g.fence.Get(),g.value,dataBlock)) return 28;
        for(UINT k=0;k<SdrMeter::stride;++k)
            if (dataBlock[SdrMeter::stride+k]!=dataBlock[SdrMeter::stride*2+k]) return 29;
        Check(g.allocator->Reset(),"alias allocator");
        Check(g.cmd->Reset(g.allocator.Get(),nullptr),"alias list");
    }
""")
    src = work / "fixture.cpp"
    src.write_text(text, encoding="utf8")
    subprocess.run(["cl", "/nologo", "/std:c++20", "/O2", "/EHsc", "/MT", "/utf-8", "/DNOMINMAX",
                    "/I"+str(ROOT/"tests"), "/I"+str(HERE), src, "/Fe:meter.exe"], cwd=work, check=True)
    return work/"meter.exe"


def coords(w, h, seed):
    gw, gh = min(w, 256), min(h, 144)
    y, x = np.mgrid[:gh, :gw]
    key = (x+y*gw+seed*7919).astype("uint32")
    key = key*np.uint32(747796405)+np.uint32(2891336453)
    key = ((key >> ((key >> 28)+4)) ^ key)*np.uint32(277803737)
    key = (key >> 22) ^ key
    def axis(cell, n, length, rnd):
        a = cell*length//n
        return a + rnd % ((cell+1)*length//n-a)
    return axis(y, gh, h, key >> 16), axis(x, gw, w, key & 65535)


def check_sample(path, src, nr, w, h, i, frame, rgb10):
    raw = np.fromfile(path, dtype="<u4").reshape(3, 272)
    y, x = coords(w, h, i)
    count = x.size
    src = src[y, x, :3].astype("f8") / 255
    a = ref.lab(ref.s2l(src))
    light = np.array([.2126, .7152, .0722])
    base_y = src @ light * 255
    labels = []
    for label, rgb, bins in zip(["in","nr","out"], [src, nr[y,x,:3]/255, frame[y,x,:3].astype("f8").clip(0,1)], raw):
        assert bins[:256].sum() == count and bins[267] == 0
        v = rgb @ light * 255
        assert int(bins[262])+int(bins[269])+int(bins[271]) == count
        assert np.array_equal(bins[[262,269,271]],raw[0,[262,269,271]])
        assert abs(sum(int(bins[j]) for j in (261,268,270))/(256*count)-v.mean()) < .005
        # Rounding at an exact threshold can vary between CPU and GPU.
        if np.all(np.abs(base_y-32)>.001) and np.all(np.abs(base_y-192)>.001):
            for mask,j in ((base_y<=32,261),((base_y>32)&(base_y<192),268),(base_y>=192,270)):
                assert int(bins[j+1])==int(mask.sum())
                if mask.any():
                    assert abs(float(bins[j])/(256*mask.sum())-v[mask].mean())<.005
        mean = bins[256] / (256*count)
        assert abs(mean-v.mean()) < .005, (label,mean,v.mean())
        b = ref.lab(ref.s2l(rgb))
        c0, c = np.linalg.norm(a[...,1:],axis=-1), np.linalg.norm(b[...,1:],axis=-1)
        chroma, de = bins[257]/(65536*count), bins[258]/(32768*count)
        assert abs(chroma-c.mean()) < .0001
        assert abs(de-np.linalg.norm(a-b,axis=-1).mean()) < .0001
        both = (c0>.03) & (c>.03)
        if both.any():
            u = np.arctan2(a[...,2],a[...,1]) - np.arctan2(b[...,2],b[...,1])
            hue = np.degrees(np.abs(np.angle(np.exp(1j*u[both])))).mean()
            assert bins[260] > 0 and abs(bins[259]/(256*int(bins[260]))-hue)<.12
        def pct(q):
            pos = int(np.ceil(count*q))
            p = int(np.searchsorted(bins[:256].cumsum(),pos))
            assert abs(p-np.sort(v.ravel())[pos-1]) <= .51
            return p
        labels.append(f"{label} p01={pct(.001)} p1={pct(.01)} mean={mean:.3f} C={chroma:.5f} dE={de:.5f}")
    print("SDR", w, h, i, " | ".join(labels), "counters", raw.nbytes, "samples",count)
    if i==0:
        assert raw[0,0]==count and raw[1,12]==count
        assert raw[0,262]==count and raw[1,261]==(3063 if rgb10 else 12*256)*count
    if i==1:
        assert raw[1,260]==count and raw[1,259]>0
    if i==2:
        assert raw[1,263]>0 and raw[1,264]>0
    if i==3:
        assert raw[1,265]>0 and raw[1,266]>0


def trial(exe, work, w, h, n, bgra=False, rgb10=False):
    fmt = "rgb10" if rgb10 else "bgra" if bgra else "rgba"
    print("format", fmt, flush=True)
    folder = work / fmt / str(w)
    folder.mkdir(parents=True)
    for i in range(n):
        src = np.zeros((h,w,4),dtype="u1")
        src[...,3] = 255
        nr = src.copy()
        if i==0:
            nr[...,:3]=12
        elif i==1:
            src[...,:3]=[112,72,29]
            nr[...,:3]=[50,103,121]
        elif i==2:
            src[:,:w//2,:3]=30
            src[:,w//2:,:3]=190
            nr[:]=src
            nr[:,w//2:w//2+2,:3]=220
        elif i==3:
            src[...,:3]=(np.arange(w)%160)[None,:,None]
            nr[:]=src
        else:
            src[...,:3]=np.random.default_rng(41).integers(0,234,(h,w,3),dtype="u1")
            nr[...,:3]=src[...,:3]+[8,3,12]
        if rgb10:
            # Native little-endian R10G10B10A2. Exercise the low two bits, not an 8-bit proxy texture.
            def pack(data):
                r,g,b = np.moveaxis(data[...,:3].astype("<u4") * 4, -1, 0)
                if i in (1,4):
                    r += 1
                    g += 2
                    b += 3
                return r | (g << 10) | (b << 20) | np.uint32(3 << 30)
            src,nr = pack(src),pack(nr)
        if bgra:
            src = src[..., [2,1,0,3]]
            nr = nr[..., [2,1,0,3]]
        src.tofile(folder/f"giris-{i:03}.rgba")
        nr.tofile(folder/f"nr-{i:03}.rgba")
    control=[]
    for mode in ("0","64"):
        subprocess.run([exe,folder,str(w),str(h),str(n),"0.58","0.66","0","0",str(int(mode)+(256 if rgb10 else 128 if bgra else 0))],cwd=HERE,check=True,timeout=180)
        for i in range(n):
            path=folder/f"sample-{i:03}.bin"
            result=(folder/f"cikis-{i:03}.f16").read_bytes()
            if mode=="0":
                assert not path.exists()
                control.append(result)
            else:
                assert control[i]==result
                def load(name):
                    if rgb10:
                        data = np.fromfile(folder/f"{name}-{i:03}.rgba","<u4").reshape(h,w)
                        return np.stack([((data >> shift) & 1023) * (255./1023.) for shift in (0,10,20)], -1)
                    data = np.fromfile(folder/f"{name}-{i:03}.rgba","u1").reshape(h,w,4)
                    return data[..., [2,1,0,3]] if bgra else data
                frame=np.frombuffer(result,"<f2").reshape(h,w,4)
                check_sample(path,load("giris"),load("nr"),w,h,i,frame,rgb10)
                line = path.with_suffix(".log").read_text()
                verdict = review.review([line, "unrelated entry", line[:-12]])
                assert verdict["invalid_rows"] == 1
                row, = verdict["groups"]
                assert row["settings"]["mode"] == "2" and row["frames"] == 1
                assert row["settings"]["bits"] == ("10" if rgb10 else "8")
                if i == 0:
                    assert row["summary"]["dark_nr_minus_in"]["median"] == (11.96484 if rgb10 else 12)
                    assert "hue_nr_vs_in" not in row["summary"]
    print("Matched full frame bytes",sum(map(len,control)),flush=True)


if __name__ == "__main__":
    subprocess.run([sys.executable,'-B',str(HERE/'test_bands.py')],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        exe=build(work)
        trial(exe,work,321,183,5)
        trial(exe,work,321,183,5,rgb10=True)
        trial(exe,work,2560,1440,2,rgb10=True)
        trial(exe,work,2560,1440,2)
        trial(exe,work,2560,1440,2,bgra=True)
        for i in range(2):
            for name in (f"sample-{i:03}.bin",f"cikis-{i:03}.f16"):
                assert (work/"bgra"/"2560"/name).read_bytes() == (work/"rgba"/"2560"/name).read_bytes()
        print("BGRA/RGBA counters and output bytes equal",flush=True)
