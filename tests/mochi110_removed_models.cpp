#include <cassert>
#include <iostream>
#include <string>
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniModelChoice.h"
#include "../OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h"

using namespace mochi::settings110;
namespace {
unsigned failures=0,checks=0;
void expect(bool value,const char* message)
{
    ++checks;
    if(!value){++failures;std::cerr<<"FAIL: "<<message<<'\n';}
}
std::string get(const std::string& text,const char* section,const char* key)
{return Read(text,section,key).value_or("");}
struct FileOps:lemmy::store::Ops {
    std::string text,staged;bool locked=false,failStage=false,failPublish=false;unsigned writes=0;
    bool Lock()override{locked=true;return true;}
    void Unlock()override{locked=false;}
    bool Read(std::string& out,bool& missing)override{assert(locked);out=text;missing=false;return true;}
    bool Stage(const std::string& next)override{assert(locked);staged=next;return !failStage;}
    bool Publish()override{assert(locked);if(failPublish)return false;text=staged;staged.clear();++writes;return true;}
    void Discard()override{staged.clear();}
};
}
int main()
{
    const std::string suffix="[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=compatibility\r\nCompatibilityModel=experimental\r\n[Other]\r\nDaniel=untouched\n";
    const std::string experimental="\xEF\xBB\xBF; retain\r\n[Network]\r\nModel=CC_SMALL_FP8_EXPERIMENTAL ; selected\r\nFast Method=neural detail\r\nFast Saved Strength=6.5\r\nFast Detail Strength=.4\r\n"+suffix;
    const auto small=Migrate(experimental,"");
    expect(small.ok&&small.changed,"schema110 Experimental is migrated");
    expect(get(small.text,"Network","Model")=="CC_SMALL_FP8","Experimental uses official Small FP8");
    expect(get(small.text,"Lemmylevni","CompatibilityModel").empty(),"obsolete Experimental route marker is cleared");
    expect(small.text.find("; selected\r\n")!=std::string::npos&&small.text.compare(0,3,"\xEF\xBB\xBF")==0,
           "migration preserves BOM, model comment and line endings");
    expect(small.text.find("[Other]\r\nDaniel=untouched\n")!=std::string::npos&&
           get(small.text,"Network","Fast Saved Strength")=="6.5"&&get(small.text,"Network","Fast Detail Strength")==".4",
           "migration preserves unrelated engines and custom Fast settings");
    const auto repeated=Migrate(small.text,"[DlssNr]\nMochizukiInt4=true\n");
    expect(repeated.ok&&!repeated.changed&&repeated.text==small.text,"stale host INT4 flag cannot re-enable a removed model");

    const std::string oldInt4="[Network]\nModel=CC_SILVER_AARDWOLD\nOptimized=1\n[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers=3\n[Lemmylevni]\nSettingsSchema=110\nAdapter=compatibility\nCompatibilityModel=legacy_int4\n";
    const auto silver=Migrate(oldInt4,"[DlssNr]\nMochizukiInt4=true\n");
    expect(silver.ok&&silver.changed&&get(silver.text,"Network","Model")=="CC_SILVER_AARDWOLD","legacy INT4 is migrated to official Silver");
    expect(get(silver.text,"Lemmylevni","CompatibilityModel").empty()&&get(silver.text,"Network","Optimized")=="0",
           "legacy INT4 cannot retain an active legacy or optimized override");
    expect(get(silver.text,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers")=="3","inactive official optimized level remains stored");
    expect(Migrate(silver.text,"[DlssNr]\nMochizukiInt4=true\n").text==silver.text,"legacy INT4 migration is idempotent");

    const std::pair<const char*,uint32_t> official[]={{"CC_SMALL_FP8",2},{"CC_SILVER_AARDWOLD",1},
        {"CC_SMALL_FP8_OPTIMIZED",3},{"CC_SILVER_AARDWOLD_OPTIMIZED",4}};
    for(const auto& [model,choice]:official)
        for(const char* adapter:{"native","compatibility"})for(unsigned layers=0;layers!=4;++layers){
            const std::string text=std::string("[Network]\nModel=")+model+"\n[CC_SMALL_FP8_OPTIMIZED]\nLayers="+std::to_string(layers)+
                "\n[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers="+std::to_string(layers)+"\n[Lemmylevni]\nSettingsSchema=110\nAdapter="+adapter+"\n";
            const auto kept=Migrate(text,"[DlssNr]\nMochizukiInt4=true\nMochizukiOriginalModel=true\n");
            expect(kept.ok&&!kept.changed&&kept.text==text,"valid official model and every optimized level remain byte-identical");
            const auto consumed=lemmy::Parse(lemmy::document::Lines(kept.text));
            expect(consumed.officialModelExplicit&&consumed.networkChoice==choice&&consumed.optimizedLayers==layers,
                   "native and compatibility parsers preserve explicit official model and layers");
            if(choice==3||choice==4){
                auto options=DlssNr::LemmylevniControls::ReadOptions(text);
                const auto full=DlssNr::LemmylevniControls::CompatibilityDocument(text,options,nullptr);
                expect(full&&get(*full,"Network","Model")==model&&get(*full,model,"Layers")==std::to_string(layers),
                       "full settings publication preserves official optimized model and explicit level");
                options.optimizedLayers=UINT32_MAX; // Schema1 profile carries no native layer field.
                const auto inherited=DlssNr::LemmylevniControls::CompatibilityDocument(text,options,nullptr);
                expect(inherited&&get(*inherited,model,"Layers")==std::to_string(layers),
                       "partial profile publication preserves the existing official optimized level");
            }
        }
    for(bool optimized:{false,true})for(bool original:{false,true})for(bool int4:{false,true}){
        const std::string omitted="[Network]\nOptimized="+std::string(optimized?"1":"0")+
            "\n[CC_SILVER_AARDWOLD_OPTIMIZED]\nLayers=3\n[Lemmylevni]\nSettingsSchema=110\nAdapter=compatibility\n";
        const auto before=lemmy::Parse(lemmy::document::Lines(omitted));
        expect(!before.officialModelExplicit&&before.networkChoice==(optimized?4u:1u)&&before.optimizedLayers==3,
               "missing Model key keeps implicit Silver preference without claiming an explicit official choice");
        const auto migrated=Migrate(omitted,"[DlssNr]\nMochizukiOriginalModel="+std::string(original?"1":"0")+
            "\nMochizukiInt4="+std::string(int4?"1":"0")+"\n");
        const auto after=lemmy::Parse(lemmy::document::Lines(migrated.text));
        expect(migrated.ok&&after.officialModelExplicit==int4&&after.networkChoice==(int4||!optimized?1u:4u)&&after.optimizedLayers==3,
               "omitted Model migration preserves level and implicit preference; only selected retired INT4 becomes explicit Silver");
    }
    const auto legacyHost=Migrate("[Network]\nModel=CC_SMALL_FP8\n","[DlssNr]\nMochizukiInt4=true\n");
    expect(get(legacyHost.text,"Network","Model")=="CC_SILVER_AARDWOLD","schema-absent host INT4 selection migrates before its old default Small");
    const std::string layered="[Network]\nModel=CC_SMALL_FP8\n[Lemmylevni]\nSettingsSchema=110\nAdapter=native\n[Layer1]\nNetwork=experimental\nNetwork=CC_SMALL_FP8_OPTIMIZED\n[Layer2]\nNetwork=CC_SMALL_FP8_EXPERIMENTAL\n[Layer3]\nNetwork=LEGACY_INT4\n";
    const auto normalizedLayers=Migrate(layered,"");
    expect(get(normalizedLayers.text,"Layer1","Network")=="CC_SMALL_FP8_OPTIMIZED"&&
           get(normalizedLayers.text,"Layer2","Network")=="CC_SMALL_FP8"&&
           get(normalizedLayers.text,"Layer3","Network")=="CC_SILVER_AARDWOLD",
           "layer migration preserves the last official model and normalizes only retired effective selections");
    expect(Migrate(normalizedLayers.text,"").text==normalizedLayers.text,"layer migration is idempotent");
    for(unsigned choice=0;choice!=5;++choice)expect(MochizukiNrCanonicalNetwork010(choice)==choice,"official ABI network values stay fixed");
    expect(MochizukiNrCanonicalNetwork010(5)==2&&MochizukiNrCanonicalNetwork010(6)==1&&
           MochizukiNrCanonicalNetwork010(255)==0,"retired ABI values map to base families and unknown values inherit");

    const auto raw=lemmy::Parse(lemmy::document::Lines("[Network]\nModel=experimental\n"));
    expect(raw.model==lemmy::kSmall&&raw.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL,
           "direct parser cannot select Experimental before disk migration");
    const auto parsedSilver=lemmy::Parse(lemmy::document::Lines(oldInt4));
    expect(parsedSilver.networkChoice==MOCHIZUKI_NR_NETWORK_SILVER,"direct parser cannot select legacy INT4 before disk migration");
    expect(DlssNr::LemmylevniControls::SelectedModel(1,false,false)==0,"removed stored menu index maps to Small");
    expect(DlssNr::LemmylevniControls::SelectedModel(0,false,true)==2,"removed host INT4 choice maps to Silver");
    lemmy::Settings cycle;cycle.model=lemmy::kSmall;cycle.oldAvailable=true;
    expect(cycle.Next(1)==lemmy::kOld,"model hotkey skips removed Experimental");
    cycle.model=lemmy::kOld;expect(cycle.Next(-1)==lemmy::kSmall,"reverse model hotkey skips removed Experimental");

    DlssNr::Appearance::Document profile;std::string error;
    expect(DlssNr::Appearance::Parse("[Profile]\nSchema=1\nName=old\n[Network]\nModel=CC_SMALL_FP8_EXPERIMENTAL\n[DlssNr]\nMochizukiInt4=false\n",profile,error),
           "old Experimental profile remains importable");
    expect(profile.network["Model"]=="CC_SMALL_FP8"&&!profile.host.contains("MochizukiInt4"),"imported Experimental profile is canonical and cannot re-export removed flag");
    expect(DlssNr::Appearance::Parse("[Profile]\nSchema=1\nName=old-int4\n[DlssNr]\nMochizukiInt4=true\n",profile,error),
           "old INT4 profile remains importable");
    expect(profile.network["Model"]=="CC_SILVER_AARDWOLD"&&!profile.host.contains("MochizukiInt4"),"imported INT4 profile selects official Silver");
    expect(DlssNr::Appearance::Parse("[Profile]\nSchema=1\nName=old-int4-default\n[Network]\nModel=CC_SMALL_FP8\n[DlssNr]\nMochizukiInt4=true\n",profile,error)&&
           profile.network["Model"]=="CC_SILVER_AARDWOLD","legacy profile INT4 flag has its original selection precedence before migration");
    const auto serialized=DlssNr::Appearance::Serialize(profile);
    expect(!serialized.empty()&&serialized.find("MochizukiInt4")==std::string::npos&&serialized.find("EXPERIMENTAL")==std::string::npos,
           "migrated profile never serializes a removed selection");

    for(unsigned fail=0;fail!=3;++fail){
        FileOps file;file.text=experimental;file.failStage=fail==0;file.failPublish=fail==1;bool changed=false;
        const bool ok=MigrateFile(file,"",error,nullptr,&changed);
        expect(ok==(fail==2),"legacy migration uses the actual atomic publication result");
        if(fail<2)expect(file.text==experimental&&file.writes==0&&file.staged.empty()&&!file.locked,
                         "failed legacy migration leaves the original document intact");
        else{
            expect(changed&&file.writes==1&&get(file.text,"Network","Model")=="CC_SMALL_FP8","successful legacy migration publishes once");
            expect(MigrateFile(file,"",error,nullptr,&changed)&&!changed&&file.writes==1,"second migration performs no write");
        }
    }
    FileOps edited;edited.text=small.text;
    expect(SaveEdit(edited,small.text,Put(small.text,"Network","Model","experimental"),error)&&
           get(edited.text,"Network","Model")=="CC_SMALL_FP8","raw settings edits cannot republish a retired model");
    std::cout<<(failures?"FAIL ":"PASS ")<<checks<<" removed-model migration, profile, hotkey and publication checks; failures="<<failures<<'\n';
    return failures?1:0;
}
