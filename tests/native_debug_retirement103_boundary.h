// Native D3D12 object factories/draw calls are the only renderer collaborators
// replaced here. Resource refs, actual Render logic and maintenance stay real.
#include <climits>
#include <string>
#include <cstring>
#include <iostream>
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=-2,DXGI_ERROR_INVALID_CALL=-3;
inline bool closeFails103=false;
struct ID3D12CommandAllocator:IUnknown{};
struct ID3D12RootSignature:IUnknown{};
struct ID3D12PipelineState:IUnknown{};
struct D3D12_CPU_DESCRIPTOR_HANDLE{uintptr_t ptr=1;};
struct D3D12_GPU_DESCRIPTOR_HANDLE{uint64_t ptr=1;};
struct ID3D12DescriptorHeap:IUnknown{
 D3D12_CPU_DESCRIPTOR_HANDLE GetCPUDescriptorHandleForHeapStart(){return {};}
 D3D12_GPU_DESCRIPTOR_HANDLE GetGPUDescriptorHandleForHeapStart(){return {};}
};
constexpr unsigned D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=~0u;
constexpr unsigned D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=0,D3D12_SRV_DIMENSION_TEXTURE2D=0;
constexpr unsigned D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING=0,D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST=0;
struct D3D12_RESOURCE_BARRIER{unsigned Type=0;struct{ID3D12Resource* pResource=nullptr;unsigned Subresource=0;
 D3D12_RESOURCE_STATES StateBefore=0,StateAfter=0;}Transition;};
struct D3D12_TEXTURE_COPY_LOCATION{ID3D12Resource* pResource=nullptr;unsigned Type=0,SubresourceIndex=0;};
struct D3D12_SHADER_RESOURCE_VIEW_DESC{DXGI_FORMAT Format=DXGI_FORMAT_UNKNOWN;unsigned ViewDimension=0,Shader4ComponentMapping=0;
 struct{unsigned MipLevels=0;}Texture2D;};
struct D3D12_VIEWPORT{float x,y,width,height,minDepth,maxDepth;};
struct D3D12_RECT{LONG left,top,right,bottom;};
struct ID3D12CommandList:IUnknown{};
struct ID3D12GraphicsCommandList:ID3D12CommandList{
 unsigned GetType(){return D3D12_COMMAND_LIST_TYPE_DIRECT;}
 HRESULT GetDevice(void*,void** out){*out=nullptr;return E_FAIL;}
 HRESULT Close(){return closeFails103?E_FAIL:S_OK;}
 template<class... T> void ResourceBarrier(T...){}
 template<class... T> void CopyTextureRegion(T...){}
 template<class... T> void SetDescriptorHeaps(T...){}
 template<class... T> void SetGraphicsRootSignature(T...){}
 template<class... T> void SetPipelineState(T...){}
 template<class... T> void SetGraphicsRootDescriptorTable(T...){}
 template<class... T> void RSSetViewports(T...){}
 template<class... T> void RSSetScissorRects(T...){}
 template<class... T> void OMSetRenderTargets(T...){}
 template<class... T> void IASetPrimitiveTopology(T...){}
 template<class... T> void DrawInstanced(T...){}
};
template<class T> Microsoft::WRL::ComPtr<T> MakeNative103(){
 auto* value=new T;Microsoft::WRL::ComPtr<T> owned=value;value->Release();return owned;
}
inline HRESULT ID3D12Resource::GetDevice(void*,void** out){*out=device;if(!device)return E_FAIL;device->AddRef();return S_OK;}
inline HRESULT ID3D12Device::CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC* d,int,void*,void*,void** out){
 auto* value=new ID3D12Resource;value->device=this;value->desc=*d;*out=value;return S_OK;
}
struct IDXGISwapChain:IUnknown{
 ID3D12Resource back;
 explicit IDXGISwapChain(ID3D12Device* d){back.device=d;}
 UINT GetCurrentBackBufferIndex(){return 0;}
 HRESULT GetBuffer(UINT,void*,void** out){*out=&back;back.AddRef();return S_OK;}
};
using IDXGISwapChain3=IDXGISwapChain;
inline unsigned nativeResizeCalls103=0;
inline HRESULT NativeResize103(IDXGISwapChain* chain){++nativeResizeCalls103;return chain->back.refs==1?S_OK:DXGI_ERROR_INVALID_CALL;}
inline HRESULT WaitForGPUIdle(){return S_OK;}
inline HRESULT o_FGSCResizeBuffers(IDXGISwapChain* chain,UINT,UINT,UINT,DXGI_FORMAT,UINT){return NativeResize103(chain);}
inline HRESULT o_FGSCResizeBuffers1(IDXGISwapChain* chain,UINT,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown* const*){return NativeResize103(chain);}
namespace DlssNr::LegacyFrame{inline void ResizeColor(IDXGISwapChain*){}}
