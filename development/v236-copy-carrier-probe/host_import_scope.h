#pragma once
#include <windows.h>
#include <psapi.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>
#include <string_view>
#include <stdexcept>
#include "scope_policy.h"

// A scratch compatibility experiment, not a security boundary. No vendor code
// address, callback slot, private state, model or verification call is patched.
// Only this exact host's named KERNEL32 import slots are changed before HostStart.
namespace LemmyHostScope {
using GetProcFn=FARPROC(WINAPI*)(HMODULE,LPCSTR);
using EnumFn=BOOL(WINAPI*)(HANDLE,HMODULE*,DWORD,LPDWORD);
using ModuleAFn=HMODULE(WINAPI*)(LPCSTR);
using ModuleWFn=HMODULE(WINAPI*)(LPCWSTR);
using LoadFn=HMODULE(WINAPI*)(LPCWSTR,HANDLE,DWORD);
struct Slot { void** address=nullptr;void* before=nullptr;void* after=nullptr;const char* name=nullptr; };
struct State {
    HMODULE host=nullptr,carrier=nullptr,kernel32=nullptr,kernelbase=nullptr;
    std::wstring carrierPath;
    GetProcFn getProc=nullptr;EnumFn enumerate=nullptr;
    ModuleAFn moduleA=nullptr;ModuleWFn moduleW=nullptr;LoadFn load=nullptr;
    std::array<Slot,5> slots{};
    std::atomic<std::uint64_t> deniedNames{0},carrierLookups{0},scopedLists{0},hiddenModules{0},normalLoads{0};
    bool installed=false;
};
inline State& Get() {static State* state=new State;return *state;}
inline std::wstring ModulePath(HMODULE module) {
    wchar_t buffer[32768]{};const DWORD n=GetModuleFileNameW(module,buffer,32768);
    if(!n||n>=32768)throw std::runtime_error("scope module path unavailable");
    return std::wstring(buffer,n);
}
inline bool Owned(HMODULE module) {
    auto& s=Get();if(module!=s.carrier)return false;
    wchar_t path[32768]{};const DWORD n=GetModuleFileNameW(module,path,32768);
    return n&&n<32768&&n==s.carrierPath.size()&&
        CompareStringOrdinal(path,static_cast<int>(n),s.carrierPath.data(),static_cast<int>(s.carrierPath.size()),TRUE)==CSTR_EQUAL;
}
inline bool EffectModule(HMODULE module) {
    if(!module)return false;
    wchar_t path[32768]{};const DWORD n=GetModuleFileNameW(module,path,32768);
    if(!n||n>=32768)return false;
    const wchar_t* base=path;
    for(DWORD i=0;i<n;++i)if(path[i]==L'\\'||path[i]==L'/')base=path+i+1;
    constexpr const wchar_t* names[]={L"amd_fidelityfx_dx12.dll",L"amd_fidelityfx_upscaler_dx12.dll",
        L"amd_fidelityfx_loader_dx12.dll",L"ffx_fsr3_x64.dll",L"ffx_fsr3upscaler_x64.dll",L"libxess.dll",L"libxess_dx11.dll"};
    for(auto name:names)if(_wcsicmp(base,name)==0)return true;
    return false;
}
inline BOOL WINAPI ScopedEnum(HANDLE process,HMODULE* modules,DWORD bytes,LPDWORD needed) {
    auto& s=Get();
    if(GetProcessId(process)!=GetCurrentProcessId())return s.enumerate(process,modules,bytes,needed);
    if(!needed||(!modules&&bytes)){SetLastError(ERROR_INVALID_PARAMETER);return FALSE;}
    ++s.scopedLists;*needed=sizeof(HMODULE);
    if(bytes>=sizeof(HMODULE))modules[0]=s.carrier;
    return TRUE;
}
inline FARPROC WINAPI ScopedGetProc(HMODULE module,LPCSTR name) {
    auto& s=Get();const bool owned=Owned(module);
    // Foreign FFX/XeSS modules remain unobservable even through ordinal lookup.
    // NVIDIA model module names and their APIs are deliberately not in this set.
    if(!owned&&EffectModule(module)){++s.deniedNames;SetLastError(ERROR_PROC_NOT_FOUND);return nullptr;}
    if(reinterpret_cast<std::uintptr_t>(name)<=0xffff)return s.getProc(module,name);
    const bool kernel=module==s.kernel32||module==s.kernelbase;
    if(ResolveName(kernel,owned,name)==Resolve::Deny){++s.deniedNames;SetLastError(ERROR_PROC_NOT_FOUND);return nullptr;}
    if(kernel&&std::strcmp(name,"K32EnumProcessModules")==0)return reinterpret_cast<FARPROC>(&ScopedEnum);
    if(owned&&std::string_view(name).starts_with("ffx"))++s.carrierLookups;
    return s.getProc(module,name);
}
inline HMODULE WINAPI ScopedModuleA(LPCSTR name) {
    auto& s=Get();HMODULE module=s.moduleA(name);
    if(module&&!Owned(module)&&EffectModule(module)){++s.hiddenModules;SetLastError(ERROR_MOD_NOT_FOUND);return nullptr;}
    return module;
}
inline HMODULE WINAPI ScopedModuleW(LPCWSTR name) {
    auto& s=Get();HMODULE module=s.moduleW(name);
    if(module&&!Owned(module)&&EffectModule(module)){++s.hiddenModules;SetLastError(ERROR_MOD_NOT_FOUND);return nullptr;}
    return module;
}
inline HMODULE WINAPI ScopedLoad(LPCWSTR file,HANDLE handle,DWORD flags) {
    ++Get().normalLoads;
    // This is deliberately unconditional forwarding. No model/driver/library
    // loading result, file access, signature or license decision is fabricated.
    return Get().load(file,handle,flags);
}
inline void* At(unsigned char* image,std::size_t size,std::uint32_t rva,std::size_t bytes) {
    if(rva>size||bytes>size-rva)throw std::runtime_error("scope PE bounds");
    return image+rva;
}
inline const char* TextAt(unsigned char* image,std::size_t size,std::uint32_t rva) {
    auto* text=static_cast<const char*>(At(image,size,rva,1));
    if(!std::memchr(text,0,size-rva))throw std::runtime_error("scope PE name not terminated");
    return text;
}
inline void** FindImport(HMODULE module,const char* wanted) {
    auto* image=reinterpret_cast<unsigned char*>(module);
    const auto* dos=reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
    if(dos->e_magic!=IMAGE_DOS_SIGNATURE||dos->e_lfanew<=0||dos->e_lfanew>1048576)throw std::runtime_error("scope DOS header");
    const auto* nt=reinterpret_cast<const IMAGE_NT_HEADERS64*>(image+dos->e_lfanew);
    if(nt->Signature!=IMAGE_NT_SIGNATURE||nt->OptionalHeader.Magic!=IMAGE_NT_OPTIONAL_HDR64_MAGIC||
       nt->OptionalHeader.NumberOfRvaAndSizes<=IMAGE_DIRECTORY_ENTRY_IMPORT)throw std::runtime_error("scope PE header");
    const std::size_t size=nt->OptionalHeader.SizeOfImage;
    const auto dir=nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    auto* imports=static_cast<const IMAGE_IMPORT_DESCRIPTOR*>(At(image,size,dir.VirtualAddress,dir.Size));
    void** result=nullptr;unsigned count=0;
    for(std::size_t i=0;i<dir.Size/sizeof(*imports)&&imports[i].Name;++i) {
        const auto& d=imports[i];if(_stricmp(TextAt(image,size,d.Name),"KERNEL32.dll"))continue;
        if(!d.OriginalFirstThunk||!d.FirstThunk)throw std::runtime_error("scope missing import names");
        for(std::uint64_t n=0;;++n) {
            const auto nameRva=static_cast<std::uint64_t>(d.OriginalFirstThunk)+n*sizeof(IMAGE_THUNK_DATA64);
            const auto slotRva=static_cast<std::uint64_t>(d.FirstThunk)+n*sizeof(IMAGE_THUNK_DATA64);
            if(nameRva>UINT32_MAX||slotRva>UINT32_MAX)throw std::runtime_error("scope thunk overflow");
            const auto* name=static_cast<const IMAGE_THUNK_DATA64*>(At(image,size,static_cast<DWORD>(nameRva),sizeof(IMAGE_THUNK_DATA64)));
            if(!name->u1.AddressOfData)break;if(IMAGE_SNAP_BY_ORDINAL64(name->u1.Ordinal))continue;
            if(name->u1.AddressOfData>UINT32_MAX-2)throw std::runtime_error("scope name overflow");
            if(std::strcmp(TextAt(image,size,static_cast<DWORD>(name->u1.AddressOfData)+2),wanted))continue;
            auto* thunk=static_cast<IMAGE_THUNK_DATA64*>(At(image,size,static_cast<DWORD>(slotRva),sizeof(IMAGE_THUNK_DATA64)));
            result=reinterpret_cast<void**>(&thunk->u1.Function);++count;
        }
    }
    if(count!=1)throw std::runtime_error("scope named import absent or ambiguous");
    return result;
}
inline void Patch(Slot& slot,bool install) {
    DWORD old=0;auto* wanted=install?slot.after:slot.before;
    if(!VirtualProtect(slot.address,sizeof(void*),PAGE_READWRITE,&old))throw std::runtime_error("scope IAT VirtualProtect");
    InterlockedExchangePointer(reinterpret_cast<PVOID volatile*>(slot.address),wanted);
    DWORD ignored=0;if(!VirtualProtect(slot.address,sizeof(void*),old,&ignored))throw std::runtime_error("scope IAT restore protection");
}
inline void Install(HMODULE host,HMODULE carrier) {
    auto& s=Get();if(s.installed||!host||!carrier)throw std::runtime_error("scope installation lifetime");
    s.host=host;s.carrier=carrier;s.carrierPath=ModulePath(carrier);
    s.kernel32=GetModuleHandleW(L"kernel32.dll");s.kernelbase=GetModuleHandleW(L"kernelbase.dll");
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
       reinterpret_cast<LPCWSTR>(carrier),&pinned)||pinned!=carrier)throw std::runtime_error("scope carrier pin");
    s.getProc=&GetProcAddress;s.moduleA=&GetModuleHandleA;s.moduleW=&GetModuleHandleW;s.load=&LoadLibraryExW;
    s.enumerate=reinterpret_cast<EnumFn>(s.getProc(s.kernel32,"K32EnumProcessModules"));
    if(!s.enumerate)throw std::runtime_error("scope K32EnumProcessModules missing");
    s.slots={Slot{nullptr,nullptr,reinterpret_cast<void*>(&ScopedGetProc),"GetProcAddress"},
             Slot{nullptr,nullptr,reinterpret_cast<void*>(&ScopedEnum),"K32EnumProcessModules"},
             Slot{nullptr,nullptr,reinterpret_cast<void*>(&ScopedModuleA),"GetModuleHandleA"},
             Slot{nullptr,nullptr,reinterpret_cast<void*>(&ScopedModuleW),"GetModuleHandleW"},
             Slot{nullptr,nullptr,reinterpret_cast<void*>(&ScopedLoad),"LoadLibraryExW"}};
    for(auto& slot:s.slots){slot.address=FindImport(host,slot.name);slot.before=*slot.address;
        const auto expected=reinterpret_cast<void*>(s.getProc(s.kernel32,slot.name));
        if(!expected||slot.before!=expected)throw std::runtime_error("scope import already redirected before bootstrap");}
    std::size_t patched=0;
    try {for(auto& slot:s.slots){Patch(slot,true);++patched;}}
    catch(...){while(patched){try{Patch(s.slots[--patched],false);}catch(...){}}throw;}
    s.installed=true;
    std::printf("LEMMY_COPY_PROBE {\"event\":\"host_named_iat_scope\",\"installed\":true,\"named_slots\":5,\"model_loads_forwarded\":true}\n");
}
inline void SelfCheck(HMODULE foreign) {
    auto& s=Get();
    if(!s.installed||!Owned(s.carrier)||Owned(foreign))throw std::runtime_error("scope identity self-check");
    if(!ScopedGetProc(s.carrier,"ffxDispatch")||ScopedGetProc(foreign,"ffxDispatch")||
        ScopedGetProc(s.kernelbase,"LoadLibraryExW")||!s.getProc(foreign,"ffxDispatch"))
        throw std::runtime_error("scope export admission self-check");
    HMODULE visible=nullptr;DWORD needed=0;
    if(!ScopedEnum(GetCurrentProcess(),&visible,sizeof(visible),&needed)||visible!=s.carrier||needed!=sizeof(visible))
        throw std::runtime_error("scope enumeration self-check");
    HMODULE d3d=GetModuleHandleW(L"d3d12.dll"),dxgi=GetModuleHandleW(L"dxgi.dll");
    if(!d3d||!dxgi||!ScopedGetProc(d3d,"D3D12CreateDevice")||!ScopedGetProc(dxgi,"CreateDXGIFactory2"))
        throw std::runtime_error("scope graphics discovery self-check");
    std::printf("LEMMY_COPY_PROBE {\"event\":\"scope_self_check\",\"own_visible\":true,\"foreign_hidden\":true,\"outside_resolver_unchanged\":true,\"graphics_visible\":true}\n");
}
inline void Report() {
    auto& s=Get();bool intact=s.installed;
    if(s.installed)for(const auto& slot:s.slots)intact=intact&&*slot.address==slot.after;
    std::printf("LEMMY_COPY_PROBE {\"event\":\"scope_counters\",\"installed\":%s,\"iat_intact\":%s,\"denied_exports\":%llu,\"owned_ffx_lookups\":%llu,\"scoped_module_lists\":%llu,\"hidden_module_lookups\":%llu,\"normal_library_loads_forwarded\":%llu}\n",
        s.installed?"true":"false",intact?"true":"false",s.deniedNames.load(),s.carrierLookups.load(),s.scopedLists.load(),s.hiddenModules.load(),s.normalLoads.load());
}
}
