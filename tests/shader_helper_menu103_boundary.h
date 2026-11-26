#pragma once
// Driver Reset/final Release callbacks enter the actual shared use registry.
// Native hook installation and queue-fence acquisition have their own tests.
HRESULT ID3D12GraphicsCommandList::Reset(ID3D12CommandAllocator*,ID3D12PipelineState*)
{
    ++resets;
    if(FAILED(resetResult))return resetResult;
    auto& uses=FrameLifecycle::Dx12::Uses();const auto id=reinterpret_cast<std::uintptr_t>(this);
    uses.Reset(id);assert(uses.Open(id));return S_OK;
}
ULONG ID3D12GraphicsCommandList::Release()
{
    const auto remaining=IUnknown::Release();
    if(!remaining)FrameLifecycle::Dx12::Uses().Released(reinterpret_cast<std::uintptr_t>(this));
    return remaining;
}
constexpr unsigned NUM_BACK_BUFFERS=2;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=-2;
constexpr int ImTextureID_Invalid=0;
using HANDLE=void*;
inline bool CloseHandle(HANDLE){return true;}
#define SAFE_RELEASE(p) do{if(p){(p)->Release();(p)=nullptr;}}while(false)
inline bool g_menuCleanupPending=false,g_menuCleanupClearQueue=false;
inline FrameLifecycle::Dx12::RecordingUse103 g_menuCleanupRecording103;
inline bool g_menuRecordingEnded103=false;
inline HRESULT menuPrepareResult=S_OK;
static HRESULT PrepareMenuCleanup(bool,bool){return menuPrepareResult;}
inline ID3D12Resource* g_mainRenderTargetResource[NUM_BACK_BUFFERS]{};
inline ID3D12CommandAllocator* g_commandAllocators[NUM_BACK_BUFFERS]{};
inline ID3D12GraphicsCommandList* g_pd3dCommandList=nullptr;
inline ID3D12Device* g_pd3dDeviceParam=nullptr;
inline ID3D12DescriptorHeap* g_pd3dSrvDescHeap=nullptr;
inline ID3D12DescriptorHeap* g_pd3dRtvDescHeap=nullptr;
inline ID3D12CommandQueue* g_pd3dCommandQueue=nullptr;
inline IUnknown* currentSCCommandQueue=nullptr;
inline ID3D12Fence* g_menuFence=nullptr;
inline HANDLE g_menuFenceEvent=nullptr;
inline UINT64 g_menuFenceValue=0,g_menuLastSubmittedValue=0,g_allocatorFenceValues[NUM_BACK_BUFFERS]{};
inline UINT g_menuSlot=0;
inline bool _dx12Device=false,_isInited=false,blurReleasedAfterRecording=false;
struct DummyHeapAllocator{void Destroy(){}};
inline DummyHeapAllocator g_pd3dSrvDescHeapAlloc;
struct DummyMenuBlur
{
    ID3D12DescriptorHeap* heap;
    explicit DummyMenuBlur(ID3D12DescriptorHeap* p):heap(p){heap->AddRef();}
    ~DummyMenuBlur(){blurReleasedAfterRecording=FrameLifecycle::Dx12::Uses().CanReuse(heap);heap->Release();}
};
inline std::unique_ptr<DummyMenuBlur> g_menuBlur;
namespace MenuCommon{inline void SetBackgroundBlur(int){}}
namespace MenuOverlayBase{inline bool IsInited(){return false;}}
namespace ImGui{struct IO{void* BackendRendererUserData=nullptr;};inline IO& GetIO(){static IO io;return io;}}
inline void ImGui_ImplDX12_Shutdown(bool){}
inline void RetireMenuGeneration(){}
