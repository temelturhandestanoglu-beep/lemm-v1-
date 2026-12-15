// Kit 3. One short-lived per-user registration for a synthetic process.
// No game path, external namespace, arbitrary component, or global operation.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#include <d3dshadercacheregistration.h>
#include <wrl/client.h>
#include <array>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

#pragma comment(lib, "d3d12.lib")
static_assert(sizeof(void*)==8 && D3D12_SDK_VERSION==621);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

namespace {
namespace fs = std::filesystem;
using Microsoft::WRL::ComPtr;
using View = std::string_view;
using U64 = std::uint64_t;
using App = ID3DShaderCacheApplication;
using Component = ID3DShaderCacheComponent;
constexpr wchar_t family[] = L"AMD_NAVI48:gfx1201";
constexpr U64 version = 0x0001000000000000ULL;
constexpr const wchar_t* banks[] = {L"b0",L"b1",L"b2"};

struct Failure { const char* step; HRESULT hr; };
void check(bool ok,const char* step) {
    if (!ok) throw Failure{step,E_INVALIDARG};
}
void api(HRESULT hr,const char* step) {
    if (hr!=S_OK) throw Failure{step,hr};
}
[[noreturn]] void winerror(const char* step) {
    const DWORD e=GetLastError();
    throw Failure{step,e ? HRESULT_FROM_WIN32(e) : E_FAIL};
}

bool hosted() {
    auto match=[](const wchar_t* key,const wchar_t* wanted) {
        wchar_t v[128]{};
        DWORD n=GetEnvironmentVariableW(key,v,128);
        return n && n<128 && !std::wcscmp(v,wanted);
    };
    return match(L"GITHUB_ACTIONS",L"true") && match(L"RUNNER_ENVIRONMENT",L"github-hosted")
        && match(L"GITHUB_REF",L"refs/heads/arastirma/asd");
}

U64 decimal(View s) {
    check(!s.empty() && s.size()<=20,"decimal-length");
    U64 value=0;
    const auto* last=s.data()+s.size();
    const auto r=std::from_chars(s.data(),last,value,10);
    check(r.ec==std::errc{} && r.ptr==last,"decimal");
    return value;
}
U64 parse_version(View s) {
    U64 value=0;
    for (unsigned i=0;i<4;++i) {
        auto end=s.find('.');
        check((end==View::npos)==(i==3),"version-length");
        auto part=decimal(s.substr(0,end));
        check(part<=65535,"version-range");
        value=(value<<16)|part;
        if (i<3) s.remove_prefix(end+1);
    }
    return value;
}

struct Args {
    View op;
    const wchar_t* side=L"A";
    const wchar_t* component=L"default";
    unsigned bank=0;
    U64 abi=0,profile=0;
    bool ci=false;
};
Args parse(int argc,char** argv) {
    check(argc>=2,"arguments");
    Args a{View(argv[1])};
    if (a.op=="interrupt" || a.op=="empty" || a.op=="remove") {
        check(argc==2 && (a.op!="interrupt" || hosted()),"mode");
        return a;
    }
    check((a.op=="add" || a.op=="verify") && (argc==7 || argc==8),"mode");
    const View side(argv[2]), component(argv[3]), bank(argv[4]);
    check(side=="A" || side=="B","side");
    check(component=="default" || component=="probe","component");
    check(bank.size()==1 && bank[0]>='0' && bank[0]<='2',"bank");
    a.side=side=="A" ? L"A" : L"B";
    a.component=component=="default" ? L"default" : L"probe";
    a.bank=unsigned(bank[0]-'0');
    a.abi=decimal(argv[5]);
    check(a.abi!=0,"abi");
    a.profile=parse_version(argv[6]);
    a.ci=argc==8;
    check(!a.ci || (View(argv[7])=="ci" && hosted()),"ci-guard");
    return a;
}

bool same(const wchar_t* path,const fs::path& expected) {
    return path && CompareStringOrdinal(path,-1,expected.c_str(),-1,TRUE)==CSTR_EQUAL;
}
bool exact(const wchar_t* value,const wchar_t* expected) {
    return value && std::wcscmp(value,expected)==0;
}

// Reject remote paths, junctions and symbolic links, including ancestors.
// During cleanup a missing payload is harmless. Removal uses the registered
// strings and never opens a file through a path obtained from the registration.
void local(const fs::path& path,bool dir,bool missing=false) {
    const auto drive=path.root_name().native();
    check(path.is_absolute() && drive.size()==2 && drive[1]==L':' &&
          GetDriveTypeW(path.root_path().c_str())==DRIVE_FIXED,"local-drive");
    auto current=path.root_path();
    for (const auto& part:path.relative_path()) {
        if (part.empty()) continue;
        check(part!=L"." && part!=L".." && part.native().find(L':')==std::wstring::npos,"path-segment");
        current/=part;
        const DWORD attr=GetFileAttributesW(current.c_str());
        if (attr==INVALID_FILE_ATTRIBUTES) {
            const DWORD code=GetLastError();
            if (missing && (code==ERROR_FILE_NOT_FOUND || code==ERROR_PATH_NOT_FOUND)) return;
            throw Failure{"path-attributes",HRESULT_FROM_WIN32(code)};
        }
        check(!(attr & FILE_ATTRIBUTE_REPARSE_POINT),"redirected-path");
        check(bool(attr & FILE_ATTRIBUTE_DIRECTORY)==(dir || current!=path),"path-kind");
    }
}
fs::path long_path(const fs::path& path) {
    std::array<wchar_t,32768> data{};
    DWORD n=GetLongPathNameW(path.c_str(),data.data(),32768);
    if (!n) winerror("long-path");
    check(n<32768,"path-length");
    return fs::path(data.data());
}
fs::path workspace() {
    std::array<wchar_t,32768> buf{};
    DWORD n=GetModuleFileNameW(nullptr,buf.data(),32768);
    if (!n) winerror("module-path");
    check(n<32768,"module-length");
    const fs::path self(buf.data()), root=self.parent_path();
    const auto leaf=root.filename().native();
    check(leaf.size()==36 && leaf.starts_with(L"ASDT") &&
          leaf.find_first_not_of(L"0123456789abcdef",4)==std::wstring::npos
          && same(self.c_str(),root/L"manager.exe"),"workspace-name");
    n=GetTempPathW(32768,buf.data());
    if (!n) winerror("temp-path");
    check(n<32768,"temp-length");
    const fs::path expected=fs::path(buf.data())/leaf;
    local(expected,true);
    local(self,false);
    // Python may launch this program via an 8.3 temp alias while .NET expands
    // the parent. Always construct *all* stored paths from the same long root.
    // Still require exact equality on readback; never accept a basename alone.
    const auto canonical=long_path(root);
    check(same(canonical.c_str(),long_path(expected)),"outside-temp");
    local(canonical/L"D3D12"/L"D3D12Core.dll",false);
    if (hosted()) std::printf("K3 PATH expanded=%d\n",int(!same(root.c_str(),canonical)));
    return canonical;
}

struct Marker {
    HANDLE file=INVALID_HANDLE_VALUE;
    Marker()=default;
    Marker(const Marker&)=delete;
    Marker& operator=(const Marker&)=delete;
    ~Marker() { if (file!=INVALID_HANDLE_VALUE) CloseHandle(file); }
    void hold(const fs::path& root) {
        const auto marker=root/L"owned.txt";
        local(marker,false);
        // Serialize mutations even when the launcher terminated while a child was alive.
        file=CreateFileW(marker.c_str(),GENERIC_READ,0,nullptr,OPEN_EXISTING,
                         FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
        if (file==INVALID_HANDLE_VALUE) winerror("marker-open");
        BY_HANDLE_FILE_INFORMATION info{};
        if (!GetFileInformationByHandle(file,&info)) winerror("marker-info");
        check(!(info.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY))
              && info.nNumberOfLinks==1,"marker-redirect");
        char bytes[37]{};
        DWORD read=0;
        if (!ReadFile(file,bytes,sizeof(bytes),&read,nullptr)) winerror("marker-read");
        check(read==36 && View(bytes,read)==root.filename().string(),"marker-mismatch");
    }
};

struct Client final : ID3DShaderCacheInstallerClient {
    const std::wstring name;
    explicit Client(const fs::path& root):name(root.filename().wstring()) {}
    HRESULT STDMETHODCALLTYPE GetInstallerName(SIZE_T* count,wchar_t* output) override {
        if (!count) return E_POINTER;
        const SIZE_T length=name.size()+1;
        const bool shortBuffer=output && *count<length;
        *count=length;
        if (shortBuffer) return HRESULT_FROM_WIN32(ERROR_INSUFFICIENT_BUFFER);
        if (output) std::memcpy(output,name.c_str(),length*sizeof(wchar_t));
        return S_OK;
    }
    D3D_SHADER_CACHE_APP_REGISTRATION_SCOPE STDMETHODCALLTYPE GetInstallerScope() override {
        return D3D_SHADER_CACHE_APP_REGISTRATION_SCOPE_USER;
    }
    HRESULT STDMETHODCALLTYPE HandleDriverUpdate(ID3DShaderCacheInstaller*) override { return E_NOTIMPL; }
};

D3D_SHADER_CACHE_APPLICATION_DESC app_description() {
    D3D_SHADER_CACHE_APPLICATION_DESC d{};
    d.pExeFilename=L"lab.exe";
    d.pName=L"LemmylevniASD";
    d.pEngineName=L"Lab";
    d.Version.Version=d.EngineVersion.Version=version;
    return d;
}

void validate_app(App* app,const fs::path& root,const Args& a,const Client& client) {
    const wchar_t *owner=nullptr,*stored=nullptr;
    api(app->GetInstallerName(&owner),"GetInstallerName");
    check(exact(owner,client.name.c_str()),"unexpected-owner");
    api(app->GetExePath(&stored),"GetExePath");
    const bool removing=a.op=="remove";
    const auto exe=root/a.side/L"lab.exe";
    if (same(stored,exe)) local(exe,false,removing);
    else {
        check(removing && same(stored,root/L"B"/L"lab.exe"),"unexpected-executable");
        local(root/L"B"/L"lab.exe",false,true);
    }
    D3D_SHADER_CACHE_APPLICATION_DESC d{};
    api(app->GetDesc(&d),"GetDesc");
    const auto expected=app_description();
    check(exact(d.pExeFilename,expected.pExeFilename) && exact(d.pName,expected.pName)
          && exact(d.pEngineName,expected.pEngineName) && d.Version.Version==version
          && d.EngineVersion.Version==version,"unexpected-application");
}

ComPtr<Component> validate_component(App* app,const fs::path& root,const Args& a) {
    const bool removing=a.op=="remove";
    const UINT n=app->GetComponentCount();
    if (removing && n==0) return {}; // Interrupted between the two registration calls.
    check(n==1,"component-count");
    ComPtr<Component> comp;
    api(app->GetComponent(0,IID_PPV_ARGS(&comp)),"GetComponent");
    check(bool(comp),"missing-component");
    const wchar_t *name=nullptr,*source=nullptr,*stored=nullptr;
    api(comp->GetComponentName(&name),"GetComponentName");
    check(exact(name,a.component) || (removing && exact(name,L"probe")),"unexpected-component");
    api(comp->GetStateObjectDatabasePath(&source),"GetStateObjectDatabasePath");
    check(comp->GetPrecompiledShaderDatabaseCount()==1,"file-count");
    D3D_SHADER_CACHE_PSDB_PROPERTIES props{};
    api(comp->GetPrecompiledShaderDatabases(1,&props),"GetPrecompiledShaderDatabases");
    check(exact(props.pAdapterFamily,family),"unexpected-family");
    api(comp->GetPrecompiledCachePath(family,&stored),"GetPrecompiledCachePath");
    for (unsigned i=0;i<3;++i) {
        if (!removing && i!=a.bank) continue;
        const auto src=root/banks[i]/L"128.sodb", dst=root/banks[i]/L"128.psdb";
        if (same(source,src) && same(props.pPsdbPath,dst) && same(stored,dst)) {
            local(src,false,removing);
            local(dst,false,removing);
            return comp;
        }
    }
    throw Failure{"unexpected-database",E_INVALIDARG};
}

constexpr bool matches(U64 abi,U64 profile,U64 lo,U64 hi,U64 targetProfile) {
    return lo<=abi && abi<=hi && (profile>>32)==(targetProfile>>32);
}
static_assert(matches(9007200633975115ULL,1,9007200633975115ULL,9007200633975115ULL,0));
static_assert(!matches(9007200633975115ULL,0,9007200633975116ULL,9007200633975117ULL,0));
static_assert(!matches(5,1ULL<<32,4,6,0));

bool supported(App* app,const Args& a) {
    const auto flags=D3D_SHADER_CACHE_TARGET_FLAG_NONE;
    const UINT count=app->GetPrecompileTargetCount(flags);
    std::printf("K3 TARGETS count=%u ci=%d abi=%llu profile=%llu\n",count,int(a.ci),a.abi,a.profile);
    check(count<=256,"unexpected-target-count");
    if (!count) {
        if (a.ci) {
            std::puts("K3 CI WARP no-target registration control");
            return true;
        }
        std::puts("K3 SKIP reason=no-targets");
        return false;
    }
    std::vector<D3D_SHADER_CACHE_COMPILER_PROPERTIES> targets(count);
    api(app->GetPrecompileTargets(count,targets.data(),flags),"GetPrecompileTargets");
    UINT found=0;
    for (auto& p:targets) {
        p.szAdapterFamily[127]=0;
        const bool sameFamily=exact(p.szAdapterFamily,family);
        const bool fit=sameFamily && matches(a.abi,a.profile,p.MinimumABISupportVersion,
            p.MaximumABISupportVersion,p.ApplicationProfileVersion.Version);
        found+=unsigned(fit);
        std::printf("K3 TARGET family=%s min=%llu max=%llu profile=%llu fit=%d\n",
            sameFamily ? "AMD_NAVI48:gfx1201" : "other",p.MinimumABISupportVersion,
            p.MaximumABISupportVersion,p.ApplicationProfileVersion.Version,int(fit));
    }
    if (found!=1) std::printf("K3 SKIP reason=%s\n",found ? "ambiguous-target" : "incompatible-target");
    return found==1;
}

int run(const Args& a) {
    const auto root=workspace();
    Marker marker;
    if (a.op!="empty") marker.hold(root);
    if (a.op=="add" || a.op=="interrupt") {
        const auto seal=root/L"sealed.txt";
        const auto state=GetFileAttributesW(seal.c_str());
        check(state==INVALID_FILE_ATTRIBUTES && GetLastError()==ERROR_FILE_NOT_FOUND,"sealed");
    }
    Client client(root);
    ComPtr<ID3DShaderCacheInstallerFactory> factory;
    api(D3D12GetInterface(CLSID_D3DShaderCacheInstallerFactory,IID_PPV_ARGS(&factory)),"InstallerFactory");
    check(bool(factory),"missing-factory");
    ComPtr<ID3DShaderCacheInstaller> reg;
    api(factory->CreateInstaller(&client,IID_PPV_ARGS(&reg)),"CreateInstaller");
    check(bool(reg),"missing-installer");
    const UINT count=reg->GetApplicationCount();
    if (a.op=="empty") {
        check(count==0,"preexisting-registration");
        std::puts("K3 EMPTY apps=0");
        return 0;
    }
    ComPtr<App> app;
    if (a.op=="add" || a.op=="interrupt") {
        check(count==0,"registration-collision");
        const auto exe=root/a.side/L"lab.exe";
        const auto src=root/banks[a.bank]/L"128.sodb", dst=root/banks[a.bank]/L"128.psdb";
        local(exe,false);
        if (a.op=="add") {
            local(src,false);
            local(dst,false);
        }
        auto d=app_description();
        api(reg->RegisterApplication(exe.c_str(),&d,IID_PPV_ARGS(&app)),"RegisterApplication");
        check(bool(app),"missing-application");
        if (a.op=="interrupt") {
            std::puts("K3 INTERRUPT after-application");
            return 37;
        }
        validate_app(app.Get(),root,a,client);
        check(app->GetComponentCount()==0,"unexpected-existing-component");
        if (!supported(app.Get(),a)) return 12;
        D3D_SHADER_CACHE_PSDB_PROPERTIES props{family,dst.c_str()};
        ComPtr<Component> comp;
        api(app->RegisterComponent(a.component,src.c_str(),1,&props,IID_PPV_ARGS(&comp)),"RegisterComponent");
        check(bool(comp),"missing-new-component");
        std::puts("K3 ADDED");
        return 0;
    }
    if (a.op=="remove" && count==0) {
        std::puts("K3 REMOVED count=0");
        return 0;
    }
    check(count==1,"application-count");
    api(reg->GetApplication(0,IID_PPV_ARGS(&app)),"GetApplication");
    check(bool(app),"missing-registered-application");
    validate_app(app.Get(),root,a,client);
    auto comp=validate_component(app.Get(),root,a);
    if (a.op=="verify") {
        if (!supported(app.Get(),a)) return 12;
        std::puts("K3 VERIFIED");
        return 0;
    }
    check(a.op=="remove","invalid-operation");
    if (comp) api(app->RemoveComponent(comp.Get()),"RemoveComponent");
    api(reg->RemoveApplication(app.Get()),"RemoveApplication");
    std::puts("K3 REMOVED count=1");
    return 0;
}
}

int main(int argc,char** argv) try {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    return run(parse(argc,argv));
} catch (const Failure& failure) {
    std::printf("K3 ERROR step=%s hr=0x%08lX\n",failure.step,static_cast<unsigned long>(failure.hr));
    return 14;
} catch (...) {
    std::puts("K3 ERROR step=unexpected");
    return 14;
}
