// Isolated OpenNR 1.0.0 D3D12 experiment. The compiler sees only the pinned upstream headers.
#define NOMINMAX
#define WARP214_NO_AGILITY
#include "../warp214.h"
#include <DirectXPackedVector.h>
#include <chrono>
#include "BoilFilter.h"

using namespace DirectX::PackedVector;
using namespace Warp214;
using Frame16 = std::vector<HALF>;
constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;

int main()
{
    Gpu gpu;
    gpu.Init(true, false);
    const char* names[] = {"wall", "fine", "text", "hair", "pan", "start", "flash", "reveal", "invalid",
                           "cut", "resize", "reset", "missing"};
    for (int s = 0; s < 13; ++s)
        for (float strength : {-1.f, 0.f, .2f, .5f, 1.f})
        {
            AmdPreSr::BoilFilter pass(gpu.device.Get());
            Frame16 previous;
            double temporal = 0, peak = 0, first = 0, edge = 0, contrast = 0, rgb[3] {}, ms = 0;
            int pixels = 0, samples = 0, calls = 0;
            UINT64 allocated = 0;
            for (int t = 0; t < 10; ++t)
            {
                UINT w = s == 10 && t >= 5 ? 81 : 67, h = 43;
                auto tex = [&](DXGI_FORMAT fmt) { return gpu.Texture(w, h, fmt, D3D12_RESOURCE_FLAG_NONE, readState); };
                auto in = tex(DXGI_FORMAT_R16G16B16A16_FLOAT);
                auto nr = tex(DXGI_FORMAT_R16G16B16A16_FLOAT);
                auto mv = tex(DXGI_FORMAT_R16G16_FLOAT);
                if (t == 0 || (s == 10 && t == 5)) {
                    D3D12_RESOURCE_DESC desc[6] {};
                    for (int i=0; i<6; ++i) {
                        desc[i] = (i==5 ? mv : in)->GetDesc();
                        desc[i].Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
                    }
                    allocated = gpu.device->GetResourceAllocationInfo(0, 6, desc).SizeInBytes;
                }
                Frame16 src(w*h*4), result(w*h*4), motion(w*h*2);
                for (UINT y = 0; y < h; ++y)
                    for (UINT x = 0; x < w; ++x)
                    {
                        int i = int(y*w+x);
                        int dx = s == 4 ? 1 : s == 5 && t >= 5 ? 3 : 0;
                        int u = int(x) - (s==4 ? t : s==5 ? std::max(t-4,0)*3 : 0);
                        float base = .035f;
                        if (s==1 || s==4) base += (u&1) * .2f;
                        if (s==2 && y>8 && y<34 && (u%11<2 || y==20)) base = .95f;
                        if (s==3 && (x+y*3)%17==0) base = .8f;
                        if (s==5 && u>11 && u<31) base = .7f;
                        if (s==6 && t==5) base += 1.5f;
                        if (s==7 && x<36 && t<5) base = .6f;
                        if (s==9 && t>=5) base = 1;
                        motion[2*i] = XMConvertFloatToHalf(s==8 ? 900.f : -float(dx));
                        for (int c=0;c<3;++c) {
                            float v = base*(1.f+.1f*c);
                            src[4*i+c] = XMConvertFloatToHalf(v);
                            result[4*i+c] = XMConvertFloatToHalf(v + .003f * (((x*7+y*3+t*11+c)%5)-2.f));
                        }
                        src[4*i+3] = result[4*i+3] = XMConvertFloatToHalf(1.f);
                    }
                auto list = gpu.cmd.Get();
                gpu.Upload(list,in.Get(),readState,src.data());
                gpu.Upload(list,nr.Get(),readState,result.data());
                gpu.Upload(list,mv.Get(),readState,motion.data());
                gpu.Run();
                AmdPreSr::Frame f;
                f.width=w; f.height=h; f.colour=in.Get(); f.motion=s==12 ? nullptr : mv.Get();
                const bool continuous = t && !(s==9 && t==5);
                if (s==11 && t==5) pass.Invalidate();
                auto start = std::chrono::steady_clock::now();
                auto out = strength < 0 ? nr.Get() : pass.Record(list, f, nr.Get(), continuous, strength);
                if (out != nr.Get()) ++calls;
                gpu.Run();
                if (t>0) ms += std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
                Readback rb;
                gpu.Record(list,out,readState,rb);
                gpu.Run();
                const auto bytes = gpu.Bytes(rb);
                Frame16 actual(result.size());
                std::memcpy(actual.data(),bytes.data(),bytes.size());
                if ((strength<=0 || !continuous || s==8 || s==12 || ((s==10||s==11) && t==5)) && actual!=result)
                    Fail("boil bypass/history identity " + std::string(names[s]));
                for (int i=0;i<int(actual.size());++i) {
                    if ((i&3)==3) { if (actual[i]!=result[i]) Fail("alpha"); continue; }
                    const double a = XMConvertHalfToFloat(actual[i]), b = XMConvertHalfToFloat(result[i]);
                    if (!std::isfinite(a)) Fail("nonfinite");
                    double e=std::abs(a-b);
                    ++pixels;
                    peak=std::max(peak,e);
                    if (t==5 || t==6) first=std::max(first,e);
                    if ((s==5 || s==7) && t>=5 && i/4%w < 36) edge=std::max(edge,e);
                    rgb[i%4]+=a-b;
                    if (i/4%w) contrast+=std::abs(a-XMConvertHalfToFloat(actual[i-4]))-std::abs(b-XMConvertHalfToFloat(result[i-4]));
                    if (previous.size()==actual.size()) { temporal+=std::abs(a-XMConvertHalfToFloat(previous[i])); ++samples; }
                }
                previous.swap(actual);
            }
            std::printf("BOIL %s k=%.1f delta=%.7f peak=%.6f edge=%.6f first2=%.6f contrast=%.7f RGB=%.7f,%.7f,%.7f passes=%d allocation=%llu wall_ms=%.4f\n",
                names[s],strength,temporal/samples,peak,edge,first,contrast/pixels,rgb[0]*3/pixels,rgb[1]*3/pixels,rgb[2]*3/pixels,calls*2,calls?allocated:0,ms/9);
        }
}
