#pragma once
#include <framegen/nvngx/DanielNrAssets.h>
#include <diagnostics/FaultEvidenceOperations.h>
#include <framegen/nvngx/DanielHostContract.h>
#include <framegen/nvngx/DanielSharedSettings.h>
#include <dlssnr/backend/Kind.h>
#include <framegen/nvngx/DanielRuntimePaths.h>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cerrno>
#include <cstdio>
#include <sys/stat.h>
#include <condition_variable>
#include <cstdint>
#include <cwctype>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <limits>
#include <mutex>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
#include <format>
// Preserve argument evaluation at the production logging boundary without
// introducing the platform logger into this bootstrap/loader fixture.
static std::mutex fixtureLogMutex;
static std::vector<std::string> fixtureLog;
static thread_local std::uint32_t fixtureLastError=5;
static bool fixtureClobberLogError=false;
static void FixtureRecord(std::string value) {
    std::lock_guard lock(fixtureLogMutex); fixtureLog.push_back(std::move(value));
}
template<class... Args> static void FixtureLogInfo(std::format_string<Args...> format, Args&&... args) {
    FixtureRecord(std::format(format, std::forward<Args>(args)...));
    if(fixtureClobberLogError)fixtureLastError=1234;
}
#define LOG_INFO(...) FixtureLogInfo(__VA_ARGS__)
#define WINAPI
using DWORD=std::uint32_t; using HMODULE=void*; using FARPROC=void(*)(); using LPCWSTR=const wchar_t*;
struct Handle {std::filesystem::path path;std::FILE* file=nullptr; ~Handle(){if(file)std::fclose(file);} }; using HANDLE=Handle*;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(-1)
constexpr DWORD ERROR_SUCCESS=0,RRF_RT_REG_SZ=1,GENERIC_READ=1,GENERIC_WRITE=2,FILE_SHARE_READ=1;
constexpr DWORD OPEN_EXISTING=1,CREATE_NEW=2,FILE_ATTRIBUTE_NORMAL=1,FILE_FLAG_WRITE_THROUGH=4;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0u,FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16,FILE_READ_ATTRIBUTES=128,FILE_FLAG_OPEN_REPARSE_POINT=2048,
    FILE_FLAG_BACKUP_SEMANTICS=4096,ERROR_FILE_NOT_FOUND=2;
constexpr DWORD FILE_SHARE_WRITE=2,FILE_SHARE_DELETE=4;
struct BY_HANDLE_FILE_INFORMATION {
    DWORD dwFileAttributes{},dwVolumeSerialNumber{},nFileIndexHigh{},nFileIndexLow{};
};
static unsigned metadataFault=0;
constexpr DWORD MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8;
constexpr DWORD LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR=1,LOAD_LIBRARY_SEARCH_DEFAULT_DIRS=2;
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_PIN=1;
constexpr std::uint16_t IMAGE_DOS_SIGNATURE=0x5a4d;
constexpr std::uint32_t IMAGE_NT_SIGNATURE=0x4550;
constexpr int HKEY_CURRENT_USER=1;
constexpr int TRUE = 1, CSTR_EQUAL = 2;
// The path fixtures use ASCII. Native Windows provides Unicode ordinal comparison.
static int CompareStringOrdinal(const wchar_t* a, int na, const wchar_t* b, int nb, int ignoreCase) {
    assert(na >= 0 && nb >= 0 && ignoreCase == TRUE);
    if (na != nb) return na < nb ? 1 : 3;
    for (int i = 0; i < na; ++i) {
        auto left = std::towupper(a[i]), right = std::towupper(b[i]);
        if (left != right) return left < right ? 1 : 3;
    }
    return CSTR_EQUAL;
}
struct IMAGE_DOS_HEADER {std::uint16_t e_magic;std::int32_t e_lfanew;};
struct IMAGE_NT_HEADERS {std::uint32_t Signature;struct {std::uint32_t SizeOfImage;} OptionalHeader;};
static std::string fixtureCase;
static bool fixtureNewRuntime=false;
static std::filesystem::path fixtureRoot;
static std::filesystem::path fixtureLoadedHost;
static unsigned fixtureIniReads=0;
static int loadCalls=0,hostCalls=0,carrierLoads=0;
static std::promise<void> carrierWorkerChecked;
alignas(16) static unsigned char carrierImage[512] {};
static bool checkedHostLive=false;
static bool hostIdentityVerified=false;
static const DanielRuntime::Contract::HostArgs* argsRetained=nullptr;
alignas(16) static std::array<unsigned char,8192> image{};
namespace DanielRuntime {
std::string_view StartedVersion(); bool IsAvailable(); bool IsNrCarrier(HMODULE); bool NrReady(); bool FgReady(); void CaptureLaunchFg(bool); void StartAsync();bool EnsureStarted();bool IsStarted();HMODULE Module();
bool IsNrCarrierLoad(std::wstring_view) noexcept;
FARPROC GetExport(const char*);bool IsHostCaller(const void*);bool ShouldSuppressOverlayKey(int,const void*);
std::string Status();std::string RuntimePath();void SetProviderStatus(const std::string&);
}
enum class FGNvngxReplacement {None,Nukems,Arturs,FFX,Combo,Custom,Daniel,OpenFG};
template<class T> struct Opt {
    std::optional<T> value;
    bool has_value()const{return value.has_value();}
    T value_or_default()const{return value.value_or(T{});}
    T& operator*(){return *value;}
    const T& operator*()const{return *value;}
};
// Match the production CustomOptional accessor without sharing implementation.
static const void* fixtureModelPathReadTarget = nullptr;
static std::promise<void>* fixtureModelPathReadReached = nullptr;
static std::shared_future<void> fixtureModelPathReadRelease;
template<class T> struct CfgOpt {
    std::optional<T> data;
    bool has_value()const{return data.has_value();}
    T value()const{return data.value();}
    T value_or_default()const{
        if (this==fixtureModelPathReadTarget) {
            fixtureModelPathReadReached->set_value();
            fixtureModelPathReadRelease.wait();
        }
        return data.value_or(T{});
    }
    void operator=(T value){data=std::move(value);}
};
struct Config {
    CfgOpt<std::string> DanielNrModel {{std::string("Auto")}};
    CfgOpt<bool> DanielNrFastEnabled {{false}};
    CfgOpt<float> DanielNrFastStrength {{2.f}};
    CfgOpt<unsigned> DanielNrPasses {{1}};
    CfgOpt<float> DanielNrStructure {{1.f}}, DanielNrTone {{0.f}};
    CfgOpt<std::string> DanielNrQuality {{std::string("fast")}};
    // Production MainDllPath has no default accessor.
    std::optional<std::wstring> MainDllPath;
    CfgOpt<std::filesystem::path> DanielMfgRuntimePath,DanielMfgDataPath;
    struct DanielPaths {std::filesystem::path runtime,data;bool operator==(const DanielPaths&) const = default;};
    enum class DanielPathTarget {Runtime,Data};
    mutable std::mutex _danielMfgPathsMutex;
    struct NrModelFlags {bool original=false,pendingInt4=false;};
    struct AssetConfig {DanielPaths paths;std::filesystem::path module,legacy;NrModelFlags flags;};
    std::filesystem::path _nrModuleDirectory,_nrLegacyDirectory;
    std::atomic<const std::filesystem::path*> _normalizedNrLibrary{};
    NrModelFlags AssetModelFlags() const{return {};}
    bool TryCaptureNrAssetConfig(AssetConfig&) const;
    AssetConfig ReadNrAssetConfig() const;
    AssetConfig NrAssetConfigLocked() const;
    DanielPaths DanielMfgPaths() const;
    void SetDanielMfgPath(DanielPathTarget target,std::filesystem::path path);
    struct Selection {::FGNvngxReplacement value=::FGNvngxReplacement::Daniel;
        ::FGNvngxReplacement value_or_default()const{return value;}
        std::optional<::FGNvngxReplacement> value_for_config()const{return value;}
        void set_from_config(::FGNvngxReplacement v){value=v;}
        void operator=(::FGNvngxReplacement v){value=v;}
    } FGNvngxReplacement;
    static Config* Instance();
};
// @CONFIG_METHODS@
static Config config;
static bool selectNr = false;
static bool fixtureLaunchFg = false;
namespace DlssNr::Idle { inline std::atomic<bool> processTerminating{}; }
namespace DlssNr::Backend { void ModelChanged(Kind) {} Kind ActiveKindFromConfig() { return selectNr ? Kind::Daniel : Kind::Off; } }
Config* Config::Instance(){return &config;}
namespace Util {std::filesystem::path DllPath(){return fixtureRoot/"mod/OptiScaler.dll";}}
static std::uint32_t HostAbi(){return fixtureCase=="wrong-abi"?2:1;}
static const char* HostVersion(){
    if(fixtureCase=="wrong-version") return fixtureNewRuntime?"v0.9.0-pre3":"v0.10.0-pre.1";
    return fixtureNewRuntime?"v0.10.0-pre.1":"v0.9.0-pre3";
}
// Host ABI directory strings include a trailing Windows separator on all fixture platforms.
static std::filesystem::path FixtureDirectory(const wchar_t* value){
    std::wstring path(value);
    if(!path.empty() && path.back()==L'\\')path.pop_back();
    return std::filesystem::path(path);
}
static int HostStart(const DanielRuntime::Contract::HostArgs* args){
    FixtureRecord("HOST:HostStart");
    ++hostCalls;argsRetained=args;
    assert(args->size==80 && args->abi==1);
    assert(std::string(args->loaderName)=="version");
    assert(std::string(args->loaderVersion)==(fixtureNewRuntime?"v0.10.0-pre.1":"v0.9.0-pre3"));
    auto contents=[](const std::filesystem::path& path){std::ifstream file(path,std::ios::binary);return std::string(std::istreambuf_iterator<char>(file),{});};
    assert(contents(FixtureDirectory(args->storeDirectory)/"settings.ini")==DanielRuntime::Contract::kGlobalSettings);
    const bool expectFg = fixtureLaunchFg && fixtureCase!="shared-no-fg";
    assert(contents(args->iniPath) ==
        DanielRuntime::Shared::GameSettings({false, expectFg}, {},fixtureNewRuntime&&carrierLoads>0));
    assert(!std::filesystem::exists(fixtureRoot/"game/neuralhub.ini"));
    assert(DanielRuntime::Module()==image.data());
    assert(DanielRuntime::ShouldSuppressOverlayKey(255,image.data()+10));
    if(fixtureCase=="reentrant") assert(!DanielRuntime::EnsureStarted());
    return fixtureCase=="host-refused"?0:1;
}
static HMODULE RealGetModule(LPCWSTR){return fixtureCase=="foreign-loaded"?image.data():nullptr;}
static unsigned char ordinaryFfxImage;
struct FfxApiProxy {
    static HMODULE Dx12Module() { return &ordinaryFfxImage; }
    static std::wstring Dx12Module_Path() {
        return (fixtureRoot / "mod/OptiScaler/amd_fidelityfx_loader_dx12.dll").wstring();
    }
    static void InitFfxDx12(HMODULE) { assert(false); }
};
struct NtdllProxy {
    static HMODULE LoadLibraryExW_Ldr(const wchar_t* path, void*, DWORD) {
        assert(path == FfxApiProxy::Dx12Module_Path());
        return &ordinaryFfxImage;
    }
};
// @CARRIER_ROUTE@
template<class C> static HMODULE RealLoad(const C* path,HANDLE,DWORD flags){
    assert(std::filesystem::path(path).is_absolute());assert(checkedHostLive);
    if (std::filesystem::path(path).filename()=="amd_fidelityfx_dx12.dll") {
        assert(DanielRuntime::IsNrCarrier(carrierImage) && !DanielRuntime::IsNrCarrier(image.data()));
        assert(flags == (LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS));
        ++carrierLoads;
        const auto expected = std::filesystem::path(path);
        const auto request = expected.wstring();
        if (HMODULE redirected = FixtureLoadLibraryCheckW(request)) return redirected;
        if (fixtureCase.starts_with("nr-carrier-")) {
            HMODULE foreignThread = nullptr;
            std::thread other([&] { foreignThread = FixtureLoadLibraryCheckW(request); });
            other.join();
            assert(foreignThread == &ordinaryFfxImage);
            assert(FixtureLoadLibraryCheckW(expected.filename().wstring()) == &ordinaryFfxImage);
            const auto otherDirectory = expected.parent_path().parent_path() / "another" / expected.filename();
            assert(otherDirectory.wstring().size() == request.size());
            assert(FixtureLoadLibraryCheckW(otherDirectory.wstring()) == &ordinaryFfxImage);
            auto caseVariant = request;
            caseVariant.back() = L'L';
            assert(!FixtureLoadLibraryCheckW(caseVariant));
            if (fixtureCase == "nr-carrier-load-throws") throw std::runtime_error("fixture loader exception");
            if (fixtureCase == "nr-carrier-wrong-image") return &ordinaryFfxImage;
        }
        return carrierImage;
    }
    ++loadCalls;
    fixtureLoadedHost=path;
    if(fixtureCase=="load-fails" && fixtureClobberLogError)fixtureLastError=126;
    return fixtureCase=="load-fails"?nullptr:image.data();
}
static FARPROC RealGetProc(HMODULE module,const char* name){
    if(module==carrierImage) {
        if (fixtureCase == "nr-carrier-routing") {
            const auto path = fixtureRoot / "mod/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll";
            assert(FixtureLoadLibraryCheckW(path.wstring()) == &ordinaryFfxImage);
        }
        if(std::strcmp(name,"LemmylevniFfxCopyIdentity")==0)
            return reinterpret_cast<FARPROC>(+[] { return "Lemmylevni public FFX identity copy adapter 2.3.6 (not AMD FSR)"; });
        return reinterpret_cast<FARPROC>(carrierImage+32); // Readable fixture entry cells; no code is executed here.
    }
    assert(module==image.data());
    if(fixtureCase=="missing-exports")return nullptr;
    if(std::strcmp(name,"NeuralHub_HostAbi")==0)return reinterpret_cast<FARPROC>(HostAbi);
    if(std::strcmp(name,"NeuralHub_HostVersion")==0)return reinterpret_cast<FARPROC>(HostVersion);
    if(std::strcmp(name,"NeuralHub_HostStart")==0)return reinterpret_cast<FARPROC>(HostStart);
    return nullptr;
}
static HMODULE RealGetModuleA(const char*) { return nullptr; }
struct KernelBaseProxy {
    using PFN_LoadLibraryExW=HMODULE(*)(const char*,HANDLE,DWORD);
    static auto GetModuleHandleA_(){return RealGetModuleA;}
    using PFN_GetProcAddress=FARPROC(*)(HMODULE,const char*);
    static auto GetModuleHandleW_(){return RealGetModule;}
    static auto LoadLibraryExW_(){return RealLoad<char>;}
    static auto GetProcAddress_(){return RealGetProc;}
};
namespace DanielRuntime::Scope {
struct Originals { decltype(&RealGetProc) getProc; decltype(&RealGetModuleA) moduleA;
                   decltype(&RealGetModule) moduleW; KernelBaseProxy::PFN_LoadLibraryExW load; };
inline bool scopeInstalled = false;
void Install(HMODULE, HMODULE, Originals) { scopeInstalled = true; }
bool Intact() { return scopeInstalled; }
}
namespace KernelHooks {bool DanielRoutingReady(){return fixtureCase!="routing-fails";}}
namespace OptiInput {bool InstallDanielOverlayKeyHooks(){return fixtureCase!="hooks-fail";}}
static std::promise<void> hashEntered, continueHash,acceptEntered,continueAccept;
static thread_local bool pauseBeforeAccept=false;
namespace DlssNr::Backend {class CheckedAsset {
    bool host=false;
public:
    ~CheckedAsset(){if(host)checkedHostLive=false;}
    bool Open(const std::filesystem::path& p,std::uint64_t bytes,std::string_view sha){
        if(p.filename()=="neuralhub_host.dll") {
            if(fixtureCase=="nr-stale-config" || fixtureCase=="nr-file-changed"){hashEntered.set_value();continueHash.get_future().wait();}
            host=true;
            // Match CheckedAsset's file-length check as well as the injected hash
            // result. A wrong production profile is a verification rejection,
            // never an assertion inside the fake that could mask another branch.
            checkedHostLive=std::filesystem::file_size(p)==bytes &&
                bytes==(fixtureNewRuntime?15724544:12127744) &&
                sha==(fixtureNewRuntime?"2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89":"5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b") &&
                fixtureCase!="wrong-identity" &&
                !(fixtureCase=="hint-wrong-identity" && p.parent_path()==fixtureRoot/"installed/runtime");
            hostIdentityVerified=checkedHostLive;
            return checkedHostLive;
        }
        return fixtureCase!="wrong-model-hash" && bytes==5 && sha==std::string(64,'a');
    }
};}
static DWORD GetCurrentThreadId(){return static_cast<DWORD>(std::hash<std::thread::id>{}(std::this_thread::get_id())|1u);}
static DWORD fixturePid=12;
static uint64_t fixtureBirth=321;
static DWORD GetCurrentProcessId(){return fixturePid;}
struct FILETIME {DWORD dwLowDateTime,dwHighDateTime;};
static HANDLE GetCurrentProcess(){return reinterpret_cast<HANDLE>(1);}
static bool GetProcessTimes(HANDLE,FILETIME* birth,FILETIME*,FILETIME*,FILETIME*){
    *birth={DWORD(fixtureBirth),DWORD(fixtureBirth>>32)};
    return fixtureCase!="times-denied";
}
constexpr DWORD ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183;
static unsigned fixtureTempCollisions=0;
static DWORD GetLastError(){return fixtureLastError;}
static std::filesystem::path fixtureRegistryStore;
static long RegGetValueW(int,LPCWSTR,LPCWSTR name,DWORD,void*,void* value,DWORD* size){
    if (std::wstring_view(name)!=L"StorePath" || fixtureRegistryStore.empty()) return 2;
    const auto store=fixtureRegistryStore.wstring();
    const auto bytes=static_cast<DWORD>((store.size()+1)*sizeof(wchar_t));
    if (value && *size >= bytes) std::memcpy(value,store.c_str(),bytes);
    *size=bytes;
    return ERROR_SUCCESS;
}
template<class C> static DWORD GetPrivateProfileStringW(LPCWSTR section,LPCWSTR key,LPCWSTR,wchar_t* value,DWORD capacity,const C* path){
    ++fixtureIniReads;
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
template<class C> static DWORD GetFileAttributesW(const C* raw){
    const std::filesystem::path path(raw);
    if(std::filesystem::is_symlink(path))return FILE_ATTRIBUTE_REPARSE_POINT;
    if(!std::filesystem::exists(path)){fixtureLastError=ERROR_FILE_NOT_FOUND;return INVALID_FILE_ATTRIBUTES;}
    return std::filesystem::is_directory(path)?FILE_ATTRIBUTE_DIRECTORY:FILE_ATTRIBUTE_NORMAL;
}
template<class C> static HANDLE CreateFileW(const C* path,DWORD access,DWORD,void*,DWORD creation,DWORD flags,void*){
    const auto file=std::filesystem::path(path);
    if(access==FILE_READ_ATTRIBUTES && metadataFault==1 && file.filename()=="amd_fidelityfx_dx12.dll")
        return INVALID_HANDLE_VALUE;
    if ((flags & FILE_FLAG_BACKUP_SEMANTICS) && fixtureCase=="deny-session-open" &&
        file.parent_path().filename()=="sessions") {
        fixtureLastError=5;
        return INVALID_HANDLE_VALUE;
    }
    if (creation==CREATE_NEW && fixtureCase=="config-fails") {
        fixtureLastError=5;
        return INVALID_HANDLE_VALUE;
    }
    if (creation==CREATE_NEW && fixtureTempCollisions) {
        --fixtureTempCollisions;
        if (auto* other=std::fopen(file.string().c_str(),"wbx")) {
            std::fputs("unrelated temporary file",other);
            std::fclose(other);
        }
    }
    auto* handle=new Handle;
    handle->path=file;
    if (flags & FILE_FLAG_BACKUP_SEMANTICS) {
        if(GetFileAttributesW(path)!=INVALID_FILE_ATTRIBUTES)return handle;
        delete handle;return INVALID_HANDLE_VALUE;
    }
    // C11 exclusive creation gives CREATE_NEW its real existing-file behavior.
    const char* mode=creation==CREATE_NEW ? "wbx" : (access==GENERIC_READ || access==FILE_READ_ATTRIBUTES) ? "rb" : "r+b";
    handle->file=std::fopen(file.string().c_str(),mode);
    if(!handle->file) {
        fixtureLastError=errno==EEXIST ? ERROR_FILE_EXISTS : 5;
        delete handle;
        return INVALID_HANDLE_VALUE;
    }
    return handle;
}
static bool GetFileInformationByHandle(HANDLE handle,BY_HANDLE_FILE_INFORMATION* info){
    if(fixtureCase=="deny-session-info" && handle->path.parent_path().filename()=="sessions"){
        fixtureLastError=5;
        return false;
    }
    info->dwFileAttributes=GetFileAttributesW(handle->path.c_str());
    if(info->dwFileAttributes==INVALID_FILE_ATTRIBUTES)return false;
    if(!handle->file)return true; // Directory handles expose the attributes used by the parent pin checks.
    if(handle->path.filename()=="amd_fidelityfx_dx12.dll"){
        if(metadataFault==2)return false;
        if(metadataFault==3)return true;
    }
    struct stat file{};
    if(fstat(fileno(handle->file),&file))return false;
    info->dwVolumeSerialNumber=static_cast<DWORD>(file.st_dev);
    info->nFileIndexHigh=static_cast<DWORD>(std::uint64_t(file.st_ino)>>32);
    info->nFileIndexLow=static_cast<DWORD>(file.st_ino);
    return true;
}
static bool WriteFile(HANDLE handle,const void* text,DWORD length,DWORD* written,void*){
    *written=static_cast<DWORD>(std::fwrite(text,1,length,handle->file));
    return *written==length;
}
static bool FlushFileBuffers(HANDLE h){return std::fflush(h->file)==0;}
static bool CloseHandle(HANDLE handle){if(handle && handle!=INVALID_HANDLE_VALUE)delete handle;return true;}
template<class C> static bool MoveFileExW(const C* from,const C* to,DWORD){
    const auto name=std::filesystem::path(to).filename();
    if((fixtureCase=="deny-global" && name=="settings.ini") || (fixtureCase=="deny-game" && name=="neuralhub.ini")){
        fixtureLastError=5;return false;
    }
    if(fixtureCase=="rename-and-cleanup-fail")return false;
    std::error_code ec;std::filesystem::rename(std::filesystem::path(from),std::filesystem::path(to),ec);
    // Model an external writer racing the post-replacement verification.
    // The production readback and error handling still operate on real files.
    if(!ec && fixtureCase=="readback-mismatch")std::ofstream(std::filesystem::path(to))<<"UNVERIFIED CONTENT\n";
    return !ec;
}
template<class C> static bool DeleteFileW(const C* path){
    return fixtureCase!="rename-and-cleanup-fail" && std::filesystem::remove(std::filesystem::path(path));
}
static DWORD GetModuleFileNameW(HMODULE module,wchar_t* result,DWORD capacity){
    const auto path=module==&ordinaryFfxImage?std::filesystem::path(FfxApiProxy::Dx12Module_Path()):
        module==carrierImage?(fixtureRoot/"mod/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll"):module?
            (fixtureCase=="path-mismatch"?fixtureRoot/"foreign/neuralhub_host.dll":fixtureLoadedHost):(fixtureRoot/"game/game.exe");
    const auto wide=path.wstring();assert(wide.size()+1<capacity);std::copy(wide.begin(),wide.end(),result);result[wide.size()]=0;return wide.size();
}
static bool GetModuleHandleExW(DWORD,LPCWSTR addr,HMODULE* module){*module=addr==reinterpret_cast<LPCWSTR>(carrierImage)?carrierImage:image.data();return fixtureCase!="pin-fails";}
static HANDLE CreateThread(void*,std::size_t,DWORD(*entry)(void*),void* arg,DWORD,DWORD*){
    if(fixtureCase=="thread-fails")return nullptr;
    const bool checkCarrierScope = fixtureCase.starts_with("nr-carrier-");
    std::thread([entry, arg, checkCarrierScope] {
        entry(arg);
        if (checkCarrierScope) {
            const auto path = fixtureRoot / "mod/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll";
            assert(FixtureLoadLibraryCheckW(path.wstring()) == &ordinaryFfxImage);
            carrierWorkerChecked.set_value();
        }
    }).detach();return new Handle;
}
static void ConfigureFixture(bool installAssets=true){
    fixtureLaunchFg = config.FGNvngxReplacement.value == FGNvngxReplacement::Daniel;
    DanielRuntime::CaptureLaunchFg(fixtureLaunchFg);
    config.MainDllPath=(fixtureRoot/"mod").wstring();
    config._nrModuleDirectory=config._nrLegacyDirectory=fixtureRoot/"mod";
    auto* dos=reinterpret_cast<IMAGE_DOS_HEADER*>(image.data());dos->e_magic=IMAGE_DOS_SIGNATURE;dos->e_lfanew=64;
    auto* nt=reinterpret_cast<IMAGE_NT_HEADERS*>(image.data()+64);nt->Signature=IMAGE_NT_SIGNATURE;nt->OptionalHeader.SizeOfImage=image.size();
    if(!installAssets)return;
    auto touch=[](const std::filesystem::path& path){std::filesystem::create_directories(path.parent_path());std::ofstream(path)<<"asset";};
    touch(fixtureRoot/"mod/DanielMFG/runtime/neuralhub_host.dll");
    std::filesystem::resize_file(fixtureRoot/"mod/DanielMFG/runtime/neuralhub_host.dll",
        fixtureCase=="unknown-size"?15724543:(fixtureNewRuntime?15724544:12127744));
    if(fixtureCase.starts_with("hint-")) {
        const auto runtime=fixtureRoot/"installed/runtime";
        std::filesystem::create_directories(runtime);
        if(fixtureCase!="hint-missing-host")
            std::filesystem::copy_file(fixtureRoot/"mod/DanielMFG/runtime/neuralhub_host.dll",runtime/"neuralhub_host.dll");
        const auto hint=fixtureRoot/"mod/OptiScaler/DanielMFG/installation.ini";
        std::filesystem::create_directories(hint.parent_path());
        std::ofstream(hint) << "[NeuralHub]\nRuntimePath=" <<
            (fixtureCase=="hint-relative" ? "installed/runtime" : runtime.string()) << "\n";
        if(fixtureCase=="hint-explicit") {
            const auto explicitPath=fixtureRoot/"explicit/runtime";
            std::filesystem::create_directories(explicitPath);
            std::filesystem::copy_file(runtime/"neuralhub_host.dll",explicitPath/"neuralhub_host.dll");
            config.DanielMfgRuntimePath.data=explicitPath;
        }
    }
    touch(fixtureRoot/"mod/DanielMFG/data/models/fg.dll");
    touch(fixtureRoot/"foreign/neuralhub_host.dll");
    std::ofstream(fixtureRoot/"mod/DanielMFG/data/index.ini")<<"[fg]\nFile=models/fg.dll\nSha256="<<std::string(64,'a')<<"\nFileVersion=310.9.16.0\n";
    if (selectNr) {
        touch(FfxApiProxy::Dx12Module_Path());
        const auto carrier=fixtureRoot/"mod/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll";
        touch(carrier);
        if(fixtureCase!="shared-no-carrier") std::ofstream(carrier.string()+".sha256") << std::string(64,'a') << "\n";
        if(fixtureCase=="shared-no-fg") std::filesystem::remove(fixtureRoot/"mod/DanielMFG/data/models/fg.dll");
        if(fixtureCase!="shared-no-nr" && fixtureCase!="late-nr") {
            touch(fixtureRoot/"mod/DanielMFG/data/models/nr.dll");
            std::ofstream(fixtureRoot/"mod/DanielMFG/data/index.ini", std::ios::app) <<
                "[nr]\nFile=models/nr.dll\nSha256=" << std::string(64,'a') << "\n";
        }
    }
    if(fixtureCase.find("select-managed")!=std::string::npos) {
        const auto original=fixtureRoot/"mod/DanielMFG/data";
        const auto managed=fixtureRoot/"mod/OptiScaler/DanielMFG/lemmylevni-data";
        std::filesystem::create_directories(managed.parent_path());
        std::filesystem::copy(original,managed,std::filesystem::copy_options::recursive);
        if(fixtureCase!="nr-select-managed-complete") std::filesystem::remove(original/"models/fg.dll");
        if(fixtureCase=="select-managed-empty") std::filesystem::remove(managed/"models/fg.dll");
        if(fixtureCase=="select-managed-explicit") config.DanielMfgDataPath.data=original;
        if(fixtureCase=="nr-select-managed-changed") {
            std::ofstream(managed/"index.ini") <<
                "[nr]\nFile=models/nr.dll\nSha256=" << std::string(64,'b') <<
                "\n[fg]\nFile=models/fg.dll\nSha256=" << std::string(64,'a') << "\n";
        }
    }

}
