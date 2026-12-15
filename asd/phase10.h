// Ephemeral D3DSCR experiment, never linked into a product.
// The caller is a fresh hosted Windows job. Only one random per-user namespace,
// one app path and one default component. Never use ClearAllState or a listener.
struct JClient final : ID3DShaderCacheInstallerClient {
    std::wstring label;
    explicit JClient(std::wstring n) : label(std::move(n)) {}
    HRESULT STDMETHODCALLTYPE GetInstallerName(SIZE_T* count, wchar_t* dst) override {
        if (!count) return E_POINTER;
        const SIZE_T length = label.size()+1;
        const bool tooShort = dst && *count < length;
        *count = length;
        if (tooShort) return HRESULT_FROM_WIN32(ERROR_INSUFFICIENT_BUFFER);
        if (dst) std::memcpy(dst,label.c_str(),length*sizeof(wchar_t));
        return S_OK;
    }
    D3D_SHADER_CACHE_APP_REGISTRATION_SCOPE STDMETHODCALLTYPE GetInstallerScope() override {
        return D3D_SHADER_CACHE_APP_REGISTRATION_SCOPE_USER;
    }
    HRESULT STDMETHODCALLTYPE HandleDriverUpdate(ID3DShaderCacheInstaller*) override { return E_NOTIMPL; }
};

void j_check(bool pass, const char* label) {
    if (!pass) throw std::runtime_error(label);
}
HRESULT j_hr(const char* op,HRESULT hr) {
    std::printf("J API %s hr=0x%08lX\n",op,static_cast<unsigned long>(hr));
    return hr;
}
void j_require(const char* op,HRESULT hr) {
    j_check(j_hr(op,hr)==S_OK,op);
}
bool j_same(const wchar_t* a,const fs::path& b) {
    return a && !_wcsicmp(a,b.c_str());
}

struct JFiles {
    fs::path exe, sodb, db[3];
    const wchar_t* families[3]={L"AMD_NAVI48:gfx1201",L"AMD_NAVI31:gfx1100",L"AMD_NAVI21:gfx1030"};
    explicit JFiles(const fs::path& root) : exe(root/L"A"/L"lab.exe"),sodb(root/L"c-full.sodb"),
        db{root/L"c-full-RDNA4.psdb",root/L"c-full-RDNA3.psdb",root/L"c-full-RDNA2.psdb"} {}
    void verify(ID3DShaderCacheApplication* app, bool explorer) const {
        const wchar_t *path=nullptr, *name=nullptr;
        j_require("GetExePath",app->GetExePath(&path));
        j_check(j_same(path,exe),"foreign executable");
        D3D_SHADER_CACHE_APPLICATION_DESC d{};
        j_require("GetDesc",app->GetDesc(&d));
        auto expected=c_desc();
        bool desc=d.pExeFilename && !wcscmp(d.pExeFilename,expected.pExeFilename) &&
            d.pName && !wcscmp(d.pName,expected.pName) &&
            d.pEngineName && !wcscmp(d.pEngineName,expected.pEngineName) &&
            d.Version.Version==expected.Version.Version && d.EngineVersion.Version==expected.EngineVersion.Version;
        const UINT n=app->GetComponentCount();
        std::printf("J APP explorer=%d path=%ls identity=%d components=%u\n",int(explorer),path,int(desc),n);
        j_check(desc,"identity changed");
        if (explorer && n==0) return; // A device-specific view can filter nonmatching files.
        j_check(n==1,"expected one default component");
        ComPtr<ID3DShaderCacheComponent> comp;
        j_require("GetComponent",app->GetComponent(0,IID_PPV_ARGS(&comp)));
        j_require("GetComponentName",comp->GetComponentName(&name));
        j_check(name && !wcscmp(name,L"default"),"component name");
        path=nullptr;
        j_require("GetStateObjectDatabasePath",comp->GetStateObjectDatabasePath(&path));
        j_check(j_same(path,sodb),"SODB path");
        const UINT files=comp->GetPrecompiledShaderDatabaseCount();
        std::printf("J COMPONENT explorer=%d name=%ls sodb=%ls count=%u\n",int(explorer),name,path,files);
        j_check(files<=3 && (explorer || files==3),"PSDB count");
        if (!files) return;
        D3D_SHADER_CACHE_PSDB_PROPERTIES all[3]{};
        j_require("GetPrecompiledShaderDatabases",comp->GetPrecompiledShaderDatabases(files,all));
        unsigned mask=0;
        for (UINT i=0;i<files;++i) {
            auto& prop=all[i];
            j_check(prop.pAdapterFamily && prop.pPsdbPath,"null property");
            UINT k=0;
            while (k<3 && wcscmp(families[k],prop.pAdapterFamily)) ++k;
            j_check(k<3 && !(mask & (1u<<k)) && j_same(prop.pPsdbPath,db[k]),"PSDB family or path mismatch");
            mask|=1u<<k;
            const wchar_t* one=nullptr;
            j_require("GetPrecompiledCachePath",comp->GetPrecompiledCachePath(families[k],&one));
            j_check(j_same(one,db[k]),"single PSDB lookup");
            std::printf("J FILE family=%ls path=%ls\n",families[k],one);
        }
        const wchar_t* absent=nullptr;
        auto miss=j_hr("GetPrecompiledCachePath(unknown)",comp->GetPrecompiledCachePath(L"ASD_UNKNOWN",&absent));
        j_check(FAILED(miss) || !absent || !*absent,"unknown family resolved");
        std::printf("J VERIFIED explorer=%d mask=%u\n",int(explorer),mask);
    }
};

// This runs without an installer object in the process. Read out both the
// public Explorer view and the independent device flag. Neither proves a hit.
void j_runtime(const JFiles& files,const fs::path& self,bool present,bool identify) {
    // In the uncooperative control the first Direct3D call is ordinary device
    // creation. No app identity or D3DSCR interface is acquired beforehand.
    ComPtr<ID3D12ApplicationIdentity> id;
    auto app=c_desc();
    if (identify) {
        j_require("Identity",D3D12GetInterface(CLSID_D3D12ApplicationIdentity,IID_PPV_ARGS(&id)));
        j_require("SetIdentity",id->SetApplicationIdentity(&app,c_id));
    }
    auto dev=warp();
    ComPtr<ID3D12DeviceStatistics> stats;
    j_require("DeviceStatistics",dev.As(&stats));
    D3D12_STATE_OBJECT_STATISTICS before{},after{};
    j_check(kit_probe::snapshot(stats.Get(),"before",before),"statistics before");
    kit_submit(dev.Get());
    j_check(kit_probe::snapshot(stats.Get(),"after",after),"statistics after");
    const auto& a=before.PipelineStateObjectStatistics;
    const auto& b=after.PipelineStateObjectStatistics;
    j_check(b.NumCreated>=a.NumCreated && b.NumCreated-a.NumCreated==128 &&
            b.NumCacheUnknown>=a.NumCacheUnknown,"unexpected PSO delta");
    std::printf("J WARP identity=%d delta=%u unknown=%u default_before=%d default_after=%d\n",
        int(identify),b.NumCreated-a.NumCreated,b.NumCacheUnknown-a.NumCacheUnknown,
        int(before.DefaultPSDBRegistered),int(after.DefaultPSDBRegistered));
    j_check(!before.DefaultPSDBRegistered && !after.DefaultPSDBRegistered,"unexpected WARP default");
    // Observe the registration only after the device statistics are final.
    ComPtr<ID3DShaderCacheInstallerFactory> factory;
    j_require("D3D12GetInterface(InstallerFactory)",D3D12GetInterface(CLSID_D3DShaderCacheInstallerFactory,
              IID_PPV_ARGS(&factory)));
    ComPtr<ID3DShaderCacheExplorer> explorer;
    const auto hr=j_hr("CreateExplorer",factory->CreateExplorer(dev.Get(),IID_PPV_ARGS(&explorer)));
    bool found=false;
    if (SUCCEEDED(hr) && explorer) {
        ComPtr<ID3DShaderCacheApplication> result;
        const auto r=j_hr("GetApplicationFromExePath",explorer->GetApplicationFromExePath(
            self.c_str(),IID_PPV_ARGS(&result)));
        found=SUCCEEDED(r) && result.Get();
        if (found) {
            j_check(present,"unexpected lookup outside registered path/time");
            files.verify(result.Get(),true);
        }
    }
    std::printf("J LOOKUP own=%d identity=%d explorer=%d found=%d\n",int(present),int(identify),
        int(bool(explorer)),int(found));
}

int j_test(std::string_view op) {
    wchar_t module[32768]{},temp[32768]{},ci[16]{};
    const DWORD n=GetModuleFileNameW(nullptr,module,32768);
    const DWORD t=GetEnvironmentVariableW(L"RUNNER_TEMP",temp,32768);
    j_check(n && n<32768 && t && t<32768 && GetEnvironmentVariableW(L"GITHUB_ACTIONS",ci,16)==4 &&
            !wcscmp(ci,L"true"),"hosted CI only");
    const fs::path self(module),root=self.parent_path().parent_path();
    const std::wstring space=root.filename().wstring();
    j_check(space.size()==36 && space.starts_with(L"ASDJ") &&
            space.find_first_not_of(L"0123456789abcdef",4)==std::wstring::npos &&
            j_same(root.parent_path().c_str(),fs::path(temp)/L"asd"),"unexpected scratch directory");
    JFiles files(root);
    const bool primary=j_same(self.c_str(),files.exe);
    j_check(primary || ((op=="control" || op=="plain") && j_same(self.c_str(),root/L"B"/L"lab.exe")),"unexpected runner");
    if (op=="runtime" || op=="unaware" || op=="control" || op=="plain") {
        j_runtime(files,self,op=="runtime" || op=="unaware",op=="runtime" || op=="control");
        return 0;
    }
    JClient client(space);
    ComPtr<ID3DShaderCacheInstallerFactory> factory;
    j_require("D3D12GetInterface(InstallerFactory)",D3D12GetInterface(CLSID_D3DShaderCacheInstallerFactory,
              IID_PPV_ARGS(&factory)));
    ComPtr<ID3DShaderCacheInstaller> reg;
    j_require("CreateInstaller",factory->CreateInstaller(&client,IID_PPV_ARGS(&reg)));
    UINT count=reg->GetApplicationCount();
    std::printf("J NAMESPACE scope=user action=%s apps=%u\n",op.data(),count);
    if (op=="empty") {
        j_check(count==0,"unexpected application count");
        return 0;
    }
    ComPtr<ID3DShaderCacheApplication> a;
    if (op=="add") {
        j_check(count==0,"registration collision");
        auto app=c_desc();
        D3D_SHADER_CACHE_APPLICATION_DESC d{};
        d.pExeFilename=app.pExeFilename;
        d.pName=app.pName;
        d.pEngineName=app.pEngineName;
        d.Version.Version=app.Version.Version;
        d.EngineVersion.Version=app.EngineVersion.Version;
        j_require("RegisterApplication",reg->RegisterApplication(files.exe.c_str(),&d,IID_PPV_ARGS(&a)));
        std::printf("J TARGETS max=%u application=%u\n",reg->GetMaxPrecompileTargetCount(),
            a->GetPrecompileTargetCount(D3D_SHADER_CACHE_TARGET_FLAG_NONE));
        D3D_SHADER_CACHE_PSDB_PROPERTIES list[3]{};
        for(unsigned i=0;i<3;++i) list[i]={files.families[i],files.db[i].c_str()};
        ComPtr<ID3DShaderCacheComponent> comp;
        j_require("RegisterComponent",a->RegisterComponent(L"default",files.sodb.c_str(),3,list,IID_PPV_ARGS(&comp)));
        std::puts("J ADDED");
        return 0;
    }
    if (op=="remove" && !count) return 0;
    j_check(count==1,"expected own single application");
    j_require("GetApplication",reg->GetApplication(0,IID_PPV_ARGS(&a)));
    const wchar_t* path=nullptr;
    j_require("GetExePath",a->GetExePath(&path));
    j_check(j_same(path,files.exe),"refuse foreign application");
    if (op=="read") {
        files.verify(a.Get(),false);
        return 0;
    }
    j_check(op=="remove","bad operation");
    if (a->GetComponentCount()==1) {
        ComPtr<ID3DShaderCacheComponent> c;
        const wchar_t* name=nullptr;
        if (SUCCEEDED(a->GetComponent(0,IID_PPV_ARGS(&c))) && c &&
            SUCCEEDED(c->GetComponentName(&name)) && name && !wcscmp(name,L"default"))
            j_hr("RemoveComponent",a->RemoveComponent(c.Get()));
    }
    j_require("RemoveApplication",reg->RemoveApplication(a.Get()));
    std::puts("J REMOVED");
    return 0;
}
