#pragma once
#include <cstdint>
#include <vector>
#include <functional>
using UINT=unsigned;using UINT64=uint64_t;
#define IID_PPV_ARGS(x) x
#define SUCCEEDED(x) ((x)>=0)
struct ID3D12Device{void Release(){}};
inline ID3D12Device defaultDevice;

enum D3D12_RESOURCE_STATES{D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1,D3D12_RESOURCE_STATE_COPY_SOURCE=2,D3D12_RESOURCE_STATE_COPY_DEST=3,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=4};
enum DXGI_FORMAT{DXGI_FORMAT_UNKNOWN,DXGI_FORMAT_R8G8B8A8_UNORM,DXGI_FORMAT_R8G8B8A8_UNORM_SRGB,DXGI_FORMAT_R8G8B8A8_TYPELESS,DXGI_FORMAT_B8G8R8A8_UNORM,DXGI_FORMAT_B8G8R8A8_UNORM_SRGB,DXGI_FORMAT_B8G8R8A8_TYPELESS,DXGI_FORMAT_B8G8R8X8_UNORM,DXGI_FORMAT_B8G8R8X8_UNORM_SRGB,DXGI_FORMAT_B8G8R8X8_TYPELESS,DXGI_FORMAT_R10G10B10A2_UNORM,DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_R16G16B16A16_UNORM,DXGI_FORMAT_R16G16B16A16_TYPELESS,DXGI_FORMAT_R32G32B32A32_FLOAT};
enum {D3D12_RESOURCE_DIMENSION_TEXTURE2D=2,D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=1,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=0x7fffffff,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=0};
struct D3D12_RESOURCE_DESC {int Dimension=2;UINT64 Width=8;UINT Height=4;unsigned DepthOrArraySize=1,MipLevels=1;struct{unsigned Count=1,Quality=0;} SampleDesc;DXGI_FORMAT Format=DXGI_FORMAT_R8G8B8A8_UNORM;};
struct ID3D12Resource {int pixel=0;ID3D12Device* device=&defaultDevice;int GetDevice(ID3D12Device** p){*p=device;return 0;}D3D12_RESOURCE_DESC desc{};D3D12_RESOURCE_STATES state=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;auto GetDesc(){return desc;}};
struct D3D12_RESOURCE_BARRIER {int Type;struct{ID3D12Resource* pResource;unsigned Subresource;D3D12_RESOURCE_STATES StateBefore,StateAfter;}Transition;};
struct D3D12_TEXTURE_COPY_LOCATION {ID3D12Resource* pResource;int Type;unsigned SubresourceIndex;};
struct ID3D12GraphicsCommandList {ID3D12Device* device=&defaultDevice;int GetDevice(ID3D12Device** p){*p=device;return 0;}std::vector<std::function<void()>> commands;void ResourceBarrier(unsigned,const D3D12_RESOURCE_BARRIER* b){auto x=*b;commands.push_back([x]{if(x.Transition.pResource->state!=x.Transition.StateBefore)throw 1;x.Transition.pResource->state=x.Transition.StateAfter;});}void CopyTextureRegion(const D3D12_TEXTURE_COPY_LOCATION* d,unsigned,unsigned,unsigned,const D3D12_TEXTURE_COPY_LOCATION* s,const void*){auto a=d->pResource,b=s->pResource;commands.push_back([a,b]{a->pixel=b->pixel;});}void Execute(){for(auto& c:commands)c();}};
struct ID3D12CommandQueue{};
