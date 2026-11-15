#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <tlhelp32.h>
#include <dxgi1_6.h>
#include <d3d12.h>
#include <cstdio>
#include <bit>
#include "nvsdk_ngx.h"

// Every called NGX signature comes from the vendored public headers.
// No Host* calls, alternate Init signature, Create/Evaluate, swapchain or Present.
static const char* currentStage = "entry";
static char keyedStage[512]{};
static bool initialized = false, deviceCreated = false, roundtripExecuted = false;
// Matches Streamline_Proxy.h::InitStreamline; NVIDIA assignment is not asserted.
static constexpr unsigned long long applicationId = 0x0F71CA1Eull;
static void prefix() { std::fputs("LEMMYLEVNI_PROBE ", stdout); }
static void end() { std::fputc('\n', stdout); std::fflush(stdout); }
static void quote(const char* value) {
    std::fputc('"', stdout);
    if (value) for (const unsigned char* p = reinterpret_cast<const unsigned char*>(value); *p; ++p) {
        if (*p == '"' || *p == '\\') { std::fputc('\\', stdout); std::fputc(*p, stdout); }
        else if (*p < 32) std::printf("\\u%04x", *p);
        else std::fputc(*p, stdout);
    }
    std::fputc('"', stdout);
}
static void wideQuote(const wchar_t* value) {
    char utf8[32768]{};
    if (value) WideCharToMultiByte(CP_UTF8, 0, value, -1, utf8, sizeof(utf8), nullptr, nullptr);
    quote(utf8);
}
static void stage(const char* name) {
    currentStage = name; prefix(); std::fputs("{\"event\":\"stage\",\"stage\":", stdout); quote(name); std::fputc('}', stdout); end();
}
static void stageKey(const char* face, const char* key) {
    std::snprintf(keyedStage, sizeof(keyedStage), "%s %s", face, key); stage(keyedStage);
}
static bool good(NVSDK_NGX_Result value) {
    return (static_cast<unsigned>(value) & 0xFFF00000u) != static_cast<unsigned>(NVSDK_NGX_Result_Fail);
}
static void ngxResult(const char* name, NVSDK_NGX_Result value) {
    prefix(); std::fputs("{\"event\":\"result\",\"operation\":", stdout); quote(name);
    std::printf(",\"result_hex\":\"0x%08x\",\"success\":%s}", static_cast<unsigned>(value), good(value) ? "true" : "false"); end();
}
static int finalResult(int code) {
    prefix(); std::printf("{\"event\":\"final\",\"outcome\":\"%s\",\"exit_code\":%d,\"init_success\":%s,\"device_created\":%s,\"roundtrip_executed\":%s,\"pointer_roundtrip_scope\":\"null_only\",\"feature_create_called\":false,\"feature_evaluate_called\":false,\"present_called\":false,\"gpu_feature_work_exercised\":false}",
        code == 0 ? "cpu_abi_pass" : code == 90 ? "exception" : "failed", code,
        initialized ? "true" : "false", deviceCreated ? "true" : "false", roundtripExecuted ? "true" : "false"); end(); return code;
}
static void modules(const char* phase, HMODULE host) {
    stage(phase);
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, GetCurrentProcessId());
    if (snapshot == INVALID_HANDLE_VALUE) {
        DWORD error = GetLastError();
        prefix(); std::printf("{\"event\":\"module\",\"phase\":\"%s\",\"status\":\"snapshot_failed\",\"error\":%lu}", phase, error); end(); return;
    }
    MODULEENTRY32W entry{}; entry.dwSize = sizeof(entry);
    if (Module32FirstW(snapshot, &entry)) do {
        prefix(); std::fputs("{\"event\":\"module\",\"phase\":", stdout); quote(phase);
        std::fputs(",\"path\":", stdout); wideQuote(entry.szExePath);
        std::printf(",\"base\":\"%p\",\"size\":%lu,\"is_probe_host\":%s}", entry.modBaseAddr, entry.modBaseSize, entry.hModule == host ? "true" : "false"); end();
    } while (Module32NextW(snapshot, &entry));
    CloseHandle(snapshot);
}
template<class T> static T symbol(HMODULE host, const char* name, bool* ok) {
    auto value = GetProcAddress(host, name);
    prefix(); std::fputs("{\"event\":\"export\",\"name\":", stdout); quote(name);
    std::printf(",\"present\":%s,\"address\":\"%p\"}", value ? "true" : "false", reinterpret_cast<void*>(value)); end();
    if (!value) *ok = false;
    static_assert(sizeof(T) == sizeof(value));
    return std::bit_cast<T>(value);
}
struct Api {
    decltype(&NVSDK_NGX_D3D12_Init) init;
    decltype(&NVSDK_NGX_D3D12_Shutdown1) shutdown;
    decltype(&NVSDK_NGX_D3D12_AllocateParameters) allocate;
    decltype(&NVSDK_NGX_D3D12_GetCapabilityParameters) capabilities;
    decltype(&NVSDK_NGX_D3D12_DestroyParameters) destroy;
#define FIELDS(S) PFN_NVSDK_NGX_Parameter_Set##S set##S; PFN_NVSDK_NGX_Parameter_Get##S get##S;
    FIELDS(UI) FIELDS(I) FIELDS(F) FIELDS(D) FIELDS(ULL) FIELDS(VoidPointer) FIELDS(D3d11Resource) FIELDS(D3d12Resource)
#undef FIELDS
};
static bool resolve(HMODULE host, Api* api) {
    bool ok = true;
#define CORE(F, N) api->F = symbol<decltype(api->F)>(host, "NVSDK_NGX_D3D12_" N, &ok)
    CORE(init, "Init"); CORE(shutdown, "Shutdown1"); CORE(allocate, "AllocateParameters"); CORE(capabilities, "GetCapabilityParameters"); CORE(destroy, "DestroyParameters");
#undef CORE
#define PARAM(S) api->set##S = symbol<decltype(api->set##S)>(host, "NVSDK_NGX_Parameter_Set" #S, &ok); api->get##S = symbol<decltype(api->get##S)>(host, "NVSDK_NGX_Parameter_Get" #S, &ok)
    PARAM(UI); PARAM(I); PARAM(F); PARAM(D); PARAM(ULL); PARAM(VoidPointer); PARAM(D3d11Resource); PARAM(D3d12Resource);
#undef PARAM
    return ok;
}
static void capabilityRead(const char* key, const char* face, const char* type, NVSDK_NGX_Result result, long long value) {
    prefix(); std::fputs("{\"event\":\"capability_read\",\"key\":", stdout); quote(key);
    std::fputs(",\"face\":", stdout); quote(face); std::fputs(",\"requested_type\":", stdout); quote(type);
    std::printf(",\"status\":\"%s\",\"result_hex\":\"0x%08x\",\"value\":%lld}", good(result) ? "reported" : "not_reported", static_cast<unsigned>(result), value); end();
}
static bool capability(const Api& api, NVSDK_NGX_Parameter* map, const char* key, const char* source) {
    unsigned cv = 0, vv = 0;
    stageKey("capability C GetUI", key); auto cr = api.getUI(map, key, &cv);
    capabilityRead(key, "C", "unsigned_int", cr, cv);
    stageKey("capability virtual Get unsigned_int", key); auto vr = map->Get(key, &vv);
    capabilityRead(key, "virtual", "unsigned_int", vr, vv);
    bool matches = good(cr) == good(vr) && (!good(cr) || cv == vv);
    prefix(); std::fputs("{\"event\":\"capability\",\"key\":", stdout); quote(key); std::fputs(",\"key_source\":", stdout); quote(source);
    std::printf(",\"requested_type\":\"unsigned_int\",\"c_status\":\"%s\",\"c_result\":\"0x%08x\",\"c_value\":%u,\"virtual_status\":\"%s\",\"virtual_result\":\"0x%08x\",\"virtual_value\":%u,\"surfaces_match\":%s,\"before_first_present\":true}",
        good(cr) ? "reported" : "not_reported", static_cast<unsigned>(cr), cv, good(vr) ? "reported" : "not_reported", static_cast<unsigned>(vr), vv, matches ? "true" : "false"); end(); return matches;
}
static bool capabilityInt(const Api& api, NVSDK_NGX_Parameter* map, const char* key) {
    int cv = 0, vv = 0;
    stageKey("capability C GetI", key); auto cr = api.getI(map, key, &cv);
    capabilityRead(key, "C", "int", cr, cv);
    stageKey("capability virtual Get int", key); auto vr = map->Get(key, &vv);
    capabilityRead(key, "virtual", "int", vr, vv);
    bool matches = good(cr) == good(vr) && (!good(cr) || cv == vv);
    prefix(); std::fputs("{\"event\":\"capability\",\"key\":", stdout); quote(key);
    std::printf(",\"key_source\":\"host readable key; OptiScaler queries int\",\"requested_type\":\"int\",\"c_status\":\"%s\",\"c_result\":\"0x%08x\",\"c_value\":%d,\"virtual_status\":\"%s\",\"virtual_result\":\"0x%08x\",\"virtual_value\":%d,\"surfaces_match\":%s,\"before_first_present\":true}",
        good(cr) ? "reported" : "not_reported", static_cast<unsigned>(cr), cv, good(vr) ? "reported" : "not_reported", static_cast<unsigned>(vr), vv, matches ? "true" : "false"); end(); return matches;
}
static void callbackRead(const char* key, const char* face, NVSDK_NGX_Result result, void* pointer) {
    prefix(); std::fputs("{\"event\":\"callback_read\",\"key\":", stdout); quote(key); std::fputs(",\"face\":", stdout); quote(face);
    std::printf(",\"status\":\"%s\",\"result_hex\":\"0x%08x\",\"address\":\"%p\",\"nonnull\":%s,\"invoked\":false}", good(result) ? "reported" : "not_reported", static_cast<unsigned>(result), pointer, pointer ? "true" : "false"); end();
}
static bool callback(const Api& api, NVSDK_NGX_Parameter* map, const char* key) {
    void* cv = nullptr; void* vv = nullptr;
    stageKey("callback C GetVoidPointer", key); auto cr = api.getVoidPointer(map, key, &cv);
    callbackRead(key, "C", cr, cv);
    stageKey("callback virtual Get void pointer", key); auto vr = map->Get(key, &vv);
    callbackRead(key, "virtual", vr, vv);
    bool matches = good(cr) == good(vr) && (!good(cr) || cv == vv);
    prefix(); std::fputs("{\"event\":\"callback\",\"key\":", stdout); quote(key);
    std::printf(",\"c_status\":\"%s\",\"c_result\":\"0x%08x\",\"c_nonnull\":%s,\"virtual_status\":\"%s\",\"virtual_result\":\"0x%08x\",\"virtual_nonnull\":%s,\"surfaces_match\":%s,\"invoked\":false}",
        good(cr) ? "reported" : "not_reported", static_cast<unsigned>(cr), cv ? "true" : "false", good(vr) ? "reported" : "not_reported", static_cast<unsigned>(vr), vv ? "true" : "false", matches ? "true" : "false"); end(); return matches;
}
static bool roundtrips(const Api& api, NVSDK_NGX_Parameter* map) {
    bool ok = true; roundtripExecuted = true;
    // Cross-check both C/virtual directions. Resource and void pointers are null only.
#define ROUND(S, T, FORWARD, REVERSE) do { \
    const char* fk = "CPUProbe.CToVirtual." #S; const char* rk = "CPUProbe.VirtualToC." #S; \
    T forward = FORWARD; T reverse = REVERSE; T observed = {}; \
    stage("roundtrip initially missing forward key " #S); auto beforeForward = map->Get(fk, &observed); \
    stage("roundtrip initially missing reverse key " #S); auto beforeReverse = api.get##S(map, rk, &observed); \
    stage("roundtrip C Set " #S); api.set##S(map, fk, forward); observed = {}; \
    stage("roundtrip virtual Get " #S); auto vr = map->Get(fk, &observed); bool first = !good(beforeForward) && good(vr) && observed == forward; \
    stage("roundtrip virtual Set " #S); map->Set(rk, reverse); observed = {}; \
    stage("roundtrip C Get " #S); auto cr = api.get##S(map, rk, &observed); bool second = !good(beforeReverse) && good(cr) && observed == reverse; \
    prefix(); std::fputs("{\"event\":\"roundtrip\",\"type\":\"" #S "\",\"forward_key\":", stdout); quote(fk); std::fputs(",\"reverse_key\":", stdout); quote(rk); \
    std::printf(",\"forward_key_initially_absent\":%s,\"reverse_key_initially_absent\":%s,\"c_set_virtual_get_pass\":%s,\"virtual_result\":\"0x%08x\",\"virtual_set_c_get_pass\":%s,\"c_result\":\"0x%08x\"}", !good(beforeForward) ? "true" : "false", !good(beforeReverse) ? "true" : "false", first ? "true" : "false", static_cast<unsigned>(vr), second ? "true" : "false", static_cast<unsigned>(cr)); end(); ok = ok && first && second; \
} while (false)
    ROUND(UI, unsigned int, 1920u, 2560u);
    ROUND(I, int, -123, 345);
    ROUND(F, float, 1.25f, 2.5f);
    ROUND(D, double, 9007199254740991.0, 1.0000000000000002);
    ROUND(ULL, unsigned long long, 0x123456789abcdef0ull, 0xfedcba9876543210ull);
    ROUND(VoidPointer, void*, nullptr, nullptr);
    ROUND(D3d11Resource, ID3D11Resource*, nullptr, nullptr);
    ROUND(D3d12Resource, ID3D12Resource*, nullptr, nullptr);
#undef ROUND
    return ok;
}
static bool absolutePath(const wchar_t* p) {
    return (p[0] == L'\\' && p[1] == L'\\') || (p[0] && p[1] == L':' && (p[2] == L'\\' || p[2] == L'/'));
}
static int run(int argc, wchar_t** argv) {
    prefix(); std::printf("{\"event\":\"scope\",\"version\":2,\"private_host_calls\":false,\"feature_create_called\":false,\"feature_evaluate_called\":false,\"present_called\":false,\"gpu_feature_work_exercised\":false,\"game_injection\":false,\"writes_game_or_global_settings\":false,\"explicit_FreeLibrary\":false,\"pointer_roundtrip_scope\":\"null_only\",\"application_id\":%llu,\"application_id_hex\":\"0x0F71CA1E\",\"application_id_source\":\"OptiScaler/proxies/Streamline_Proxy.h::InitStreamline\",\"application_id_is_assigned\":false}", applicationId); end();
    if (argc != 3) return finalResult(2);
    const wchar_t* hostPath = argv[1]; const wchar_t* dataPath = argv[2];
    DWORD dataAttributes = GetFileAttributesW(dataPath);
    if (!absolutePath(hostPath) || !absolutePath(dataPath) || dataAttributes == INVALID_FILE_ATTRIBUTES || !(dataAttributes & FILE_ATTRIBUTE_DIRECTORY)) return finalResult(2);
    stage("configuration observation");
    wchar_t cwd[32768]{}; GetCurrentDirectoryW(32768, cwd);
    prefix(); std::fputs("{\"event\":\"configuration\",\"working_directory\":", stdout); wideQuote(cwd);
    std::fputs(",\"host_path\":", stdout); wideQuote(hostPath); std::fputs(",\"application_data_path\":", stdout); wideQuote(dataPath);
    std::printf(",\"standalone_ini_present\":%s,\"standalone_ini_consumed_verified\":false,\"fg_only_isolation_verified\":false,\"global_settings_isolation_verified\":false}", GetFileAttributesW(L"neuralhub.ini") != INVALID_FILE_ATTRIBUTES ? "true" : "false"); end();
    // Observe physical identities and choose a device before the host can install spoof hooks.
    stage("CreateDXGIFactory1 before host load"); IDXGIFactory1* factory = nullptr;
    HRESULT hr = CreateDXGIFactory1(__uuidof(IDXGIFactory1), reinterpret_cast<void**>(&factory));
    prefix(); std::printf("{\"event\":\"result\",\"operation\":\"CreateDXGIFactory1\",\"result_hex\":\"0x%08lx\",\"success\":%s}", static_cast<unsigned long>(hr), SUCCEEDED(hr) ? "true" : "false"); end();
    if (FAILED(hr) || !factory) return finalResult(12);
    IDXGIAdapter1* selected = nullptr; DXGI_ADAPTER_DESC1 selectedDesc{}; unsigned selectedIndex = 0;
    for (unsigned index = 0; ; ++index) {
        IDXGIAdapter1* adapter = nullptr; hr = factory->EnumAdapters1(index, &adapter);
        if (hr == DXGI_ERROR_NOT_FOUND || FAILED(hr) || !adapter) break;
        DXGI_ADAPTER_DESC1 desc{}; HRESULT dr = adapter->GetDesc1(&desc);
        bool candidate = SUCCEEDED(dr) && desc.VendorId == 0x1002 && !(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE);
        prefix(); std::printf("{\"event\":\"adapter\",\"index\":%u,\"vendor_id\":%u,\"device_id\":%u,\"dedicated_video_memory\":%llu,\"luid_high\":%ld,\"luid_low\":%lu,\"software\":%s,\"amd_hardware_candidate\":%s,\"pre_host_load\":true,\"description\":", index, desc.VendorId, desc.DeviceId, static_cast<unsigned long long>(desc.DedicatedVideoMemory), desc.AdapterLuid.HighPart, desc.AdapterLuid.LowPart, desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE ? "true" : "false", candidate ? "true" : "false"); wideQuote(desc.Description); std::fputc('}', stdout); end();
        if (candidate && (!selected || desc.DedicatedVideoMemory > selectedDesc.DedicatedVideoMemory)) {
            if (selected) selected->Release();
            selected = adapter; selectedDesc = desc; selectedIndex = index; adapter = nullptr;
        }
        if (adapter) adapter->Release();
    }
    factory->Release(); if (!selected) return finalResult(13);
    prefix(); std::printf("{\"event\":\"adapter\",\"phase\":\"selected\",\"index\":%u,\"selection_rule\":\"highest DedicatedVideoMemory AMD hardware; no fallback after device failure\",\"vendor_id\":%u,\"device_id\":%u,\"dedicated_video_memory\":%llu,\"luid_high\":%ld,\"luid_low\":%lu,\"pre_host_load\":true,\"description\":", selectedIndex, selectedDesc.VendorId, selectedDesc.DeviceId, static_cast<unsigned long long>(selectedDesc.DedicatedVideoMemory), selectedDesc.AdapterLuid.HighPart, selectedDesc.AdapterLuid.LowPart); wideQuote(selectedDesc.Description); std::fputc('}', stdout); end();
    stage("D3D12CreateDevice selected physical AMD adapter before host load");
    ID3D12Device* device = nullptr;
    hr = D3D12CreateDevice(selected, D3D_FEATURE_LEVEL_11_0, __uuidof(ID3D12Device), reinterpret_cast<void**>(&device));
    prefix(); std::printf("{\"event\":\"result\",\"operation\":\"D3D12CreateDevice\",\"adapter_index\":%u,\"result_hex\":\"0x%08lx\",\"success\":%s}", selectedIndex, static_cast<unsigned long>(hr), SUCCEEDED(hr) && device ? "true" : "false"); end();
    selected->Release(); if (FAILED(hr) || !device) return finalResult(13); deviceCreated = true;
    modules("modules_before_load", nullptr);
    stage("LoadLibraryW host"); HMODULE host = LoadLibraryW(hostPath);
    DWORD loadError = host ? 0ul : GetLastError();
    prefix(); std::printf("{\"event\":\"result\",\"operation\":\"LoadLibraryW\",\"success\":%s,\"win32_error\":%lu,\"module\":\"%p\"}", host ? "true" : "false", loadError, host); end();
    if (!host) { device->Release(); return finalResult(10); }
    wchar_t loadedPath[32768]{}; DWORD pathLength = GetModuleFileNameW(host, loadedPath, 32768);
    prefix(); std::fputs("{\"event\":\"module\",\"phase\":\"host_module_identity\",\"path\":", stdout); wideQuote(loadedPath);
    std::printf(",\"module_filename_success\":%s,\"base\":\"%p\"}", pathLength ? "true" : "false", host); end();
    modules("modules_after_load", host);
    stage("public export resolution"); Api api{}; if (!resolve(host, &api)) { device->Release(); return finalResult(11); }
    stage("NVSDK_NGX_D3D12_Init public five arguments");
    auto result = api.init(applicationId, dataPath, device, nullptr, NVSDK_NGX_Version_API); ngxResult("Init", result);
    initialized = good(result); modules("modules_after_init", host);
    if (!initialized) { stage("device Release after failed Init"); device->Release(); return finalResult(20); }
    int code = 0; NVSDK_NGX_Parameter* caps = nullptr; NVSDK_NGX_Parameter* map = nullptr;
    stage("GetCapabilityParameters after successful Init"); result = api.capabilities(&caps); ngxResult("GetCapabilityParameters", result);
    if (!good(result) || !caps) code = 21;
    else {
        bool same = capability(api, caps, "FrameGeneration.Available", "host readable key");
        same = capability(api, caps, "FrameInterpolation.Available", "host readable key") && same;
        same = capabilityInt(api, caps, "DLSSG.MultiFrameCountMax") && same;
        same = capability(api, caps, NVSDK_NGX_Parameter_FrameInterpolation_NeedsUpdatedDriver, "public nvsdk_ngx_defs.h") && same;
        same = capability(api, caps, NVSDK_NGX_Parameter_FrameInterpolation_FeatureInitResult, "public nvsdk_ngx_defs.h") && same;
        same = callback(api, caps, "DLSSG.GetCurrentSettingsCallback") && same;
        same = callback(api, caps, "DLSSG.EstimateVRAMCallback") && same;
        same = callback(api, caps, NVSDK_NGX_Parameter_DLSSGetStatsCallback) && same;
        if (!same) code = 23;
    }
    if (!code) {
        stage("AllocateParameters after successful Init"); result = api.allocate(&map); ngxResult("AllocateParameters", result);
        if (!good(result) || !map) code = 22;
        else if (!roundtrips(api, map)) code = 23;
    }
    if (map) { stage("DestroyParameters owned roundtrip map"); result = api.destroy(map); ngxResult("DestroyParameters roundtrip", result); if (!good(result) && !code) code = 24; map = nullptr; }
    if (caps) { stage("DestroyParameters owned capability map"); result = api.destroy(caps); ngxResult("DestroyParameters capabilities", result); if (!good(result) && !code) code = 24; caps = nullptr; }
    stage("Shutdown1 after successful Init"); result = api.shutdown(device); ngxResult("Shutdown1", result); if (!good(result) && !code) code = 25;
    stage("device Release"); device->Release();
    // Retain the module to process exit: private hook teardown is not known.
    return finalResult(code);
}
static int exceptionResult(unsigned code) {
    prefix(); std::fputs("{\"event\":\"exception\",\"stage\":", stdout); quote(currentStage);
    std::printf(",\"exception_code\":\"0x%08x\",\"cleanup_completed\":false}", code); end(); return finalResult(90);
}
int wmain(int argc, wchar_t** argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    __try { return run(argc, argv); }
    __except(EXCEPTION_EXECUTE_HANDLER) { return exceptionResult(GetExceptionCode()); }
}
