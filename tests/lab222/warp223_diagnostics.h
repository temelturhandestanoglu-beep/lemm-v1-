#pragma once
// Test-only D3D12 instrumentation. Never included in the guard's product build.
#include "../warp214.h"
#include <d3d12shader.h>
#include <climits>
#include <filesystem>
#include <fstream>

namespace Replay223
{
using namespace Warp214;

// Called by the unchanged trial header. Keep only metadata and a SHA-256 of the
// exact compiled program, even if dispatch or the very first fence later fails.
inline HRESULT WINAPI Compile(LPCVOID data, SIZE_T size, LPCSTR name, const D3D_SHADER_MACRO* macros,
                              ID3DInclude* includes, LPCSTR entry, LPCSTR profile, UINT flags, UINT flags2,
                              ID3DBlob** code, ID3DBlob** errors)
{
    const HRESULT hr = D3DCompile(data, size, name, macros, includes, entry, profile, flags, flags2, code, errors);
    if (FAILED(hr))
    {
        std::fprintf(stderr, "Compile %s 0x%08lx\n", entry, static_cast<unsigned long>(hr));
        if (errors && *errors) std::fprintf(stderr, "%s\n", static_cast<const char*>((*errors)->GetBufferPointer()));
        return hr;
    }
    if (!std::strcmp(entry, "Surface") || !std::strcmp(entry, "Apply"))
    {
        auto bytes = (*code)->GetBufferPointer();
        const auto length = (*code)->GetBufferSize();
        std::ofstream stream("current.dxbc", std::ios::binary);
        stream.write(static_cast<const char*>(bytes), length);
        stream.close();
        if (!stream) Fail("DXBC trace");
        ComPtr<ID3D12ShaderReflection> reflect;
        Check(D3DReflect(bytes, length, IID_PPV_ARGS(&reflect)), "DXBC reflection");
        D3D12_SHADER_DESC d {};
        Check(reflect->GetDesc(&d), "DXBC metadata");
        std::printf("DXBC %s bytes=%zu instructions=%u temps=%u dynamic_flow=%u\n",
                    entry, length, d.InstructionCount, d.TempRegisterCount, d.DynamicFlowControlCount);
    }
    return hr;
}

struct Device : Warp214::Gpu
{
    void Start()
    {
        SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
        std::setvbuf(stdout, nullptr, _IONBF, 0);
        std::setvbuf(stderr, nullptr, _IONBF, 0);
        const wchar_t* expected = _wgetenv(L"WARP223_EXPECTED");
        if (!expected || !std::filesystem::path(expected).is_absolute()) Fail("expected absolute WARP path");
        HMODULE selected = nullptr;
        if (Required("WARP223_SIGNED"))
        {
            selected = LoadLibraryExW(expected, nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
            if (!selected) Fail("signed WARP load");
        }
#ifndef WARP214_NO_AGILITY
        ComPtr<ID3D12DeviceRemovedExtendedDataSettings> settings;
        if (SUCCEEDED(D3D12GetDebugInterface(IID_PPV_ARGS(&settings))))
            settings->SetAutoBreadcrumbsEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON);
#endif
        Init(true, false);
        wchar_t actual[32768] {};
        const auto loaded = GetModuleHandleW(L"d3d10warp.dll");
        if (!loaded || (selected && selected != loaded) || !GetModuleFileNameW(loaded, actual, 32768) ||
            !std::filesystem::equivalent(expected, actual)) Fail("wrong loaded WARP");
        std::printf("WARP verified=%s debug=%d queue=%d\n", selected ? "signed" : "system", int(debugLayer), int(info.Get() != nullptr));
        Check(cmd->Close(), "initial close");
        Messages();
    }

    void Before(UINT index)
    {
        std::printf("frame=%u submit\n", index);
        Messages();
    }

    // A removed device may signal all fences. Report the reason and any debug
    // messages before a failed Signal or a completed UINT64_MAX can hide it.
    void Wait()
    {
        HRESULT hr = queue->Signal(fence.Get(), ++value);
        DWORD status = WAIT_FAILED;
        if (SUCCEEDED(hr))
        {
            HANDLE event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
            if (!event) Fail("create fence event");
            hr = fence->SetEventOnCompletion(value, event);
            if (SUCCEEDED(hr)) status = WaitForSingleObject(event, 60000);
            CloseHandle(event);
        }
        const auto done = fence->GetCompletedValue();
        const HRESULT reason = device->GetDeviceRemovedReason();
        if (FAILED(hr) || FAILED(reason) || status != WAIT_OBJECT_0 || done == UINT64_MAX || done < value)
        {
            std::fprintf(stderr, "frame=%llu fence=%llu completed=%llu wait=%lu hr=0x%08lx removed=0x%08lx\n",
                         value-1, value, done, status, static_cast<unsigned long>(hr), static_cast<unsigned long>(reason));
            ComPtr<ID3D12DeviceRemovedExtendedData> dred;
            D3D12_DRED_AUTO_BREADCRUMBS_OUTPUT out {};
            if (FAILED(reason) && SUCCEEDED(device.As(&dred)) && SUCCEEDED(dred->GetAutoBreadcrumbsOutput(&out)))
            {
                unsigned count = 0;
                for (auto p = out.pHeadAutoBreadcrumbNode; p && count < 8; p = p->pNext, ++count)
                {
                    const UINT completed = p->pLastBreadcrumbValue ? *p->pLastBreadcrumbValue : UINT_MAX;
                    const int next = p->pCommandHistory && completed < p->BreadcrumbCount
                                   ? int(p->pCommandHistory[completed]) : -1;
                    std::fprintf(stderr, "DRED list=%u completed=%u count=%u next_op=%d\n",
                                 count, completed, p->BreadcrumbCount, next);
                }
            }
            Messages();
            Fail("dispatch incomplete");
        }
        Messages();
        ++validated;
    }

    void Finish(UINT frames)
    {
        Messages();
        std::printf("checked_frames=%llu warnings=%llu errors=%llu\n", validated, warnings, errors);
        if (validated != frames || warnings || errors) Fail("incomplete or invalid playback");
    }
};
} // namespace Replay223
