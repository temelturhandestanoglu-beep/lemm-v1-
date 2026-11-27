#pragma once
#include "MochizukiSettingsMigration.h"
#include "LemmylevniSettingsStore.h"

namespace mochi::settings110 {
// The transform runs after acquiring the same file lock as ordinary Lemmylevni edits. It sees the latest
// document; no read-before-lock window can overwrite a simultaneous slider/native UI/file edit.
template<class Transform>
inline bool Transaction(lemmy::store::Ops& ops,Transform&& transform,std::string& error,
                        std::string* committed=nullptr,bool* changed=nullptr)
{
    if(changed)*changed=false;
    if(!ops.Lock()){error="Ayar dosyası kilitlenemedi; önceki dosya korunuyor.";return false;}
    struct Unlock{lemmy::store::Ops& ops;~Unlock(){ops.Unlock();}} unlock{ops};
    std::string original;bool missing=false;
    if(!ops.Read(original,missing)){error="Ayar dosyası okunamadı; önceki dosya korunuyor.";return false;}
    if(!Validate(original,error))return false;
    const auto updated=transform(original,error);
    if(!updated)return false;
    if(!Validate(*updated,error))return false;
    if(!missing&&*updated==original){if(committed)*committed=original;error.clear();return true;}
    if(!ops.Stage(*updated)||!ops.Publish()){
        ops.Discard();error="Ayarlar atomik olarak kaydedilemedi; önceki dosya korunuyor.";return false;
    }
    if(changed)*changed=true;
    if(committed)*committed=*updated;
    error.clear();return true;
}
inline bool MigrateFile(lemmy::store::Ops& ops,const std::string& host,std::string& error,
                        std::string* committed=nullptr,bool* changed=nullptr)
{
    return Transaction(ops,[&](const std::string& original,std::string& reason)->std::optional<std::string>{
        auto result=Migrate(original,host);if(!result.ok){reason=result.error;return {};}
        return std::move(result.text);
    },error,committed,changed);
}
inline bool SaveEdit(lemmy::store::Ops& ops,const std::string& expected,const std::string& edited,
                     std::string& error,std::string* committed=nullptr,bool* changed=nullptr)
{
    const auto normalized=RetireLegacyModels(edited);
    if(!ValidateEdit(expected,normalized,error))return false;
    return Transaction(ops,[&](const std::string& original,std::string& reason)->std::optional<std::string>{
        if(original!=expected){reason="Dosya başka bir denetim tarafından değişti. Yeniden oku düğmesiyle güncel ayarları alın.";return {};}
        return normalized;
    },error,committed,changed);
}
} // namespace mochi::settings110
