#pragma once
#include "fixture.h"

namespace pgp {
// Record only descriptors from the same lab input. Never register a PSDB or
// use live COM pointers in a database. No global cache or machine state.
struct Capture {
    ComPtr<ID3D12StateObjectDatabase> db;
    D3D12_GLOBAL_SERIALIZED_ROOT_SIGNATURE serialized{};
    D3D12_EXISTING_COLLECTION_BY_KEY_DESC existing{"shared",6,0,nullptr};
    UINT count=0;
    bool hasCollection=false;

    Capture(const Buffer& signature,const wchar_t* file) {
        const auto path=std::filesystem::absolute(file);
        require(!std::filesystem::exists(path),"refuse to overwrite");
        ComPtr<ID3D12StateObjectDatabaseFactory> factory;
        check(D3D12GetInterface(CLSID_D3D12StateObjectFactory,IID_PPV_ARGS(&factory)),
              "database factory");
        check(factory->CreateStateObjectDatabaseFromFile(path.c_str(),D3D12_STATE_OBJECT_DATABASE_FLAG_NONE,
              IID_PPV_ARGS(&db)),"database open");
        D3D12_APPLICATION_DESC app{};
        app.pExeFilename=L"lab.exe";
        app.pName=L"LemmylevniASD";
        app.pEngineName=L"Lab";
        app.Version.Version=app.EngineVersion.Version=1ull<<48;
        check(db->SetApplicationDesc(&app),"application");
        serialized.Desc={signature.data(),signature.size()};
    }
    void save(const D3D12_STATE_OBJECT_DESC& desc) {
        const bool shared=desc.Type==D3D12_STATE_OBJECT_TYPE_COLLECTION;
        require(!shared || (!count && !hasCollection),"collection order");
        const std::string name=shared?"shared":"variant"+std::to_string(count);
        check(db->StoreStateObjectDesc(name.data(),UINT(name.size()),1,&desc,nullptr,0),
              shared?"store shared programs":"store variant");
        UINT version=0;
        check(db->FindObjectVersion(name.data(),UINT(name.size()),&version),"stored version");
        require(version==1,"version");
        if (shared) hasCollection=true;
        else ++count;
    }
};
} // namespace pgp
