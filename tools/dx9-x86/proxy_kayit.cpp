// Lemmylevni kare kaydı sürümü (araştırma) için 32-bit d3d9.dll. proxy.cpp'yi değiştirmeden olduğu gibi içerir ve
// üstüne kare kaydını ekler (depth_capture9.h): Pause yalnız renk (A), Scroll Lock renk + derinlik (B).
//
// proxy.cpp'nin vtable kancaları (Present, Reset, PresentEx, ResetEx) kurulduktan sonra aynı yuvalara bu dosyanın
// sarmalayıcıları konur; sarmalayıcı kaydı çalıştırıp proxy.cpp'nin kancasını çağırır. Bu dll yalnız KUR.bat'te
// "kare kaydı" seçilince kurulur; normal kurulum proxy.cpp'den derlenen d3d9.dll'i kullanır.
#include "proxy.cpp"
#include "depth_capture9.h"

namespace
{
namespace kayit
{
Create9 nextCreate = nullptr;
Create9Ex nextCreateEx = nullptr;
Present9 nextPresent = nullptr;
Present9Ex nextPresentEx = nullptr;
PresentChain nextChain = nullptr;
Reset9 nextReset = nullptr;
Reset9Ex nextResetEx = nullptr;

void Grab(IDirect3DDevice9* device)
{
    ComPtr<IDirect3DSurface9> back;
    if (SUCCEEDED(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back)))
    {
        std::lock_guard guard(lock);
        derinlik::OnPresent(device, back.Get());
    }
}
void Drop(IDirect3DDevice9* device)
{
    std::lock_guard guard(lock);
    if (device == derinlik::state.device)
        derinlik::Stop("oyun aygıtı sıfırlandı (Reset)");
}
HRESULT STDMETHODCALLTYPE Present(IDirect3DDevice9* device, const RECT* source, const RECT* dest, HWND window,
                                  const RGNDATA* dirty)
{
    if (!inPresent)
        Grab(device);
    return nextPresent(device, source, dest, window, dirty);
}
HRESULT STDMETHODCALLTYPE PresentEx(IDirect3DDevice9Ex* device, const RECT* source, const RECT* dest, HWND window,
                                    const RGNDATA* dirty, DWORD flags)
{
    if (!inPresent && !(flags & D3DPRESENT_DONOTFLIP))
        Grab(device);
    return nextPresentEx(device, source, dest, window, dirty, flags);
}
// Takas zincirinin kendi Present'i: bazı oyunlar kareyi aygıt yerine buradan sunar.
HRESULT STDMETHODCALLTYPE ChainPresent(IDirect3DSwapChain9* chain, const RECT* source, const RECT* dest, HWND window,
                                       const RGNDATA* dirty, DWORD flags)
{
    ComPtr<IDirect3DDevice9> device;
    if (!inPresent && SUCCEEDED(chain->GetDevice(&device)))
        Grab(device.Get());
    return nextChain(chain, source, dest, window, dirty, flags);
}
HRESULT STDMETHODCALLTYPE Reset(IDirect3DDevice9* device, D3DPRESENT_PARAMETERS* params)
{
    Drop(device);
    return nextReset(device, params);
}
HRESULT STDMETHODCALLTYPE ResetEx(IDirect3DDevice9Ex* device, D3DPRESENT_PARAMETERS* params, D3DDISPLAYMODEEX* mode)
{
    Drop(device);
    return nextResetEx(device, params, mode);
}

// proxy.cpp aygıtı kancaladıktan sonra: yuvadaki (proxy.cpp'nin) kancayı sıradaki yapıp bizimkini koyar.
void Wrap(IDirect3DDevice9* device)
{
    std::lock_guard guard(lock);
    auto table = *reinterpret_cast<void***>(device);
    Hook(&table[17], reinterpret_cast<void*>(Present), reinterpret_cast<void**>(&nextPresent));
    Hook(&table[16], reinterpret_cast<void*>(Reset), reinterpret_cast<void**>(&nextReset));
    ComPtr<IDirect3DSwapChain9> chain;
    if (SUCCEEDED(device->GetSwapChain(0, &chain)))
        Hook(&(*reinterpret_cast<void***>(chain.Get()))[3], reinterpret_cast<void*>(ChainPresent),
             reinterpret_cast<void**>(&nextChain));
    ComPtr<IDirect3DDevice9Ex> ex;
    if (SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&ex))))
    {
        auto entries = *reinterpret_cast<void***>(ex.Get());
        Hook(&entries[121], reinterpret_cast<void*>(PresentEx), reinterpret_cast<void**>(&nextPresentEx));
        Hook(&entries[132], reinterpret_cast<void*>(ResetEx), reinterpret_cast<void**>(&nextResetEx));
    }
    Log("kare kaydı sürümü: aygıt %p, Pause renk, Scroll Lock renk + derinlik", device);
}
HRESULT STDMETHODCALLTYPE Create(IDirect3D9* api, UINT adapter, D3DDEVTYPE type, HWND window, DWORD flags,
                                 D3DPRESENT_PARAMETERS* params, IDirect3DDevice9** out)
{
    const HRESULT result = nextCreate(api, adapter, type, window, flags, params, out);
    if (SUCCEEDED(result) && out && *out)
        Wrap(*out);
    return result;
}
HRESULT STDMETHODCALLTYPE CreateEx(IDirect3D9Ex* api, UINT adapter, D3DDEVTYPE type, HWND window, DWORD flags,
                                   D3DPRESENT_PARAMETERS* params, D3DDISPLAYMODEEX* mode, IDirect3DDevice9Ex** out)
{
    const HRESULT result = nextCreateEx(api, adapter, type, window, flags, params, mode, out);
    if (SUCCEEDED(result) && out && *out)
        Wrap(*out);
    return result;
}
// proxy.cpp IDirect3D9'u kancaladıktan sonra (HookApi): CreateDevice yuvasına bizimkini koyar.
void WrapApi(IDirect3D9* api)
{
    if (!api)
        return;
    std::lock_guard guard(lock);
    auto table = *reinterpret_cast<void***>(api);
    if (table[16] == reinterpret_cast<void*>(HookCreate))   // proxy.cpp kancaladıysa ([Dx9X86] Enabled)
        Hook(&table[16], reinterpret_cast<void*>(Create), reinterpret_cast<void**>(&nextCreate));
    ComPtr<IDirect3D9Ex> ex;
    if (SUCCEEDED(api->QueryInterface(IID_PPV_ARGS(&ex))))
    {
        auto entries = *reinterpret_cast<void***>(ex.Get());
        if (entries[20] == reinterpret_cast<void*>(HookCreateEx))
            Hook(&entries[20], reinterpret_cast<void*>(CreateEx), reinterpret_cast<void**>(&nextCreateEx));
    }
}
} // namespace kayit
} // namespace

extern "C" IDirect3D9* WINAPI _KayitDirect3DCreate9(UINT version)
{
    IDirect3D9* api = _Direct3DCreate9(version);
    kayit::WrapApi(api);
    return api;
}
extern "C" HRESULT WINAPI _KayitDirect3DCreate9Ex(UINT version, IDirect3D9Ex** out)
{
    const HRESULT result = _Direct3DCreate9Ex(version, out);
    if (SUCCEEDED(result) && out)
        kayit::WrapApi(*out);
    return result;
}
extern "C" IDirect3D9* WINAPI _KayitDirect3DCreate9On12(UINT version, D3D9ON12_ARGS* args, UINT count)
{
    IDirect3D9* api = _Direct3DCreate9On12(version, args, count);
    kayit::WrapApi(api);
    return api;
}
extern "C" HRESULT WINAPI _KayitDirect3DCreate9On12Ex(UINT version, D3D9ON12_ARGS* args, UINT count, IDirect3D9Ex** out)
{
    const HRESULT result = _Direct3DCreate9On12Ex(version, args, count, out);
    if (SUCCEEDED(result) && out)
        kayit::WrapApi(*out);
    return result;
}
