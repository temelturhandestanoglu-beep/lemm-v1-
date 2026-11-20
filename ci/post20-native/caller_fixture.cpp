#include "shim/pch.h"
#include <dxgi1_6.h>
#include "DanielHostContract.h"

// This DLL is a test caller and ABI observer, NOT NeuralHub/Daniel.
extern "C" __declspec(dllexport) __declspec(noinline)
HRESULT WINAPI FixtureGetDevice(IDXGIDeviceSubObject* object, const GUID* iid, void** output)
{
    if (!object || !iid) return E_POINTER;
    const HRESULT result = object->GetDevice(*iid, output);
    // The post-call volatile write prevents tail-call elimination. The actual
    // _ReturnAddress observed by production code must lie inside this DLL.
    volatile HRESULT observed = result;
    return observed;
}

namespace
{
unsigned mode = 0, starts = 0;
const DanielRuntime::Contract::HostArgs* retained = nullptr;
}
extern "C" __declspec(dllexport) void FixtureMode(unsigned value)
{ mode = value; starts = 0; retained = nullptr; }
extern "C" __declspec(dllexport) std::uint32_t FixtureAbi()
{ return mode == 3 ? 2u : 1u; }
extern "C" __declspec(dllexport) const char* FixtureVersion()
{ return mode == 4 ? nullptr : mode == 1 ? "v0.10.0-pre.1" : "v0.9.0-pre3"; }
extern "C" __declspec(dllexport) int FixtureStart(const DanielRuntime::Contract::HostArgs* args)
{ ++starts; retained = args; return mode == 2 ? 0 : 1; }
extern "C" __declspec(dllexport) unsigned FixtureStartCalls() { return starts; }
extern "C" __declspec(dllexport) const DanielRuntime::Contract::HostArgs* FixtureRetainedArgs()
{ return retained; }
