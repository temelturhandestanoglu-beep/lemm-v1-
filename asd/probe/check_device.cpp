#define CINTERFACE
#include <windows.h>
#include <d3d12.h>
#include <cstddef>
static_assert(offsetof(ID3D12DeviceVtbl,CreateGraphicsPipelineState)==10*sizeof(void*));
static_assert(offsetof(ID3D12DeviceVtbl,CreateComputePipelineState)==11*sizeof(void*));
static_assert(offsetof(ID3D12Device2Vtbl,CreatePipelineState)==47*sizeof(void*));
