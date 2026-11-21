#include "shim/pch.h"
// Force a real post-GetDevice return address inside this owned module.
extern "C" __declspec(dllexport) __declspec(noinline)
HRESULT WINAPI FixtureGetDevice(IDXGIDeviceSubObject* object, const GUID* iid, void** out)
{
    if (!object || !iid) return E_POINTER;
    volatile HRESULT result = object->GetDevice(*iid, out);
    return result;
}
