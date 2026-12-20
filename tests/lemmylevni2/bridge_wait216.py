"""Run the production x86 D3D9 Stage against deterministic D3D doubles. No GPU time is inferred."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2] / 'tools/dx9-x86'

CPP = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

using UINT = unsigned;
using DWORD = uint32_t;
using BYTE = unsigned char;
using HWND = void*;
using HANDLE = void*;
using LONG = int;
constexpr int D3DERR_INVALIDCALL = -1, LOST = -2;
constexpr UINT W=8, H=6, Pitch=W+2, D3DUSAGE_RENDERTARGET=1, D3DFMT_A8R8G8B8=21,
    D3DPOOL_DEFAULT=0, D3DPOOL_SYSTEMMEM=2, D3DMULTISAMPLE_NONE=0, D3DTEXF_NONE=0,
    D3DTEXF_LINEAR=2, D3DLOCK_READONLY=16, DXGI_FORMAT_B8G8R8A8_UNORM=87;
constexpr int INVALID_HANDLE_VALUE=-1, PAGE_READWRITE=4, FILE_MAP_WRITE=2;
bool FAILED(int h) { return h<0; }
bool SUCCEEDED(int h) { return h>=0; }
struct RECT { int left,top,right,bottom; };
constexpr RECT full{0,0,W,H}, corner{3,1,6,4}, crop{1,2,4,5};
bool GetClientRect(HWND, RECT* r) { *r=full; return true; }
int MulDiv(int v,unsigned n,int d) { return v*int(n)/d; }
void IntersectRect(RECT* d,const RECT* r,const RECT* b) {
    *d = {std::max(r->left,b->left),std::max(r->top,b->top),std::min(r->right,b->right),std::min(r->bottom,b->bottom)};
}
bool enabled=false, overlap=true;
std::wstring hostFolder;
bool Setting(const wchar_t* key,bool def) {
    if (std::wstring(key)==L"OverlapReadback") { assert(def); return overlap; }
    assert(std::wstring(key)==L"DirectReadback" && !def);
    return enabled;
}
void Log(const char*,...) {}
struct Handle {
    HANDLE value{};
    void reset(HANDLE v=nullptr) { value=v; }
    explicit operator bool() const { return !!value; }
};
using Packed = std::array<uint32_t,W*H>;
Packed view;
HANDLE CreateFileMappingW(int,void*,int,int,DWORD bytes,void*) { assert(bytes==sizeof(view)); return view.data(); }
void* MapViewOfFile(HANDLE h,int,int,int,DWORD) { return h; }
void UnmapViewOfFile(void*) {}
unsigned GetCurrentProcessId() { return 1; }
namespace transfer216 {
struct Timing {
    unsigned samples=0;
    uint64_t capture=0, pending=0, received=0;
    void ProxyEvent(uint64_t generation, uint64_t id, bool posting) {
        assert(generation==42 && id);
        if(posting) pending=id;
        else { assert(id==pending); pending=0; received=id; }
    }
    void Start(const wchar_t*,unsigned,bool,UINT,UINT) { samples=0; }
    int Stamp() { return 1; }
    void Record(int,int,int,int) { ++samples; }
    void Record(int,int,int,int,int,bool) { ++samples; }
};
}
template<class T> struct ComPtr {
    T* ptr=nullptr;
    T* Get() const { return ptr; }
    T* operator->() const { return ptr; }
    T** operator&() { return &ptr; }
    void Reset() { ptr=nullptr; }
    bool operator!=(std::nullptr_t) const { return ptr; }
};
struct D3DSURFACE_DESC { UINT Pool,Usage,MultiSampleType,Format,Width,Height; };
struct D3DLOCKED_RECT { int Pitch; void* pBits; };
std::string ops;
struct IDirect3DSurface9 {
    D3DSURFACE_DESC desc{0,1,0,21,W,H};
    std::array<uint32_t,Pitch*H> pixels{};
    bool failDesc=false, failLock=false, locked=false;
    int GetDesc(D3DSURFACE_DESC* d) { ops+='?'; *d=desc; return failDesc ? LOST : 0; }
    int LockRect(D3DLOCKED_RECT* r,void*,UINT flags) {
        ops+='L'; assert(!locked && flags==D3DLOCK_READONLY);
        if(failLock) return LOST;
        *r={4*int(Pitch),pixels.data()}; locked=true; return 0;
    }
    int UnlockRect() { ops+='U'; assert(locked); locked=false; return 0; }
};
struct IDirect3DTexture9 {
    IDirect3DSurface9 surface;
    int GetSurfaceLevel(int,IDirect3DSurface9** s) { *s=&surface; return 0; }
};
struct IDirect3DQuery9 {};
struct IDirect3DDevice9 {
    IDirect3DTexture9 texture;
    IDirect3DSurface9 back,mem;
    bool failRestore=false,failStretch=false,share=false;
    int directResult=0,stagedResult=0;
    int CreateTexture(UINT,UINT,int,int,int,int,IDirect3DTexture9** tex,HANDLE* sh) {
        *tex=&texture; if(sh && share) *sh=this; return 0;
    }
    int CreateOffscreenPlainSurface(UINT,UINT,int,int,IDirect3DSurface9** s,void*) { *s=&mem; return 0; }
    int UpdateSurface(IDirect3DSurface9* src,void*,IDirect3DSurface9* dst,void*) {
        ops+='H'; assert(src==&mem && !mem.locked && dst==&texture.surface);
        if(failRestore) return LOST;
        dst->pixels=src->pixels; return 0;
    }
    int StretchRect(IDirect3DSurface9* src,const RECT* a,IDirect3DSurface9* dst,const RECT* b,int) {
        ops+=a?'P':'S'; assert(src==&back && dst==&texture.surface);
        if(failStretch) return LOST;
        if(!a) { dst->pixels=src->pixels; return 0; }
        for(int y=b->top;y<b->bottom;++y) for(int x=b->left;x<b->right;++x) {
            int sx=a->left+(x-b->left)*(a->right-a->left)/(b->right-b->left);
            int sy=a->top+(y-b->top)*(a->bottom-a->top)/(b->bottom-b->top);
            dst->pixels[y*Pitch+x]=src->pixels[sy*Pitch+sx];
        }
        return 0;
    }
    int GetRenderTargetData(IDirect3DSurface9* src,IDirect3DSurface9* dst) {
        assert(dst==&mem && !mem.locked && (src==&back || src==&texture.surface));
        ops+=src==&back?'D':'R';
        int hr=src==&back?directResult:stagedResult;
        if(!hr) dst->pixels=src->pixels;
        return hr;
    }
};
@PACK@
@STAGE@
int main() {
    Stage s;
    IDirect3DDevice9 dev;
    auto make=[&](bool opt=true,bool shared=false,unsigned format=21) {
        s.Release(); dev={}; enabled=opt; dev.share=shared;
        assert(s.Make(&dev,W,H,format,false));
        s.width=W; s.height=H; s.format=format;
    };
    unsigned frame=0;
    auto capture=[&](const char* expected,const RECT* src=nullptr,const RECT* dst=nullptr,bool ok=true) {
        ops.clear(); ++frame;
        for(unsigned i=0;i<Pitch*H;++i) dev.back.pixels[i]=frame*2654435761u+i;
        auto before=view; auto count=s.transfer.samples;
        assert(s.Capture(&dev,&dev.back,src,dst,nullptr)==ok);
        if(ops!=expected) std::fprintf(stderr,"expected %s, observed %s\n",expected,ops.c_str());
        assert(ops==expected && !dev.mem.locked);
        if(!ok || s.shared) { assert(before==view && count==s.transfer.samples); return; }
        assert(count+1==s.transfer.samples);
        const auto& a=src?*src:full; const auto& b=dst?*dst:full;
        for(int y=0;y<int(H);++y) for(int x=0;x<int(W);++x) {
            if(y<b.top || y>=b.bottom || x<b.left || x>=b.right) continue;
            int sx=a.left+(x-b.left)*(a.right-a.left)/(b.right-b.left);
            int sy=a.top+(y-b.top)*(a.bottom-a.top)/(b.bottom-b.top);
            before[y*W+x]=dev.back.pixels[sy*Pitch+sx];
        }
        assert(view==before);
    };
    make(false); capture("SRLU");
    make(true,false,22); capture("SRLU");
    make(true,true); capture("SW");
    for (int i=0;i<7;++i) {
        make(); auto& d=dev.back.desc;
        switch(i) {
          case 0:d.Pool=2;break; case 1:d.Usage=0;break; case 2:d.MultiSampleType=4;break;
          case 3:d.Format=22;break; case 4:--d.Width;break; case 5:--d.Height;break;
          default:dev.back.failDesc=true;
        }
        capture("?SRLU"); capture("SRLU");
    }
    make(); capture("?DLU");
    for(unsigned i=1;i<4096;++i) capture("DLU");
    capture("HPRLU",&crop,&corner); capture("PRLU",nullptr,&corner); capture("SRLU");
    make(); capture("?DLU"); capture("PRLU",&crop); capture("SRLU");
    make(); capture("PRLU",&full); capture("SRLU");
    make(); dev.directResult=D3DERR_INVALIDCALL; capture("?DSRLU"); capture("SRLU");
    make(); capture("?DLU"); dev.directResult=D3DERR_INVALIDCALL; capture("DSRLU"); capture("SRLU");
    make(); dev.mem.failLock=true; capture("?DL",nullptr,nullptr,false);
    make(); dev.directResult=LOST; capture("?D",nullptr,nullptr,false);
    make(); dev.directResult=D3DERR_INVALIDCALL; dev.stagedResult=LOST; capture("?DSR",nullptr,nullptr,false);
    make(); capture("?DLU"); dev.failRestore=true; capture("H",&crop,&corner,false);
    make(); capture("?DLU"); dev.failStretch=true; capture("HPS",&crop,&corner,false);
    make(); capture("?DLU"); make(true,true); capture("SW"); make(false); capture("SRLU");
    s.Release();
    std::puts("PASS DX9 Stage: 4096 fresh direct frames, padded rows, partial history, fallback, loss, reset, shared");
}
"""


def run():
    proxy = (ROOT / 'proxy.cpp').read_text()
    stage = proxy[proxy.index('    struct Stage'):proxy.index('\n};\n\n// Never destroyed')]
    # Wait9 is independently covered by bridge213.py. Observe that only shared textures reach it.
    stage = (stage[:stage.index('        bool Wait9(')] +
             'bool Wait9(IDirect3DDevice9*) { ops+=\'W\'; return true; }\n' +
             stage[stage.index('        bool Capture('):])
    helper = (ROOT / 'GpuCopy213.h').read_text()
    pack = helper[helper.index('inline void CopyPackedRows'):helper.index('} // namespace dx9wire')]
    code = CPP.replace('@PACK@', pack).replace('@STAGE@', stage)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'bridge_wait'
        subprocess.run(['g++', '-x', 'c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-', '-o', exe],
                       input=code, text=True, check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=60)


if __name__ == '__main__':
    run()
