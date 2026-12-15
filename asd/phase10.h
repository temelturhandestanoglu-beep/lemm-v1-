// Ephemeral D3DSCR experiment, never linked into a product.
// The caller is a fresh hosted Windows job. Only random per-user namespaces,
// explicit scratch paths and their default components. Never use ClearAllState or a listener.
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
    void verify(ID3DShaderCacheApplication* app, bool explorer, const wchar_t* component=L"default") const {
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
        j_check(name && !wcscmp(name,component),"component name");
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
    auto explore = [&](const char* source,IUnknown* origin) {
        ComPtr<ID3DShaderCacheExplorer> explorer;
        auto hr=j_hr(source,factory->CreateExplorer(origin,IID_PPV_ARGS(&explorer)));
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
        std::printf("J LOOKUP via=%s own=%d identity=%d explorer=%d found=%d\n",source,int(present),
            int(identify),int(bool(explorer)),int(found));
    };
    explore("Device",dev.Get());
    // Select by the WARP device LUID, never a default physical adapter.
    const LUID luid=dev->GetAdapterLuid();
    ComPtr<IDXGIFactory4> dxgi;
    ComPtr<IDXGIAdapter1> adapter;
    j_require("CreateDXGIFactory2",CreateDXGIFactory2(0,IID_PPV_ARGS(&dxgi)));
    if (FAILED(j_hr("DXGIByLuid",dxgi->EnumAdapterByLuid(luid,IID_PPV_ARGS(&adapter)))))
        j_require("EnumWarpAdapter",dxgi->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    DXGI_ADAPTER_DESC1 info{};
    j_require("DXGI.GetDesc1",adapter->GetDesc1(&info));
    j_check((info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)!=0 && info.AdapterLuid.LowPart==luid.LowPart &&
            info.AdapterLuid.HighPart==luid.HighPart,"expected same software adapter");
    explore("DXGI",adapter.Get());
    ComPtr<IDXCoreAdapterFactory> core;
    ComPtr<IDXCoreAdapter> coreAdapter;
    j_require("DXCoreFactory",DXCoreCreateAdapterFactory(IID_PPV_ARGS(&core)));
    if (SUCCEEDED(j_hr("DXCoreByLuid",core->GetAdapterByLuid(luid,IID_PPV_ARGS(&coreAdapter)))) && coreAdapter)
        explore("DXCore",coreAdapter.Get());
    else std::puts("J SKIP no DXCore representation for WARP");
}

int j_test(std::string_view op) {
    wchar_t module[32768]{},temp[32768]{},ci[16]{};
    const DWORD n=GetModuleFileNameW(nullptr,module,32768);
    const DWORD t=GetEnvironmentVariableW(L"RUNNER_TEMP",temp,32768);
    j_check(n && n<32768 && t && t<32768 && GetEnvironmentVariableW(L"GITHUB_ACTIONS",ci,16)==4 &&
            !wcscmp(ci,L"true"),"hosted CI only");
    const fs::path self(module),root=self.parent_path().parent_path();
    const std::wstring space=root.filename().wstring();
    auto env_is=[](const wchar_t* key,const wchar_t* value) {
        wchar_t data[128]{};
        auto size=GetEnvironmentVariableW(key,data,128);
        return size && size<128 && !wcscmp(data,value);
    };
    j_check(env_is(L"RUNNER_ENVIRONMENT",L"github-hosted") &&
            env_is(L"GITHUB_REF",L"refs/heads/arastirma/asd"),"dedicated research job only");
    const bool separate=space.starts_with(L"ASDM");
    j_check(space.size()==36 && (space.starts_with(L"ASDJ") || separate) &&
            space.find_first_not_of(L"0123456789abcdef",4)==std::wstring::npos &&
            j_same(root.parent_path().c_str(),fs::path(temp)/L"asd"),"unexpected scratch directory");
    JFiles files(root), second(root);
    second.exe=root/L"B"/L"lab.exe";
    second.sodb=root/L"c-single.sodb";
    second.db[0]=root/L"c-single-RDNA4.psdb";
    second.db[1]=root/L"c-single-RDNA3.psdb";
    second.db[2]=root/L"c-single-RDNA2.psdb";
    const bool primary=j_same(self.c_str(),files.exe);
    if (separate) {
        j_check(j_same(self.c_str(),root/L"manager"/L"lab.exe"),"wrong manager");
        j_check(op=="empty" || op=="add" || op=="read" || op=="remove" || op=="interrupt" ||
                op=="named" || op=="check-named" || op=="reverse" || op=="check-reverse","manager operation");
        if (op=="reverse" || op=="check-reverse") files.exe=second.exe;
    } else {
        j_check(primary || ((op=="control" || op=="plain") && j_same(self.c_str(),root/L"B"/L"lab.exe")),"unexpected runner");
        j_check(op!="named" && op!="reverse" && op!="interrupt","unexpected manager action");
    }
    if (op=="runtime" || op=="unaware" || op=="control" || op=="plain") {
        j_runtime(files,self,op=="runtime" || op=="unaware",op=="runtime" || op=="control");
        return 0;
    }
    // Independent client is a separate control, never a workaround on a user's PC.
    const bool isolated=op.starts_with("other-");
    if (isolated) op.remove_prefix(6);
    const auto component=(op=="named" || op=="check-named") ? L"probe" : L"default";
    if (op!="empty") {
        const fs::path marker=root.parent_path()/(separate ? L"m-owned.txt" : L"j-owned.txt");
        std::ifstream input(marker,std::ios::binary);
        std::string claim;
        j_check(input && std::getline(input,claim) && input.eof() && claim==root.filename().string(),
                "missing ownership marker");
        j_check(!isolated || fs::is_regular_file(root/L"separate"),"missing second claim");
    }
    JClient client(isolated ? space+L"B" : space);
    const auto alternatePath=root/L"B"/L"alternate.exe";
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
    const bool variant=op.size()==4 && op.starts_with("put") && op[3]>='0' && op[3]<='7';
    if (op=="add" || variant || (separate && (op=="named" || op=="reverse" || op=="interrupt"))) {
        const bool alternate=variant;
        const int mask=variant ? op[3]-'0' : 0;
        if (mask&1) second.exe=alternatePath;
        j_check(count==UINT(alternate && !isolated),"registration collision");
        const JFiles& target=alternate ? second : files;
        auto app=c_desc();
        D3D_SHADER_CACHE_APPLICATION_DESC d{};
        d.pExeFilename=app.pExeFilename;
        d.pName=app.pName;
        if (mask&2) d.pExeFilename=L"alternate.exe";
        if (mask&4) d.pName=L"AlternateLab";
        std::printf("J REQUEST scope=%d mask=%d path=%ls exe=%ls name=%ls\n",int(isolated),mask,
            target.exe.c_str(),d.pExeFilename,d.pName);
        d.pEngineName=app.pEngineName;
        d.Version.Version=app.Version.Version;
        d.EngineVersion.Version=app.EngineVersion.Version;
        j_require("RegisterApplication",reg->RegisterApplication(target.exe.c_str(),&d,IID_PPV_ARGS(&a)));
        if (op=="interrupt") {
            std::puts("M INJECT registered-without-component");
            return 37;
        }
        std::printf("J TARGETS max=%u application=%u\n",reg->GetMaxPrecompileTargetCount(),
            a->GetPrecompileTargetCount(D3D_SHADER_CACHE_TARGET_FLAG_NONE));
        D3D_SHADER_CACHE_PSDB_PROPERTIES list[3]{};
        for(unsigned i=0;i<3;++i) list[i]={target.families[i],target.db[i].c_str()};
        ComPtr<ID3DShaderCacheComponent> comp;
        j_require("RegisterComponent",a->RegisterComponent(component,target.sodb.c_str(),3,list,IID_PPV_ARGS(&comp)));
        std::puts("J ADDED");
        return 0;
    }
    j_check(count<=2,"unexpected registration count");
    ComPtr<ID3DShaderCacheApplication> b;
    for (UINT i=0;i<count;++i) {
        ComPtr<ID3DShaderCacheApplication> item;
        j_require("GetApplication",reg->GetApplication(i,IID_PPV_ARGS(&item)));
        const wchar_t* owner=nullptr;
        j_require("GetInstallerName",item->GetInstallerName(&owner));
        j_check(owner && client.label==owner,"unexpected application owner");
        const wchar_t* path=nullptr;
        j_require("GetExePath",item->GetExePath(&path));
        std::printf("J LIST scope=%d path=%ls\n",int(isolated),path ? path : L"(null)");
        if (j_same(path,files.exe) && !a && !isolated) a=item;
        else if ((j_same(path,second.exe) || j_same(path,alternatePath)) && !b) b=item;
        else throw std::runtime_error("unknown or duplicate application");
    }
    if (op=="read" || (separate && (op=="check-named" || op=="check-reverse"))) {
        j_check(count==1 && (isolated ? bool(b) : bool(a)),"unexpected registered paths");
        if (isolated) second.verify(b.Get(),false);
        else files.verify(a.Get(),false,component);
        if (separate) {
            const auto flags=D3D_SHADER_CACHE_TARGET_FLAG_NONE;
            const UINT targets=a->GetPrecompileTargetCount(flags);
            j_check(targets<=256,"unexpected target count");
            std::printf("M TARGETS count=%u\n",targets);
            if (targets) {
                std::vector<D3D_SHADER_CACHE_COMPILER_PROPERTIES> props(targets);
                j_require("GetPrecompileTargets",a->GetPrecompileTargets(targets,props.data(),flags));
                for (auto& p:props) {
                    p.szAdapterFamily[127]=0;
                    std::printf("M TARGET family=%ls min=%llu max=%llu profile=%llu\n",p.szAdapterFamily,
                        p.MinimumABISupportVersion,p.MaximumABISupportVersion,p.ApplicationProfileVersion.Version);
                }
            }
        }
        return 0;
    }
    if (op=="scan") {
        // Classify what actually survived independently of the path or name
        // we expected. All six family/file combinations must be coherent.
        auto inspect_one=[&](ID3DShaderCacheApplication* item,const char* side) {
            if (!item) return;
            D3D_SHADER_CACHE_APPLICATION_DESC d{};
            const wchar_t* path=nullptr;
            j_require("GetDesc",item->GetDesc(&d));
            j_require("GetExePath",item->GetExePath(&path));
            j_check(item->GetComponentCount()==1,"expected exactly one component");
            ComPtr<ID3DShaderCacheComponent> c;
            j_require("GetComponent",item->GetComponent(0,IID_PPV_ARGS(&c)));
            const wchar_t* db=nullptr;
            j_require("GetStateObjectDatabasePath",c->GetStateObjectDatabasePath(&db));
            bool full=j_same(db,files.sodb);
            j_check((full || j_same(db,second.sodb)) && c->GetPrecompiledShaderDatabaseCount()==3,
                    "wrong component content");
            auto& stored=full ? files : second;
            for (UINT i=0;i<3;++i) {
                const wchar_t* one=nullptr;
                j_require("Lookup",c->GetPrecompiledCachePath(stored.families[i],&one));
                j_check(j_same(one,stored.db[i]),"mixed family paths");
            }
            j_check(path && d.pExeFilename && d.pName,"missing stored description");
            std::printf("J OBS side=%s payload=%s path=%ls exe=%ls name=%ls\n",side,full?"full":"single",
                path,d.pExeFilename,d.pName);
        };
        inspect_one(a.Get(),"A");
        inspect_one(b.Get(),"B");
        j_check(count>=1,"registration lost");
        std::printf("J SCAN count=%u a=%d b=%d\n",count,int(bool(a)),int(bool(b)));
        return 0;
    }
    j_check(op=="remove" || op=="remove-b","bad operation");
    auto remove_one=[&](ID3DShaderCacheApplication* owned) {
        if (!owned) return;
        if (owned->GetComponentCount()==1) {
            ComPtr<ID3DShaderCacheComponent> c;
            const wchar_t* name=nullptr;
            if (SUCCEEDED(owned->GetComponent(0,IID_PPV_ARGS(&c))) && c &&
                SUCCEEDED(c->GetComponentName(&name)) && name &&
                (!wcscmp(name,L"default") || (separate && !wcscmp(name,L"probe"))))
                j_hr("RemoveComponent",owned->RemoveComponent(c.Get()));
        }
        j_require("RemoveApplication",reg->RemoveApplication(owned));
        std::puts("J REMOVED");
    };
    if (op=="remove-b") j_check(a && b,"expected two entries");
    remove_one(b.Get());
    if (op=="remove") remove_one(a.Get());
    return 0;
}
