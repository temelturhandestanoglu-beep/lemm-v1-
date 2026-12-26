"""Replay the bridge with failed D3D11 sharing, failed queue markers and delayed destruction."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile

fixture = runpy.run_path(str(Path(__file__).with_name("dx11_fence220.py")))
part, func, sc = (fixture[k] for k in ("part", "func", "sc"))
cpp = fixture["cpp"].split("unsigned failed=")[0]
cpp = cpp.replace("assert(h && goal==2 && ++s.arms==1);", "assert(h && goal); ++s.arms;")
cpp = cpp.replace("assert(n==2);return 0;", """
    assert(n>0); ++signals; last=n;
    if (failSignals) { --failSignals;return -1; }
    return 0;""").replace("struct ID3D12CommandQueue {", """struct ID3D12CommandQueue {
    unsigned signals=0, failSignals=0, copies=0, refs=0; UINT64 last=0;
    void AddRef(){++refs;}
    void Release(){assert(refs);--refs;}
    void ExecuteCommandLists(UINT,void*){++copies;}
""")
cpp = cpp.replace("struct Dx11wDx12SC {", r"""
#include <functional>
#include <utility>
#define IID_PPV_ARGS(x) (x)
constexpr int D3D12_RESOURCE_STATE_COMMON=0, D3D11_USAGE_DEFAULT=0, D3D11_RESOURCE_MISC_SHARED=1,
              D3D11_RESOURCE_MISC_SHARED_NTHANDLE=2, DXGI_SHARED_RESOURCE_READ=1;
struct D3D11_TEXTURE2D_DESC { int Usage,CPUAccessFlags,MiscFlags; };
struct Counts { int fault=0,textures=0,created=0,source=0,handles=0,resources=0,dxgi=0,deleted=0; } z;
struct IDXGIResource1 {
    void Release(){--z.dxgi;}
    HRESULT CreateSharedHandle(void*,int,void*,HANDLE* h){
        if(z.fault==2)return -1;
        *h=this;++z.handles;return 0;
    }
} resource;
struct ID3D11Texture2D {
    bool origin=false;
    void Release(){if(origin)--z.source;else --z.textures;}
    void GetDesc(D3D11_TEXTURE2D_DESC*){}
    HRESULT QueryInterface(IDXGIResource1** r){
        if(z.fault==1)return -1;
        *r=&resource;++z.dxgi;return 0;
    }
} source{true}, copies[64];
struct ID3D12Resource {void Release(){--z.resources;}} dr;
struct MockDevice {
    HRESULT GetBuffer(UINT,ID3D11Texture2D** dest){++z.source;*dest=&source;return 0;}
    HRESULT CreateTexture2D(D3D11_TEXTURE2D_DESC*,void*,ID3D11Texture2D** dest){
        if(z.fault==4)return -1;
        ++z.textures;*dest=&copies[z.created++];return 0;
    }
    HRESULT OpenSharedHandle(HANDLE,ID3D12Resource** dest){
        if(z.fault==3)return -1;
        *dest=&dr;++z.resources;return 0;
    }
} device;
void SafeCloseHandle(HANDLE& h){if(h==&resource)--z.handles;h=nullptr;}
template<typename T> void SafeRelease(T*& p){if(p)p->Release();p=nullptr;}
namespace DeferredRelease {
    std::function<void()> pending;
    void Enqueue(std::function<void()> f){assert(!pending);pending=std::move(f);}
    void collect(){auto f=std::exchange(pending,{}); assert(f); f();}
}
struct Dx11wDx12SC {
    MockDevice *_real=&device,*_dx11Device=&device,*_dx12Device=&device;
    UINT _bufferCount=2, _currentFakeIndex=0;
    std::vector<ID3D11Texture2D*> _sharedDx11BackBufferCopies;
    std::vector<ID3D12Resource*> _openedDx11BackBuffers, _copyDestinations {nullptr, nullptr};
    std::vector<HANDLE> _sharedBackBufferHandles;
    std::vector<int> _openedDx11BackBufferStates;
    bool _interopInitialized=true;
    bool _RequestSharedBackBuffer(UINT);
    void _ReleaseInteropBackBuffers();
    void _RefreshCachedSwapchainDesc(){assert(false);}
    void _RetireCopies();
    ~Dx11wDx12SC(){_ReleaseInteropBackBuffers();if(q.refs)q.Release();++z.deleted;}
""")
cpp = cpp.replace("    bool probe(int path)", """
    bool submit(){
        UINT copySlot=0;
        HRESULT result=0;
        void* lists=nullptr;
""" + part(sc, '    _dx12CommandQueue->ExecuteCommandLists(1, lists);', '\n}') + """
    }
    bool probe(int path)""")
cpp += func('bool Dx11wDx12SC::_RequestSharedBackBuffer(') + func('void Dx11wDx12SC::_ReleaseInteropBackBuffers(')
if 'void Dx11wDx12SC::_RetireCopies()' in sc:
    cpp += func('void Dx11wDx12SC::_RetireCopies()')
else:
    cpp += 'void Dx11wDx12SC::_RetireCopies(){delete this;}\n'
cpp += r"""
unsigned checks=0,errors=0;
void expect(bool ok,const char* name){++checks;if(!ok && ++errors<=20)std::printf("FAIL %s\n",name);}
int main(){
    BridgeFence220::CopyRecovery recovery;
    assert(!recovery.PollOnly(7,100));
    for (unsigned t=101;t<5100;++t) assert(recovery.PollOnly(7,t));
    assert(!recovery.PollOnly(7,5100) && !recovery.PollOnly(8,5101));
    for(int fault:{1,2,3,4})for(int n:{1,30,31}){
        z={};z.fault=fault;
        Dx11wDx12SC b;
        for(int i=0;i<n;++i)expect(!b._RequestSharedBackBuffer(i%2),"request must fail");
        z.fault=0;
        expect(b._RequestSharedBackBuffer(0),"retry");
        b._ReleaseInteropBackBuffers();
        expect(!z.textures&&!z.source&&!z.resources&&!z.dxgi&&!z.handles,"sharing reference balance");
    }
    for(bool one:{false,true}){
        s={};s.late=true;Dx11wDx12SC b;b._copyFenceValue=b._lastInteropCopyFenceValue=2;
        int rc=one?b.resize1(true):b.resize(true);
        expect(rc==DXGI_ERROR_WAS_STILL_DRAWING && s.now==5000,"shared 5s resize deadline");
    }
    for(int failures:{1,2}){
        s={};s.stall=true;Dx11wDx12SC b;
        b._copyAllocatorFenceValues={0};b._lastInteropCopyFenceValue=0;b.q.failSignals=failures;
        const bool accepted=b.submit();
        expect(b.q.signals==2 && b.q.copies==1 && accepted==(failures==1),"one marker retry only");
        expect(!b._WaitForCopyAllocator(0),"do not overwrite pending slot");
        expect(b.resize(false)==DXGI_ERROR_WAS_STILL_DRAWING,"do not resize pending slot");
        expect(b.resize1(false)==DXGI_ERROR_WAS_STILL_DRAWING,"do not resize1 pending slot");
        if(failures==1){
            s.done=2;expect(!b._WaitForCopyAllocator(0),"first marker insufficient");
            s.done=3;expect(b._WaitForCopyAllocator(0),"retry completes");
        }
        s.done=UINT64_MAX;expect(!b._WaitForCopyAllocator(0),"device loss not success");
    }
    s={};s.done=UINT64_MAX;
    {
        Dx11wDx12SC b;b.q.failSignals=1;
        expect(!b.submit() && b.q.signals==1,"no retry after removal");
    }
    for(bool removed:{false,true}){
        s={};z={};s.stall=true;auto* b=new Dx11wDx12SC;
        b->_lastInteropCopyFenceValue=1;assert(b->_RequestSharedBackBuffer(0));
        b->_copyDestinations[0]=&dr;++z.resources;
        assert(!b->_WaitForCopyQueueIdle());
        b->q.AddRef();
        b->_RetireCopies();
        expect(!z.deleted&&z.resources==2&&z.textures==1,"retain source and destination on timeout");
        if(!z.deleted){
            DeferredRelease::collect();
            expect(!z.deleted&&s.now==5000,"late poll must not wait or destroy");
            s.done=removed?UINT64_MAX:2; DeferredRelease::collect();
            expect(z.deleted==1&&!z.textures&&!z.resources&&!z.handles&&!DeferredRelease::pending,"release once on proof");
        }
    }
    // No later frame can supersede a failed marker: Present keeps the same slot.
    // Test both recovery entry points and a retry which is itself delayed.
    for(bool resize:{false,true}){
        s={};s.stall=true;Dx11wDx12SC b;
        b._copyAllocatorFenceValues={0};b._lastInteropCopyFenceValue=0;b.q.failSignals=32;
        expect(!b.submit(),"both initial markers refused");
        const auto goal=b._lastInteropCopyFenceValue;
        for(int i=0;i<30;++i)
            expect(!(resize?b._WaitForCopyQueueIdle():b._WaitForCopyAllocator(0)),"reject unsignalled copy");
        expect(!s.now && !s.arms && !s.calls && b.q.signals==32,"unmarked copies must not arm or block");
        expect(!(resize?b._WaitForCopyQueueIdle():b._WaitForCopyAllocator(0)),"resignal alone is not completion");
        expect(b.q.signals==33 && b.q.last==goal && b.q.copies==1,"resignal same marker and never resubmit");
        expect(s.now==5000 && s.arms==1,"one wait after marking");
        for(int i=0;i<30;++i)
            expect(!b._WaitForCopyAllocator(0) && !b._WaitForCopyQueueIdle(),"late marker only polled");
        expect(s.now==5000 && s.arms==1 && b.q.signals==33,"no repeated timeout or marker");
        s.done=goal;
        expect(b._WaitForCopyAllocator(0) && b._WaitForCopyQueueIdle(),"resume after proof");
    }
    for(bool removed:{false,true}){
        s={};z={};s.stall=true;auto* b=new Dx11wDx12SC;
        b->_copyAllocatorFenceValues={0};b->_lastInteropCopyFenceValue=0;b->q.failSignals=3;
        assert(b->_RequestSharedBackBuffer(0));
        b->_copyDestinations[0]=&dr;++z.resources;
        expect(!b->submit() && !b->_WaitForCopyQueueIdle(),"keep unmarked work at destruction");
        b->q.AddRef();b->_RetireCopies();
        expect(!z.deleted && !s.calls && b->q.signals==4 && b->q.last==3,"retire resignal without blocking");
        DeferredRelease::collect();
        expect(!z.deleted && b->q.signals==4 && !s.calls,"do not reissue a successful marker");
        s.done=removed?UINT64_MAX:3;DeferredRelease::collect();
        expect(z.deleted==1&&!z.textures&&!z.resources&&!z.handles&&!DeferredRelease::pending,"retire on proof");
    }
    for(bool removed:{false,true}){
        s={};s.stall=true;Dx11wDx12SC b;
        b._copyAllocatorFenceValues={0};b._lastInteropCopyFenceValue=0;b.q.failSignals=2;
        expect(!b.submit(),"missing copy marker");
        s.done=removed?UINT64_MAX:b._lastInteropCopyFenceValue+1;
        expect(b._WaitForCopyAllocator(0)==!removed && b._WaitForCopyQueueIdle()==!removed,
               "completed or removed before retry");
        expect(b.q.signals==2 && !s.arms && !s.calls,"never rewind a fence or signal on removal");
    }
    {
        // Alternating a resize and old slot access must not keep rearming the same two targets.
        s={};s.stall=true;Dx11wDx12SC b;
        b._copyAllocatorFenceValues={2,3};b._lastInteropCopyFenceValue=3;
        expect(!b._WaitForCopyQueueIdle() && s.now==5000,"queue deadline reached");
        for(int i=0;i<30;++i)
            expect(!b._WaitForCopyAllocator(0) && !b._WaitForCopyQueueIdle(),"poll older work after timeout");
        expect(s.now==5000 && s.arms==1,"shared deadline survives older slot checks");
        s.done=2;
        expect(b._WaitForCopyAllocator(0) && !b._WaitForCopyQueueIdle(),"only the earlier slot recovered");
        s.done=3;
        expect(b._WaitForCopyQueueIdle(),"newer slot recovered");
    }
    s={};s.stall=true;Dx11wDx12SC healthy;
    healthy._copyAllocatorFenceValues={0};healthy._lastInteropCopyFenceValue=0;
    for(unsigned i=0;i<100000;i++){
        expect(healthy._WaitForCopyAllocator(0)&&healthy.submit(),"healthy copy");s.done=healthy._copyFenceValue;
    }
    expect(healthy.q.signals==100000 && healthy.q.copies==100000 && !s.calls && !s.arms,"normal path unchanged");
    std::printf("DX11 lifetime: %u checks, %u errors, healthy signals=%u waits=%u arms=%u\n",
                checks,errors,healthy.q.signals,s.calls,s.arms);
    return errors!=0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp) / "lifetime.cpp"
    source.write_text(cpp)
    flags = ["-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror"]
    if os.getenv("SANITIZE"):
        flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
    subprocess.run(["g++", *flags, str(source), "-o", str(source.with_suffix(""))], check=True)
    subprocess.run([str(source.with_suffix(""))], check=True, timeout=20)
present = func("HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present(")
assert present.index("_WaitForCopyAllocator(") < present.index("_CopyDx11BackBufferToShared(")
assert "_WaitForCopyAllocator(" not in func("bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer(")
assert "_WaitForCopyQueueIdle(" not in func("void Dx11wDx12SC::_ReleaseInteropObjects(")
assert "_copyDestinations[copySlot] = fgBackBuffer;" in func("bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer(")
assert "_DeleteAfterCopies(copiesIdle);" in func("ULONG STDMETHODCALLTYPE Dx11wDx12SC::Release(")
assert "_DeleteAfterCopies(_WaitForCopyQueueIdle());" in func("ULONG STDMETHODCALLTYPE Dx11wDx12SC::Release(")
