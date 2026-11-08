// The declarations of the Windows SDK's d3d9on12.h that proxy.cpp uses, for mingw-w64, whose headers lack it. The
// proxy only passes the arguments through to the system d3d9.dll.
#pragma once
#include <d3d9.h>
#define MAX_D3D9ON12_QUEUES 2
typedef struct _D3D9ON12_ARGS
{
    BOOL Enable9On12;
    IUnknown* pD3D12Device;
    IUnknown* ppD3D12Queues[MAX_D3D9ON12_QUEUES];
    UINT NumQueues;
    UINT NodeMask;
} D3D9ON12_ARGS;
extern "C" IDirect3D9* WINAPI Direct3DCreate9On12(UINT SDKVersion, D3D9ON12_ARGS* pOverrideList,
                                                  UINT NumOverrideEntries);
extern "C" HRESULT WINAPI Direct3DCreate9On12Ex(UINT SDKVersion, D3D9ON12_ARGS* pOverrideList, UINT NumOverrideEntries,
                                               IDirect3D9Ex** ppOutputInterface);
// Also missing from mingw-w64's d3d9.h.
#ifndef D3DPRESENT_DONOTFLIP
#define D3DPRESENT_DONOTFLIP 0x00000004L
#endif
