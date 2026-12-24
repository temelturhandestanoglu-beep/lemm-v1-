#pragma once
// Test fixture only. Own the DXGI swap chain that this process creates. Copy its current
// buffer *before* forwarding Present, never sample the desktop or inspect other applications.
#include <atomic>
#include <mutex>
#include <vector>
#include <fstream>
#include <string>
#include <dxgi1_6.h>

class PresentObserver final : public IDXGISwapChain4
{
    std::atomic<ULONG> refs {1};
    ComPtr<IDXGISwapChain4> inner;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    std::mutex gate;
    unsigned count = 0;

    void record(UINT flags)
    {
        if (flags & DXGI_PRESENT_TEST) return;
        std::lock_guard<std::mutex> lock(gate);
        auto check = [](HRESULT hr) { if (FAILED(hr)) { std::printf("Observer error %08lx\n", (unsigned long)hr); std::exit(31); } };
        ComPtr<ID3D12Resource> buffer, read;
        check(inner->GetBuffer(inner->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&buffer)));
        auto desc = buffer->GetDesc();
        if(desc.Format!=DXGI_FORMAT_R8G8B8A8_UNORM) std::exit(32);
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT layout {};
        UINT64 size=0;
        device->GetCopyableFootprints(&desc,0,1,0,&layout,nullptr,nullptr,&size);
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width=size; rd.Height=rd.DepthOrArraySize=rd.MipLevels=rd.SampleDesc.Count=1;
        rd.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        D3D12_HEAP_PROPERTIES hp {D3D12_HEAP_TYPE_READBACK};
        check(device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rd,D3D12_RESOURCE_STATE_COPY_DEST,
                                               nullptr,IID_PPV_ARGS(&read)));
        ComPtr<ID3D12CommandAllocator> a;
        ComPtr<ID3D12GraphicsCommandList> list;
        ComPtr<ID3D12Fence> fence;
        check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&a)));
        check(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,a.Get(),nullptr,IID_PPV_ARGS(&list)));
        check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)));
        D3D12_RESOURCE_BARRIER b {};
        b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={buffer.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,D3D12_RESOURCE_STATE_PRESENT,D3D12_RESOURCE_STATE_COPY_SOURCE};
        list->ResourceBarrier(1,&b);
        D3D12_TEXTURE_COPY_LOCATION dst {},src {};
        src.pResource=buffer.Get();
        src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource=read.Get(); dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; dst.PlacedFootprint=layout;
        list->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        std::swap(b.Transition.StateBefore,b.Transition.StateAfter);
        list->ResourceBarrier(1,&b);
        check(list->Close());
        ID3D12CommandList* lists[]={list.Get()};
        queue->ExecuteCommandLists(1,lists);
        check(queue->Signal(fence.Get(),1));
        HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
        check(fence->SetEventOnCompletion(1,event));
        if(WaitForSingleObject(event,120000)!=WAIT_OBJECT_0) std::exit(33);
        CloseHandle(event);
        check(device->GetDeviceRemovedReason());
        unsigned char* p=nullptr;
        check(read->Map(0,nullptr,reinterpret_cast<void**>(&p)));
#ifdef OBSERVE_RGBA
        std::ofstream full("rgba-"+std::to_string(count)+".bin",std::ios::binary);
        for (UINT y=0;y<desc.Height;y++)
            full.write(reinterpret_cast<const char*>(p+layout.Offset+y*layout.Footprint.RowPitch),4*desc.Width);
        if(!full) std::exit(45);
#endif
        int first=-1,n=0;
        std::vector<unsigned char> red(size_t(desc.Width)*desc.Height);
        for (UINT y=0;y<desc.Height;y++)
            for (UINT x=0;x<desc.Width;x++) {
                auto rgb=p+layout.Offset+y*layout.Footprint.RowPitch+4*x;
                red[y*desc.Width+x]=rgb[0];
                if(y==desc.Height/2 && rgb[0]>140 && rgb[1]<110 && rgb[2]<100) {
                    if(first<0) first=x;
                    ++n;
                }
            }
        D3D12_RANGE none {0,0};
        read->Unmap(0,&none);
        std::printf("Buffer %u x=%d width=%d\n",count,first,n);
        std::ofstream out("buffer-"+std::to_string(count++)+".u8",std::ios::binary);
        out.write(reinterpret_cast<const char*>(red.data()),red.size());
        if(!out) std::exit(34);
    }

  public:
    PresentObserver(IDXGISwapChain1* raw, ID3D12Device* d, ID3D12CommandQueue* q) : device(d), queue(q)
    {
        if(FAILED(raw->QueryInterface(IID_PPV_ARGS(&inner)))) std::exit(30);
    }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void** out) override
    {
        if (!out) return E_POINTER;
        if(id==__uuidof(IUnknown)||id==__uuidof(IDXGIObject)||id==__uuidof(IDXGIDeviceSubObject)||
           id==__uuidof(IDXGISwapChain)||id==__uuidof(IDXGISwapChain1)||id==__uuidof(IDXGISwapChain2)||
           id==__uuidof(IDXGISwapChain3)||id==__uuidof(IDXGISwapChain4)) {
            *out=static_cast<IDXGISwapChain4*>(this); AddRef(); return S_OK;
        }
        return inner->QueryInterface(id,out);
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++refs; }
    ULONG STDMETHODCALLTYPE Release() override { ULONG r=--refs; if(!r) delete this; return r; }
    HRESULT STDMETHODCALLTYPE Present(UINT a,UINT b) override { record(b); return inner->Present(a,b); }
    HRESULT STDMETHODCALLTYPE Present1(UINT a,UINT b,const DXGI_PRESENT_PARAMETERS* c) override
    { record(b); return inner->Present1(a,b,c); }
#define FORWARD(T,N,A,B) T STDMETHODCALLTYPE N A override { return inner->N B; }
    FORWARD(HRESULT,SetPrivateData,(REFGUID a,UINT b,const void* c),(a,b,c))
    FORWARD(HRESULT,SetPrivateDataInterface,(REFGUID a,const IUnknown* b),(a,b))
    FORWARD(HRESULT,GetPrivateData,(REFGUID a,UINT* b,void* c),(a,b,c))
    FORWARD(HRESULT,GetParent,(REFIID a,void** b),(a,b))
    FORWARD(HRESULT,GetDevice,(REFIID a,void** b),(a,b))
    FORWARD(HRESULT,GetBuffer,(UINT a,REFIID b,void** c),(a,b,c))
    FORWARD(HRESULT,SetFullscreenState,(BOOL a,IDXGIOutput* b),(a,b))
    FORWARD(HRESULT,GetFullscreenState,(BOOL* a,IDXGIOutput** b),(a,b))
    FORWARD(HRESULT,GetDesc,(DXGI_SWAP_CHAIN_DESC* a),(a))
    FORWARD(HRESULT,ResizeBuffers,(UINT a,UINT b,UINT c,DXGI_FORMAT d,UINT e),(a,b,c,d,e))
    FORWARD(HRESULT,ResizeTarget,(const DXGI_MODE_DESC* a),(a))
    FORWARD(HRESULT,GetContainingOutput,(IDXGIOutput** a),(a))
    FORWARD(HRESULT,GetFrameStatistics,(DXGI_FRAME_STATISTICS* a),(a))
    FORWARD(HRESULT,GetLastPresentCount,(UINT* a),(a))
    FORWARD(HRESULT,GetDesc1,(DXGI_SWAP_CHAIN_DESC1* a),(a))
    FORWARD(HRESULT,GetFullscreenDesc,(DXGI_SWAP_CHAIN_FULLSCREEN_DESC* a),(a))
    FORWARD(HRESULT,GetHwnd,(HWND* a),(a))
    FORWARD(HRESULT,GetCoreWindow,(REFIID a,void** b),(a,b))
    FORWARD(BOOL,IsTemporaryMonoSupported,(),())
    FORWARD(HRESULT,GetRestrictToOutput,(IDXGIOutput** a),(a))
    FORWARD(HRESULT,SetBackgroundColor,(const DXGI_RGBA* a),(a))
    FORWARD(HRESULT,GetBackgroundColor,(DXGI_RGBA* a),(a))
    FORWARD(HRESULT,SetRotation,(DXGI_MODE_ROTATION a),(a))
    FORWARD(HRESULT,GetRotation,(DXGI_MODE_ROTATION* a),(a))
    FORWARD(HRESULT,SetSourceSize,(UINT a,UINT b),(a,b))
    FORWARD(HRESULT,GetSourceSize,(UINT* a,UINT* b),(a,b))
    FORWARD(HRESULT,SetMaximumFrameLatency,(UINT a),(a))
    FORWARD(HRESULT,GetMaximumFrameLatency,(UINT* a),(a))
    FORWARD(HANDLE,GetFrameLatencyWaitableObject,(),())
    FORWARD(HRESULT,SetMatrixTransform,(const DXGI_MATRIX_3X2_F* a),(a))
    FORWARD(HRESULT,GetMatrixTransform,(DXGI_MATRIX_3X2_F* a),(a))
    FORWARD(UINT,GetCurrentBackBufferIndex,(),())
    FORWARD(HRESULT,CheckColorSpaceSupport,(DXGI_COLOR_SPACE_TYPE a,UINT* b),(a,b))
    FORWARD(HRESULT,SetColorSpace1,(DXGI_COLOR_SPACE_TYPE a),(a))
    FORWARD(HRESULT,ResizeBuffers1,(UINT a,UINT b,UINT c,DXGI_FORMAT d,UINT e,const UINT* f,IUnknown* const* g),(a,b,c,d,e,f,g))
    FORWARD(HRESULT,SetHDRMetaData,(DXGI_HDR_METADATA_TYPE a,UINT b,void* c),(a,b,c))
#undef FORWARD
};

// InitFromSwapChain can recreate the application chain. Supply the factory on the
// descriptor path instead, so both the queue and the final buffer belong to this chain.
class LabFactory final : public IDXGIFactory6
{
    std::atomic<ULONG> refs {1};
    ComPtr<IDXGIFactory6> inner;
    HRESULT wrap(IUnknown* object, IDXGISwapChain1* raw, IDXGISwapChain1** out)
    {
        ComPtr<ID3D12CommandQueue> q;
        ComPtr<ID3D12Device> d;
        if(FAILED(object->QueryInterface(IID_PPV_ARGS(&q))) || FAILED(q->GetDevice(IID_PPV_ARGS(&d))))
            return E_NOINTERFACE;
        *out=new PresentObserver(raw,d.Get(),q.Get());
        std::puts("Lab factory: observing the XeFG presentation queue");
        return S_OK;
    }
  public:
    LabFactory(IDXGIFactory4* base) { if(FAILED(base->QueryInterface(IID_PPV_ARGS(&inner)))) std::exit(40); }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void** out) override
    {
        if(!out) return E_POINTER;
        if(id==__uuidof(IUnknown)||id==__uuidof(IDXGIObject)||id==__uuidof(IDXGIFactory)||
           id==__uuidof(IDXGIFactory1)||id==__uuidof(IDXGIFactory2)||id==__uuidof(IDXGIFactory3)||
           id==__uuidof(IDXGIFactory4)||id==__uuidof(IDXGIFactory5)||id==__uuidof(IDXGIFactory6)) {
            *out=static_cast<IDXGIFactory6*>(this); AddRef(); return S_OK;
        }
        *out=nullptr;
        return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++refs; }
    ULONG STDMETHODCALLTYPE Release() override { ULONG r=--refs; if(!r) delete this; return r; }
    HRESULT STDMETHODCALLTYPE CreateSwapChainForHwnd(IUnknown* q,HWND hwnd,const DXGI_SWAP_CHAIN_DESC1* desc,
       const DXGI_SWAP_CHAIN_FULLSCREEN_DESC* fs,IDXGIOutput* output,IDXGISwapChain1** result) override
    {
        ComPtr<IDXGISwapChain1> raw;
        HRESULT hr=inner->CreateSwapChainForHwnd(q,hwnd,desc,fs,output,&raw);
        return FAILED(hr)?hr:wrap(q,raw.Get(),result);
    }
    HRESULT STDMETHODCALLTYPE CreateSwapChain(IUnknown* q,DXGI_SWAP_CHAIN_DESC* desc,IDXGISwapChain** out) override
    {
        ComPtr<IDXGISwapChain> chain;
        ComPtr<IDXGISwapChain1> raw;
        HRESULT hr=inner->CreateSwapChain(q,desc,&chain);
        if(FAILED(hr)) return hr;
        if(FAILED(chain.As(&raw))) return E_NOINTERFACE;
        IDXGISwapChain1* result=nullptr;
        hr=wrap(q,raw.Get(),&result);
        *out=result;
        return hr;
    }
#define FORWARD(T,N,A,B) T STDMETHODCALLTYPE N A override { return inner->N B; }
    FORWARD(HRESULT,SetPrivateData,(REFGUID a,UINT b,const void* c),(a,b,c))
    FORWARD(HRESULT,SetPrivateDataInterface,(REFGUID a,const IUnknown* b),(a,b))
    FORWARD(HRESULT,GetPrivateData,(REFGUID a,UINT* b,void* c),(a,b,c))
    FORWARD(HRESULT,GetParent,(REFIID a,void** b),(a,b))
    FORWARD(HRESULT,EnumAdapters,(UINT a,IDXGIAdapter** b),(a,b))
    FORWARD(HRESULT,MakeWindowAssociation,(HWND a,UINT b),(a,b))
    FORWARD(HRESULT,GetWindowAssociation,(HWND* a),(a))
    FORWARD(HRESULT,CreateSoftwareAdapter,(HMODULE a,IDXGIAdapter** b),(a,b))
    FORWARD(HRESULT,EnumAdapters1,(UINT a,IDXGIAdapter1** b),(a,b))
    FORWARD(BOOL,IsCurrent,(),())
    FORWARD(BOOL,IsWindowedStereoEnabled,(),())
    FORWARD(HRESULT,CreateSwapChainForCoreWindow,(IUnknown* a,IUnknown* b,const DXGI_SWAP_CHAIN_DESC1* c,IDXGIOutput* d,IDXGISwapChain1** e),(a,b,c,d,e))
    FORWARD(HRESULT,GetSharedResourceAdapterLuid,(HANDLE a,LUID* b),(a,b))
    FORWARD(HRESULT,RegisterStereoStatusWindow,(HWND a,UINT b,DWORD* c),(a,b,c))
    FORWARD(HRESULT,RegisterStereoStatusEvent,(HANDLE a,DWORD* b),(a,b))
    FORWARD(void,UnregisterStereoStatus,(DWORD a),(a))
    FORWARD(HRESULT,RegisterOcclusionStatusWindow,(HWND a,UINT b,DWORD* c),(a,b,c))
    FORWARD(HRESULT,RegisterOcclusionStatusEvent,(HANDLE a,DWORD* b),(a,b))
    FORWARD(void,UnregisterOcclusionStatus,(DWORD a),(a))
    FORWARD(HRESULT,CreateSwapChainForComposition,(IUnknown* a,const DXGI_SWAP_CHAIN_DESC1* b,IDXGIOutput* c,IDXGISwapChain1** d),(a,b,c,d))
    FORWARD(UINT,GetCreationFlags,(),())
    FORWARD(HRESULT,EnumAdapterByLuid,(LUID a,REFIID b,void** c),(a,b,c))
    FORWARD(HRESULT,EnumWarpAdapter,(REFIID a,void** b),(a,b))
    FORWARD(HRESULT,CheckFeatureSupport,(DXGI_FEATURE a,void* b,UINT c),(a,b,c))
    FORWARD(HRESULT,EnumAdapterByGpuPreference,(UINT a,DXGI_GPU_PREFERENCE b,REFIID c,void** d),(a,b,c,d))
#undef FORWARD
};
