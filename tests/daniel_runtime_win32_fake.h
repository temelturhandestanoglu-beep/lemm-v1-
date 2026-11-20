#pragma once
#include <framegen/nvngx/DanielHostContract.h>
#include <framegen/nvngx/DanielRuntimePaths.h>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
// Preserve argument evaluation at the production logging boundary without
// introducing the platform logger into this bootstrap/loader fixture.
template<class... Args> static void FixtureLogInfo(const char*, const Args&...) {}
#define LOG_INFO(...) FixtureLogInfo(__VA_ARGS__)
#define WINAPI
using DWORD=std::uint32_t; using HMODULE=void*; using FARPROC=void(*)(); using LPCWSTR=const wchar_t*;
struct Handle {std::fstream file;}; using HANDLE=Handle*;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(-1)
constexpr DWORD ERROR_SUCCESS=0,RRF_RT_REG_SZ=1,GENERIC_READ=1,GENERIC_WRITE=2,FILE_SHARE_READ=1;
constexpr DWORD OPEN_EXISTING=1,CREATE_NEW=2,FILE_ATTRIBUTE_NORMAL=1,FILE_FLAG_WRITE_THROUGH=4;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0u,FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8;
constexpr DWORD LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR=1,LOAD_LIBRARY_SEARCH_DEFAULT_DIRS=2;
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_PIN=1;
constexpr std::uint16_t IMAGE_DOS_SIGNATURE=0x5a4d;
constexpr std::uint32_t IMAGE_NT_SIGNATURE=0x4550;
constexpr int HKEY_CURRENT_USER=1;
struct IMAGE_DOS_HEADER {std::uint16_t e_magic;std::int32_t e_lfanew;};
struct IMAGE_NT_HEADERS {std::uint32_t Signature;struct {std::uint32_t SizeOfImage;} OptionalHeader;};
static std::string fixtureCase;
static bool fixtureNewRuntime=false;
static std::filesystem::path fixtureRoot;
static int loadCalls=0,hostCalls=0;
static bool checkedHostLive=false;
static bool hostIdentityVerified=false;
static const DanielRuntime::Contract::HostArgs* argsRetained=nullptr;
alignas(16) static std::array<unsigned char,8192> image{};
namespace DanielRuntime {
bool IsAvailable();void StartAsync();bool EnsureStarted();bool IsStarted();HMODULE Module();
FARPROC GetExport(const char*);bool IsHostCaller(const void*);bool ShouldSuppressOverlayKey(int,const void*);
std::string Status();std::string RuntimePath();void SetProviderStatus(const std::string&);
}
enum class FGNvngxReplacement {None=0,Daniel=6};
template<class T> struct Opt {
    std::optional<T> value;
    bool has_value()const{return value.has_value();}
    T value_or_default()const{return value.value_or(T{});}
    T& operator*(){return *value;}
    const T& operator*()const{return *value;}
};
// Match the production CustomOptional accessor without sharing implementation.
template<class T> struct CfgOpt {
    std::optional<T> data;
    bool has_value()const{return data.has_value();}
    T value()const{return data.value();}
    T value_or_default()const{return data.value_or(T{});}
};
struct Config {
    CfgOpt<std::wstring> MainDllPath;
    CfgOpt<std::filesystem::path> DanielMfgRuntimePath,DanielMfgDataPath;
    struct Selection {::FGNvngxReplacement value=::FGNvngxReplacement::Daniel;
        ::FGNvngxReplacement value_or_default()const{return value;}} FGNvngxReplacement;
    static Config* Instance();
};
static Config config;
Config* Config::Instance(){return &config;}
namespace Util {std::filesystem::path DllPath(){return fixtureRoot/"mod/OptiScaler.dll";}}
static std::uint32_t HostAbi(){return fixtureCase=="wrong-abi"?2:1;}
static const char* HostVersion(){
    if(fixtureCase=="wrong-version") return fixtureNewRuntime?"v0.9.0-pre3":"v0.10.0-pre.1";
    return fixtureNewRuntime?"v0.10.0-pre.1":"v0.9.0-pre3";
}
static int HostStart(const DanielRuntime::Contract::HostArgs* args){
    ++hostCalls;argsRetained=args;
    assert(args->size==80 && args->abi==1);
    assert(std::string(args->loaderName)=="version");
    assert(std::string(args->loaderVersion)==(fixtureNewRuntime?"v0.10.0-pre.1":"v0.9.0-pre3"));
    auto contents=[](const std::filesystem::path& path){std::ifstream file(path,std::ios::binary);return std::string(std::istreambuf_iterator<char>(file),{});};
    assert(contents(fixtureRoot/"mod/DanielMFG/store/settings.ini")==DanielRuntime::Contract::kGlobalSettings);
    assert(contents(fixtureRoot/"mod/DanielMFG/neuralhub.ini")==DanielRuntime::Contract::kGameSettings);
    assert(!std::filesystem::exists(fixtureRoot/"game/neuralhub.ini"));
    assert(DanielRuntime::Module()==image.data());
    assert(DanielRuntime::ShouldSuppressOverlayKey(255,image.data()+10));
    if(fixtureCase=="reentrant") assert(!DanielRuntime::EnsureStarted());
    return fixtureCase=="host-refused"?0:1;
}
static HMODULE RealGetModule(LPCWSTR){return fixtureCase=="foreign-loaded"?image.data():nullptr;}
template<class C> static HMODULE RealLoad(const C* path,HANDLE,DWORD){
    ++loadCalls;assert(std::filesystem::path(path).is_absolute());assert(checkedHostLive);
    return fixtureCase=="load-fails"?nullptr:image.data();
}
static FARPROC RealGetProc(HMODULE module,const char* name){
    assert(module==image.data());
    if(fixtureCase=="missing-exports")return nullptr;
    if(std::strcmp(name,"NeuralHub_HostAbi")==0)return reinterpret_cast<FARPROC>(HostAbi);
    if(std::strcmp(name,"NeuralHub_HostVersion")==0)return reinterpret_cast<FARPROC>(HostVersion);
    if(std::strcmp(name,"NeuralHub_HostStart")==0)return reinterpret_cast<FARPROC>(HostStart);
    return nullptr;
}
struct KernelBaseProxy {
    using PFN_GetProcAddress=FARPROC(*)(HMODULE,const char*);
    static auto GetModuleHandleW_(){return RealGetModule;}
    static auto LoadLibraryExW_(){return RealLoad<char>;}
    static auto GetProcAddress_(){return RealGetProc;}
};
namespace KernelHooks {bool DanielRoutingReady(){return fixtureCase!="routing-fails";}}
namespace OptiInput {bool InstallDanielOverlayKeyHooks(){return fixtureCase!="hooks-fail";}}
namespace DlssNr::Backend {class CheckedAsset {
    bool host=false;
public:
    ~CheckedAsset(){if(host)checkedHostLive=false;}
    bool Open(const std::filesystem::path& p,std::uint64_t bytes,std::string_view sha){
        if(p.filename()=="neuralhub_host.dll") {
            host=true;
            // Match CheckedAsset's file-length check as well as the injected hash
            // result. A wrong production profile is a verification rejection,
            // never an assertion inside the fake that could mask another branch.
            checkedHostLive=std::filesystem::file_size(p)==bytes &&
                bytes==(fixtureNewRuntime?15724544:12127744) &&
                sha==(fixtureNewRuntime?"2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89":"5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b") &&
                fixtureCase!="wrong-identity";
            hostIdentityVerified=checkedHostLive;
            return checkedHostLive;
        }
        return fixtureCase!="wrong-model-hash" && bytes==5 && sha==std::string(64,'a');
    }
};}
static DWORD GetCurrentThreadId(){return static_cast<DWORD>(std::hash<std::thread::id>{}(std::this_thread::get_id())|1u);}
static DWORD GetCurrentProcessId(){return 12;}
static DWORD GetLastError(){return 5;}
static long RegGetValueW(int,LPCWSTR,LPCWSTR,DWORD,void*,void*,DWORD*){return 2;}
template<class C> static DWORD GetPrivateProfileStringW(LPCWSTR section,LPCWSTR key,LPCWSTR,wchar_t* value,DWORD capacity,const C* path){
    std::ifstream in{std::filesystem::path(path)};std::string line,current,found;
    const std::wstring wideKey=key,wideSection=section;
    const std::string wanted(wideKey.begin(),wideKey.end()),wantedSection(wideSection.begin(),wideSection.end());
    while(std::getline(in,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.starts_with("[")&&line.ends_with("]"))current=line.substr(1,line.size()-2);
        if(current==wantedSection&&line.starts_with(wanted+"="))found=line.substr(wanted.size()+1);
    }
    const auto size=std::min<std::size_t>(found.size(),capacity-1);
    for(std::size_t i=0;i<size;++i)value[i]=found[i];value[size]=0;return static_cast<DWORD>(size);
}
template<class C> static DWORD GetFileAttributesW(const C* path){return std::filesystem::exists(std::filesystem::path(path))?FILE_ATTRIBUTE_NORMAL:INVALID_FILE_ATTRIBUTES;}
template<class C> static HANDLE CreateFileW(const C* path,DWORD access,DWORD,void*,DWORD creation,DWORD,void*){
    if(fixtureCase=="config-fails"&&creation==CREATE_NEW)return INVALID_HANDLE_VALUE;
    auto* handle=new Handle;
    const auto mode=std::ios::binary|(access==GENERIC_WRITE?(std::ios::out|std::ios::trunc):std::ios::in);
    handle->file.open(std::filesystem::path(path),mode);
    if(!handle->file){delete handle;return INVALID_HANDLE_VALUE;}return handle;
}
static bool WriteFile(HANDLE handle,const void* text,DWORD length,DWORD* written,void*){handle->file.write(static_cast<const char*>(text),length);*written=length;return bool(handle->file);}
static bool FlushFileBuffers(HANDLE h){h->file.flush();return bool(h->file);}
static bool CloseHandle(HANDLE handle){if(handle && handle!=INVALID_HANDLE_VALUE)delete handle;return true;}
template<class C> static bool MoveFileExW(const C* from,const C* to,DWORD){std::error_code ec;std::filesystem::rename(std::filesystem::path(from),std::filesystem::path(to),ec);return !ec;}
template<class C> static bool DeleteFileW(const C* path){return std::filesystem::remove(std::filesystem::path(path));}
static DWORD GetModuleFileNameW(HMODULE module,wchar_t* result,DWORD capacity){
    const auto path=module?(fixtureRoot/(fixtureCase=="path-mismatch"?"foreign/neuralhub_host.dll":"mod/DanielMFG/runtime/neuralhub_host.dll")):(fixtureRoot/"game/game.exe");
    const auto wide=path.wstring();assert(wide.size()+1<capacity);std::copy(wide.begin(),wide.end(),result);result[wide.size()]=0;return wide.size();
}
static bool GetModuleHandleExW(DWORD,LPCWSTR,HMODULE* module){*module=image.data();return fixtureCase!="pin-fails";}
static HANDLE CreateThread(void*,std::size_t,DWORD(*entry)(void*),void* arg,DWORD,DWORD*){
    if(fixtureCase=="thread-fails")return nullptr;
    std::thread([entry,arg]{entry(arg);}).detach();return new Handle;
}
static void ConfigureFixture(){
    config.MainDllPath.data=(fixtureRoot/"mod").wstring();
    auto touch=[](const std::filesystem::path& path){std::filesystem::create_directories(path.parent_path());std::ofstream(path)<<"asset";};
    touch(fixtureRoot/"mod/DanielMFG/runtime/neuralhub_host.dll");
    std::filesystem::resize_file(fixtureRoot/"mod/DanielMFG/runtime/neuralhub_host.dll",
        fixtureCase=="unknown-size"?15724543:(fixtureNewRuntime?15724544:12127744));
    touch(fixtureRoot/"mod/DanielMFG/data/models/fg.dll");
    touch(fixtureRoot/"foreign/neuralhub_host.dll");
    std::ofstream(fixtureRoot/"mod/DanielMFG/data/index.ini")<<"[fg]\nFile=models/fg.dll\nSha256="<<std::string(64,'a')<<"\nFileVersion=310.9.16.0\n";
    auto* dos=reinterpret_cast<IMAGE_DOS_HEADER*>(image.data());dos->e_magic=IMAGE_DOS_SIGNATURE;dos->e_lfanew=64;
    auto* nt=reinterpret_cast<IMAGE_NT_HEADERS*>(image.data()+64);nt->Signature=IMAGE_NT_SIGNATURE;nt->OptionalHeader.SizeOfImage=image.size();
}
