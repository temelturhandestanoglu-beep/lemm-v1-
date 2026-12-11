// Lemmylevni kare kaydı, yalnız D3D9 (32-bit), ayrı d3d9.dll sürümü (proxy_kayit.cpp; KUR.bat'te isteğe bağlı).
//
// A: Pause/Break oyunun sonraki 45 karesinin rengini kaydeder.
// B: Scroll Lock oyunun sonraki 30 karesinin rengini ve derinliğini kaydeder (N3 hareket araştırması). D3D9'da derinlik
// tamponu okunamaz; okunabilmesi için kayıt süresince oyunun ana derinlik tamponunun yerine aynı boyutta bir INTZ
// dokusu konur (AMD ve NVIDIA sürücülerinin desteklediği, gölgelendiriciden okunabilen derinlik biçimi; 24-bit
// derinlik + 8-bit stencil). Oyun o dokuya yazar; Present'te doku bir gölgelendiriciyle R32F hedefe çizilip okunur.
// Kayıt bitince oyunun kendi tamponu geri konur.
//
// - Tuşa basılmadıkça hiçbir şey değişmez: SetDepthStencilSurface ve GetDepthStencilSurface kancaları ilk basışta
//   kurulur ve kayıt dışında çağrıları olduğu gibi geçirir.
// - Çoklu örnekli (AA açık) derinlik tamponu desteklenmez; kayıt başlamaz ve günlüğe yazılır.
// - Reset (çözünürlük değişimi, alt-tab) kaydı durdurur ve oyunun tamponunu geri koyar.
// - Çıktı: OptiScaler64\Lemmylevni-Kareler\<tarih-saat>-derinlik: kare-NNN.png (yarım çözünürlük gri), derinlik-NNN.png
//   (yarım çözünürlük, 24-bit derinlik RGB'ye paketli: d = (R*65536 + G*256 + B) / 16777215), renk-000.png, bilgi.txt.
#pragma once
#include <d3dcompiler.h>
#include <wincodec.h>
#include <memory>
#include <string>
#include <thread>
#include <vector>

namespace
{
namespace derinlik
{
constexpr D3DFORMAT INTZ = static_cast<D3DFORMAT>(MAKEFOURCC('I', 'N', 'T', 'Z'));
constexpr uint32_t CountA = 45, CountB = 30;

using SetDS = HRESULT(STDMETHODCALLTYPE*)(IDirect3DDevice9*, IDirect3DSurface9*);
using GetDS = HRESULT(STDMETHODCALLTYPE*)(IDirect3DDevice9*, IDirect3DSurface9**);
SetDS setDS = nullptr;
GetDS getDS = nullptr;

struct State
{
    IDirect3DDevice9* device = nullptr;
    bool active = false, keyDownA = false, keyDownB = false, depthMode = false;
    uint32_t count = 0;
    uint32_t frame = 0, saved = 0;
    UINT width = 0, height = 0;
    ComPtr<IDirect3DSurface9> original;      // oyunun derinlik tamponu
    ComPtr<IDirect3DTexture9> intz;
    ComPtr<IDirect3DSurface9> ours;          // intz'nin 0. katı: kayıt süresince oyunun derinlik tamponu
    ComPtr<IDirect3DSurface9> depthRt, depthSys, colorRt, colorSys;
    ComPtr<IDirect3DPixelShader9> shader;
    std::filesystem::path dir;
    std::vector<std::vector<uint8_t>> gray, depth;
    std::vector<uint8_t> color;
    std::vector<LONGLONG> when;
    std::thread writer;
};
State& state = *new State; // DllMain'de yok edilmez (proxy.cpp'deki bridge gibi)

HRESULT STDMETHODCALLTYPE HookSet(IDirect3DDevice9* device, IDirect3DSurface9* surface)
{
    if (state.active && device == state.device && surface && surface == state.original.Get())
        surface = state.ours.Get();
    return setDS(device, surface);
}
HRESULT STDMETHODCALLTYPE HookGet(IDirect3DDevice9* device, IDirect3DSurface9** out)
{
    const HRESULT hr = getDS(device, out);
    if (SUCCEEDED(hr) && out && *out && state.active && device == state.device && *out == state.ours.Get())
    {
        (*out)->Release();
        *out = state.original.Get();
        (*out)->AddRef();
    }
    return hr;
}

void Beep(bool ok) { MessageBeep(ok ? MB_ICONASTERISK : MB_ICONHAND); }

// Kaydı bitirir: oyunun tamponunu geri koyar, D3D nesnelerini bırakır. Reset'ten önce de çağrılır.
void Stop(const char* why)
{
    auto& s = state;
    if (!s.active)
        return;
    ComPtr<IDirect3DSurface9> current;
    if (s.depthMode && getDS && SUCCEEDED(getDS(s.device, &current)) && current.Get() == s.ours.Get())
        setDS(s.device, s.original.Get());
    s.active = false;
    s.ours.Reset(), s.intz.Reset(), s.original.Reset();
    s.depthRt.Reset(), s.depthSys.Reset(), s.colorRt.Reset(), s.colorSys.Reset();
    Log("kare kaydı (%s) bitti: %s, %u kare", s.depthMode ? "derinlik" : "renk", why, s.saved);
}

bool Png(const std::filesystem::path& path, const void* data, UINT w, UINT h, UINT stride, REFWICPixelFormatGUID pixel)
{
    ComPtr<IWICImagingFactory> factory;
    ComPtr<IWICStream> stream;
    ComPtr<IWICBitmapEncoder> encoder;
    ComPtr<IWICBitmapFrameEncode> frame;
    WICPixelFormatGUID format = pixel;
    return SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&factory))) &&
           SUCCEEDED(factory->CreateStream(&stream)) &&
           SUCCEEDED(stream->InitializeFromFilename(path.c_str(), GENERIC_WRITE)) &&
           SUCCEEDED(factory->CreateEncoder(GUID_ContainerFormatPng, nullptr, &encoder)) &&
           SUCCEEDED(encoder->Initialize(stream.Get(), WICBitmapEncoderNoCache)) &&
           SUCCEEDED(encoder->CreateNewFrame(&frame, nullptr)) && SUCCEEDED(frame->Initialize(nullptr)) &&
           SUCCEEDED(frame->SetSize(w, h)) && SUCCEEDED(frame->SetPixelFormat(&format)) && format == pixel &&
           SUCCEEDED(frame->WritePixels(h, stride, stride * h, static_cast<BYTE*>(const_cast<void*>(data)))) &&
           SUCCEEDED(frame->Commit()) && SUCCEEDED(encoder->Commit());
}

bool CompileShader(IDirect3DDevice9* device)
{
    wchar_t path[MAX_PATH + 32] {};
    const UINT n = GetSystemDirectoryW(path, MAX_PATH);
    if (!n || n >= MAX_PATH)
        return false;
    lstrcatW(path, L"\\d3dcompiler_47.dll");
    const HMODULE compiler = LoadLibraryW(path);
    const auto compile = compiler ? reinterpret_cast<pD3DCompile>(GetProcAddress(compiler, "D3DCompile")) : nullptr;
    if (!compile)
    {
        Log("kare kaydı (derinlik): d3dcompiler_47.dll yok");
        return false;
    }
    static const char source[] =
        "sampler s0 : register(s0);\n"
        "float4 main(float2 uv : TEXCOORD0) : COLOR0 { return tex2D(s0, uv).rrrr; }\n";
    ComPtr<ID3DBlob> code, errors;
    if (FAILED(compile(source, sizeof(source) - 1, nullptr, nullptr, nullptr, "main", "ps_2_0", 0, 0, &code, &errors)) ||
        FAILED(device->CreatePixelShader(static_cast<const DWORD*>(code->GetBufferPointer()), &state.shader)))
    {
        Log("kare kaydı (derinlik): gölgelendirici derlenemedi");
        return false;
    }
    return true;
}

bool Start(IDirect3DDevice9* device, IDirect3DSurface9* back, bool depthMode)
{
    auto& s = state;
    if (s.writer.joinable())
    {
        if (WaitForSingleObject(s.writer.native_handle(), 0) != WAIT_OBJECT_0)
        {
            Log("kare kaydı (derinlik): önceki kayıt hâlâ yazılıyor");
            return false;
        }
        s.writer.join();
    }
    ComPtr<IDirect3DSurface9> original;
    D3DSURFACE_DESC ds {}, bb {};
    if (FAILED(back->GetDesc(&bb)))
        return false;
    const UINT hw = bb.Width / 2, hh = bb.Height / 2;
    if (!depthMode)
    {
        if (FAILED(device->CreateRenderTarget(bb.Width, bb.Height, D3DFMT_A8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE,
                                              &s.colorRt, nullptr)) ||
            FAILED(device->CreateOffscreenPlainSurface(bb.Width, bb.Height, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM,
                                                       &s.colorSys, nullptr)))
        {
            s.colorRt.Reset(), s.colorSys.Reset();
            Log("kare kaydı (renk): dokular oluşturulamadı");
            return false;
        }
        s.width = bb.Width, s.height = bb.Height;
    }
    else if (FAILED(device->GetDepthStencilSurface(&original)) || !original || FAILED(original->GetDesc(&ds)))
    {
        Log("kare kaydı (derinlik): oyunun ana derinlik tamponu yok");
        return false;
    }
    if (depthMode && ds.MultiSampleType != D3DMULTISAMPLE_NONE)
    {
        Log("kare kaydı (derinlik): derinlik tamponu çoklu örnekli (oyunda kenar yumuşatma açık); kapatıp tekrar dene");
        return false;
    }
    if (depthMode)
    {
        D3DDEVICE_CREATION_PARAMETERS creation {};
        ComPtr<IDirect3D9> api;
        D3DDISPLAYMODE mode {};
        if (FAILED(device->GetCreationParameters(&creation)) || FAILED(device->GetDirect3D(&api)) ||
            FAILED(device->GetDisplayMode(0, &mode)) ||
            FAILED(api->CheckDeviceFormat(creation.AdapterOrdinal, creation.DeviceType, mode.Format, D3DUSAGE_DEPTHSTENCIL,
                                          D3DRTYPE_TEXTURE, INTZ)))
        {
            Log("kare kaydı (derinlik): sürücü INTZ derinlik dokusu vermiyor");
            return false;
        }
        if (!s.shader && !CompileShader(device))
            return false;
        s.width = ds.Width, s.height = ds.Height;
        if (FAILED(device->CreateTexture(ds.Width, ds.Height, 1, D3DUSAGE_DEPTHSTENCIL, INTZ, D3DPOOL_DEFAULT, &s.intz,
                                         nullptr)) ||
            FAILED(s.intz->GetSurfaceLevel(0, &s.ours)) ||
            FAILED(device->CreateRenderTarget(hw, hh, D3DFMT_R32F, D3DMULTISAMPLE_NONE, 0, FALSE, &s.depthRt, nullptr)) ||
            FAILED(device->CreateOffscreenPlainSurface(hw, hh, D3DFMT_R32F, D3DPOOL_SYSTEMMEM, &s.depthSys, nullptr)) ||
            FAILED(device->CreateRenderTarget(bb.Width, bb.Height, D3DFMT_A8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE,
                                              &s.colorRt, nullptr)) ||
            FAILED(device->CreateOffscreenPlainSurface(bb.Width, bb.Height, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM,
                                                       &s.colorSys, nullptr)))
        {
            s.ours.Reset(), s.intz.Reset(), s.depthRt.Reset(), s.depthSys.Reset(), s.colorRt.Reset(), s.colorSys.Reset();
            Log("kare kaydı (derinlik): dokular oluşturulamadı");
            return false;
        }
        // Kancalar ilk kayıtta kurulur; kayıt dışında çağrıları değiştirmez.
        auto table = *reinterpret_cast<void***>(device);
        Hook(&table[39], reinterpret_cast<void*>(HookSet), reinterpret_cast<void**>(&setDS));
        Hook(&table[40], reinterpret_cast<void*>(HookGet), reinterpret_cast<void**>(&getDS));
        if (!setDS || !getDS)
        {
            s.ours.Reset(), s.intz.Reset(), s.depthRt.Reset(), s.depthSys.Reset(), s.colorRt.Reset(), s.colorSys.Reset();
            Log("kare kaydı (derinlik): derinlik çağrıları kancalanamadı");
            return false;
        }
    }
    s.device = device;
    s.original = original;
    s.active = true;
    s.depthMode = depthMode;
    s.count = depthMode ? CountB : CountA;
    s.frame = 0, s.saved = 0;
    s.gray.assign(s.count, std::vector<uint8_t>(size_t(hw) * hh));
    s.depth.assign(depthMode ? CountB : 0, std::vector<uint8_t>(size_t(hw) * hh * 3));
    s.color.assign(size_t(bb.Width) * bb.Height * 3, 0);
    s.when.assign(s.count, 0);
    SYSTEMTIME t {};
    GetLocalTime(&t);
    wchar_t name[48] {};
    swprintf_s(name, depthMode ? L"%04u%02u%02u-%02u%02u%02u-derinlik" : L"%04u%02u%02u-%02u%02u%02u-renk", t.wYear,
               t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    s.dir = hostFolder / L"Lemmylevni-Kareler" / name;
    std::error_code error;
    std::filesystem::create_directories(s.dir, error);
    // Bu Present'ten sonra oyunun derinliği bizim dokumuza yazılır.
    if (depthMode)
        setDS(device, s.ours.Get());
    Beep(true);
    Log("kare kaydı (%s) başladı: derinlik %ux%u biçim %u, renk %ux%u biçim %u, %u kare", depthMode ? "derinlik" : "renk",
        ds.Width, ds.Height, static_cast<unsigned>(ds.Format), bb.Width, bb.Height, static_cast<unsigned>(bb.Format),
        s.count);
    return true;
}

// INTZ dokusunu yarım çözünürlüklü R32F hedefe çizer; oyunun durumunu geri koyar.
bool DrawDepth(IDirect3DDevice9* device)
{
    auto& s = state;
    ComPtr<IDirect3DStateBlock9> block;
    ComPtr<IDirect3DSurface9> rt0, ds;
    if (FAILED(device->CreateStateBlock(D3DSBT_ALL, &block)) || FAILED(device->GetRenderTarget(0, &rt0)))
        return false;
    getDS(device, &ds);
    D3DSURFACE_DESC d {};
    s.depthRt->GetDesc(&d);
    const float w = float(d.Width), h = float(d.Height);
    struct V
    {
        float x, y, z, rhw, u, v;
    } quad[4] = { { -0.5f, -0.5f, 0, 1, 0, 0 },
                  { w - 0.5f, -0.5f, 0, 1, 1, 0 },
                  { -0.5f, h - 0.5f, 0, 1, 0, 1 },
                  { w - 0.5f, h - 0.5f, 0, 1, 1, 1 } };
    bool ok = SUCCEEDED(device->SetRenderTarget(0, s.depthRt.Get())) && SUCCEEDED(setDS(device, nullptr));
    if (ok && SUCCEEDED(device->BeginScene()))
    {
        D3DVIEWPORT9 vp { 0, 0, d.Width, d.Height, 0, 1 };
        device->SetViewport(&vp);
        device->SetVertexShader(nullptr);
        device->SetPixelShader(s.shader.Get());
        device->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
        device->SetTexture(0, s.intz.Get());
        device->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT);
        device->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT);
        device->SetSamplerState(0, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
        device->SetSamplerState(0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
        device->SetSamplerState(0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
        device->SetSamplerState(0, D3DSAMP_SRGBTEXTURE, FALSE);
        device->SetRenderState(D3DRS_ZENABLE, FALSE);
        device->SetRenderState(D3DRS_ZWRITEENABLE, FALSE);
        device->SetRenderState(D3DRS_ALPHABLENDENABLE, FALSE);
        device->SetRenderState(D3DRS_ALPHATESTENABLE, FALSE);
        device->SetRenderState(D3DRS_STENCILENABLE, FALSE);
        device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        device->SetRenderState(D3DRS_SCISSORTESTENABLE, FALSE);
        device->SetRenderState(D3DRS_COLORWRITEENABLE, 0xF);
        device->SetRenderState(D3DRS_SRGBWRITEENABLE, FALSE);
        device->SetRenderState(D3DRS_FOGENABLE, FALSE);
        ok = SUCCEEDED(device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, quad, sizeof(V)));
        device->SetTexture(0, nullptr);
        device->EndScene();
    }
    else
        ok = false;
    block->Apply();
    device->SetRenderTarget(0, rt0.Get());
    setDS(device, ds.Get());
    return ok;
}

// Her Present'te, köprü kareyi almadan önce.
void OnPresent(IDirect3DDevice9* device, IDirect3DSurface9* back)
{
    auto& s = state;
    // Tuşlar: Pause/Break = A (yalnız renk), Scroll Lock = B (renk + derinlik + NR çiftleri). F11 ve F12 kullanılmaz:
    // Call of Duty'de F12 oyunun kendi ekran görüntüsü tuşu (World at War'da Ctrl+F12 oyunu ana menüye attı). World at
    // War Pause ile duraklama menüsünü açar; orada yalnız Scroll Lock kullanılır.
    static bool seen = false;
    if (!seen)
    {
        seen = true;
        Log("kare kaydı: ilk Present görüldü (aygıt %p); Pause = renk, Scroll Lock = renk + derinlik", device);
    }
    const bool a = (GetAsyncKeyState(VK_PAUSE) & 0x8000) != 0, b = (GetAsyncKeyState(VK_SCROLL) & 0x8000) != 0;
    const bool edgeA = a && !s.keyDownA, edgeB = b && !s.keyDownB;
    s.keyDownA = a, s.keyDownB = b;
    if (edgeA || edgeB)
        Log("kare kaydı: %s tuşu algılandı%s", edgeB ? "Scroll Lock" : "Pause", s.active ? " (kayıt zaten sürüyor)" : "");
    // NR öncesi/sonrası çiftleri: 64-bit taraf (GoruntuKoruma.h) bu olayı görünce sonraki karelerin NR girişini,
    // NR çıktısını ve ekrana gideni yazar. Olay yalnız kare kaydı sürümünde vardır.
    static HANDLE pairs = CreateEventW(nullptr, FALSE, FALSE, L"Local\\Lemmylevni-KareKaydi");
    if (edgeB && !s.active && pairs)
    {
        SetEvent(pairs);
        Log("kare kaydı: NR öncesi/sonrası çiftleri istendi");
    }
    if (!s.active)
    {
        if ((edgeA || edgeB) && !Start(device, back, edgeB))
            Beep(false);
        return;
    }
    if (device != s.device)
        return;
    // Derinlik kaydında ilk kare atlanır: kayıt başladığında o karenin derinliği oyunun kendi tamponundaydı.
    if (s.frame++ == 0 && s.depthMode)
        return;
    const uint32_t i = s.saved;
    D3DSURFACE_DESC bb {}, dd {};
    back->GetDesc(&bb);
    if (s.depthMode)
        s.depthRt->GetDesc(&dd);
    D3DLOCKED_RECT lock {};
    bool ok = (!s.depthMode ||
               (DrawDepth(device) && SUCCEEDED(device->GetRenderTargetData(s.depthRt.Get(), s.depthSys.Get())))) &&
              SUCCEEDED(device->StretchRect(back, nullptr, s.colorRt.Get(), nullptr, D3DTEXF_NONE)) &&
              SUCCEEDED(device->GetRenderTargetData(s.colorRt.Get(), s.colorSys.Get()));
    if (ok && !s.depthMode)
    {
    }
    else if (ok && SUCCEEDED(s.depthSys->LockRect(&lock, nullptr, D3DLOCK_READONLY)))
    {
        auto& out = s.depth[i];
        for (UINT y = 0; y < dd.Height; ++y)
        {
            const float* row = reinterpret_cast<const float*>(static_cast<const uint8_t*>(lock.pBits) + size_t(y) * lock.Pitch);
            for (UINT x = 0; x < dd.Width; ++x)
            {
                const float d = row[x] < 0 ? 0.f : row[x] > 1 ? 1.f : row[x];
                const uint32_t v = static_cast<uint32_t>(d * 16777215.0 + 0.5);
                uint8_t* o = out.data() + (size_t(y) * dd.Width + x) * 3;
                o[0] = uint8_t(v), o[1] = uint8_t(v >> 8), o[2] = uint8_t(v >> 16); // B, G, R
            }
        }
        s.depthSys->UnlockRect();
    }
    else
        ok = false;
    if (ok && SUCCEEDED(s.colorSys->LockRect(&lock, nullptr, D3DLOCK_READONLY)))
    {
        const UINT hw = bb.Width / 2, hh = bb.Height / 2;
        const auto* rows = static_cast<const uint8_t*>(lock.pBits);
        auto& g = s.gray[i];
        for (UINT y = 0; y < hh; ++y)
            for (UINT x = 0; x < hw; ++x)
            {
                int sum = 0;
                for (UINT dy = 0; dy < 2; ++dy)
                    for (UINT dx = 0; dx < 2; ++dx)
                    {
                        const uint8_t* p = rows + size_t(2 * y + dy) * lock.Pitch + size_t(2 * x + dx) * 4; // B G R A
                        sum += (p[2] * 299 + p[1] * 587 + p[0] * 114) / 1000;
                    }
                g[size_t(y) * hw + x] = static_cast<uint8_t>(sum / 4);
            }
        if (i == 0)
            for (UINT y = 0; y < bb.Height; ++y)
                for (UINT x = 0; x < bb.Width; ++x)
                {
                    const uint8_t* p = rows + size_t(y) * lock.Pitch + size_t(x) * 4;
                    uint8_t* o = s.color.data() + (size_t(y) * bb.Width + x) * 3;
                    o[0] = p[0], o[1] = p[1], o[2] = p[2];
                }
        s.colorSys->UnlockRect();
    }
    else
        ok = false;
    if (!ok)
    {
        Stop("bir kare okunamadı");
        Beep(false);
        return;
    }
    LARGE_INTEGER now {};
    QueryPerformanceCounter(&now);
    s.when[i] = now.QuadPart;
    if (++s.saved < s.count)
        return;
    // Bitti: tamponu geri koy, dosyaları ayrı iş parçacığında yaz.
    Stop("tamamlandı");
    LARGE_INTEGER freq {};
    QueryPerformanceFrequency(&freq);
    std::string info = s.depthMode ? "Lemmylevni 2.1 kare kaydı B: renk + derinlik (N3 hareket araştırması)\n"
                                   : "Lemmylevni 2.1 kare kaydı A: yalnız renk (N3 hareket araştırması)\n";
    char line[200];
    sprintf_s(line, "renk %ux%u, kayıt %ux%u gri (2x2 ortalama); derinlik %ux%u (oyunun tamponu %ux%u), "
                    "24-bit: d = (R*65536 + G*256 + B) / 16777215\n",
              bb.Width, bb.Height, bb.Width / 2, bb.Height / 2, dd.Width, dd.Height, s.width, s.height);
    info += line;
    info += "kare  ms (ilk kareden)\n";
    for (uint32_t k = 0; k < s.count; ++k)
    {
        sprintf_s(line, "%03u  %.3f\n", k, double(s.when[k] - s.when[0]) * 1000.0 / double(freq.QuadPart));
        info += line;
    }
    auto gray = std::make_shared<std::vector<std::vector<uint8_t>>>(std::move(s.gray));
    auto depth = std::make_shared<std::vector<std::vector<uint8_t>>>(std::move(s.depth));
    auto color = std::make_shared<std::vector<uint8_t>>(std::move(s.color));
    const auto out = s.dir;
    const UINT hw = bb.Width / 2, hh = bb.Height / 2, dw = dd.Width, dh = dd.Height, cw = bb.Width, ch = bb.Height;
    s.writer = std::thread([=] {
        const bool com = SUCCEEDED(CoInitializeEx(nullptr, COINIT_MULTITHREADED));
        bool good = Png(out / L"renk-000.png", color->data(), cw, ch, cw * 3, GUID_WICPixelFormat24bppBGR);
        for (uint32_t k = 0; k < gray->size(); ++k)
        {
            wchar_t name[32] {};
            swprintf_s(name, L"kare-%03u.png", k);
            good = Png(out / name, (*gray)[k].data(), hw, hh, hw, GUID_WICPixelFormat8bppGray) && good;
            if (k < depth->size())
            {
                swprintf_s(name, L"derinlik-%03u.png", k);
                good = Png(out / name, (*depth)[k].data(), dw, dh, dw * 3, GUID_WICPixelFormat24bppBGR) && good;
            }
        }
        FILE* file = nullptr;
        if (_wfopen_s(&file, (out / L"bilgi.txt").c_str(), L"wb") == 0 && file)
        {
            fwrite(info.data(), 1, info.size(), file);
            fclose(file);
        }
        if (com)
            CoUninitialize();
        Beep(good);
    });
}
} // namespace derinlik
} // namespace
