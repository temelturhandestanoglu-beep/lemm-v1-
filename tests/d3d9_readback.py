"""Run the real D3D9 Stage colour preparation/publication with a fake D3D device.
The platform double makes copies deterministic; real production code owns the
ordering, row-pitch arithmetic, prefetch consumption and shared writes.
"""
from pathlib import Path
import os,subprocess,tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'tools/dx9-x86/proxy.cpp').read_text()
a=s.index('        using CaptureClock =');b=s.index('\n    };\n};',a)
head=r'''
#include <cassert>
#include <vector>
#include <array>
#include <chrono>
#include <cstring>
#include <algorithm>
#include <cstdio>
using UINT=unsigned;using LONG=long;using HWND=int;using BYTE=unsigned char;using HRESULT=int;
struct RECT{LONG left,top,right,bottom;};struct D3DLOCKED_RECT{int Pitch;void*pBits;};
#define FAILED(x) ((x)<0)
constexpr int D3DLOCK_READONLY=1,D3DTEXF_NONE=0,D3DTEXF_LINEAR=1;
bool GetClientRect(HWND,RECT*r){*r={0,0,2,2};return true;}
LONG MulDiv(LONG x,LONG a,LONG b){return x*a/b;}
bool IntersectRect(RECT*r,const RECT*a,const RECT*b){*r={std::max(a->left,b->left),std::max(a->top,b->top),std::min(a->right,b->right),std::min(a->bottom,b->bottom)};return true;}
std::vector<int> events;
struct IDirect3DSurface9 {
 std::array<BYTE,24> pixels{};bool lockFail=false,unlockFail=false;
 HRESULT LockRect(D3DLOCKED_RECT*r,void*,int){events.push_back(4);r->Pitch=12;r->pBits=pixels.data();return lockFail?-1:0;}
 HRESULT UnlockRect(){events.push_back(6);return unlockFail?-1:0;}
};
struct IDirect3DDevice9 {
 bool readFail=false,copyFail=false;
 HRESULT StretchRect(IDirect3DSurface9*src,const RECT*,IDirect3DSurface9*dst,const RECT*,int){events.push_back(1);dst->pixels=src->pixels;return copyFail?-1:0;}
 HRESULT GetRenderTargetData(IDirect3DSurface9*src,IDirect3DSurface9*dst){events.push_back(2);dst->pixels=src->pixels;return readFail?-1:0;}
};
template<class T>struct Ptr{T*p;T*Get(){return p;}T*operator->(){return p;}};
struct {bool Present(IDirect3DDevice9*){events.push_back(3);return false;}}sceneDepth9;
struct Stage {
 bool shared=false,depthTaken=false,prefetched=false,depthFrame=false;
 double colourCopyMs=0,colourReadMs=0;UINT width=2,height=2;void*view=nullptr;
 IDirect3DSurface9 target,sys;Ptr<IDirect3DSurface9> surface{&target},readback{&sys};
 bool Wait9(IDirect3DDevice9*){events.push_back(7);return true;}
 void CaptureTiming(const std::array<double,5>&,bool=false){}
'''
tail=r'''
};
int main(){
 IDirect3DDevice9 dev;IDirect3DSurface9 back;std::array<BYTE,16> host{};
 back.pixels={1,2,3,4,5,6,7,8,99,99,99,99,9,10,11,12,13,14,15,16,99,99,99,99};
 Stage s;s.view=host.data();
 assert(s.PrepareReadback(&dev,&back,nullptr,nullptr,1));
 assert((events==std::vector<int>{1,2})); // private copies only: no depth/lock/publication
 assert(std::all_of(host.begin(),host.end(),[](BYTE b){return b==0;}));
 assert(s.Capture(&dev,&back,nullptr,nullptr,1));
 assert((events==std::vector<int>{1,2,3,4,6}));
 assert((host==std::array<BYTE,16>{1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16}));
 assert(!s.prefetched);
 // A second capture must use a fresh source, not the consumed prefetch.
 events.clear();back.pixels[0]=42;
 assert(s.Capture(&dev,&back,nullptr,nullptr,1));
 assert(host[0]==42&&(events==std::vector<int>{3,1,2,4,6}));
 // Both shared-colour and shared-depth transports must remain untouched before Ack.
 for(int i=0;i<2;++i){events.clear();s.shared=i==0;s.depthTaken=i==1;
  assert(s.PrepareReadback(&dev,&back,nullptr,nullptr,1));assert(events.empty()&&!s.prefetched);}
 s.shared=s.depthTaken=false;dev.readFail=true;events.clear();
 auto previous=host;assert(!s.PrepareReadback(&dev,&back,nullptr,nullptr,1));assert(!s.prefetched&&host==previous);
 dev.readFail=false;assert(s.PrepareReadback(&dev,&back,nullptr,nullptr,1));
 s.sys.lockFail=true;assert(!s.Capture(&dev,&back,nullptr,nullptr,1));assert(!s.prefetched&&host==previous);
 puts("PASS: production Stage private prefetch, row pitch, freshness, shared/depth gates, read/lock failure");
}
'''
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'probe.cpp').write_text(head+s[a:b]+tail)
 flags=['-O2'] if not os.environ.get('SANITIZE') else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer']
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra',*flags,str(p/'probe.cpp'),'-o',str(p/'probe')],check=True)
 subprocess.run([str(p/'probe')],check=True)
