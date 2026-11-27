#include <cassert>
#include <iostream>
#include <string>
#if __has_include("../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h")
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiEmbeddedIni.h"
using namespace mochi::settings110;
static std::string value(const std::string& text,const char* section,const char* key)
{ auto found=Read(text,section,key);assert(found);return *found; }
struct FileOps:lemmy::store::Ops {
    std::string text,staged;bool locked=false,failStage=false,failPublish=false;unsigned writes=0;
    bool Lock()override{locked=true;return true;}
    void Unlock()override{locked=false;}
    bool Read(std::string& out,bool& missing)override{assert(locked);out=text;missing=false;return true;}
    bool Stage(const std::string& next)override{assert(locked);staged=next;return !failStage;}
    bool Publish()override{assert(locked);if(failPublish)return false;text=staged;staged.clear();++writes;return true;}
    void Discard()override{staged.clear();}
};
int main()
{
    const std::string native="\xEF\xBB\xBF; user comment\r\n[Other]\r\nDaniel=unchanged\n[Network]\r\nModel=optimized ; model note\r\nFast Passes=1\r\nFast Method=3\r\nFast Strength=5.5\r\nFast Edit Strength=1.25\r\nReset Warm-up=0\r\nUnknownFutureKey=retain\r\n";
    const std::string host="[DlssNr]\nMochizukiRenoPasses=7\nMochizukiRenoUnlockPasses=true\nMochizukiRenoResolutionScale=0.625\nMochizukiRenoSdrBlackRestore=0\nMochizukiRenoDisplayPedestal=2\nMochizukiPreprocessExposure=1\n";
    const auto migrated=Migrate(native,host);
    assert(migrated.ok && migrated.changed);
    assert(value(migrated.text,"Network","Model")=="CC_SILVER_AARDWOLD_OPTIMIZED");
    assert(value(migrated.text,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers")=="0");
    assert(value(migrated.text,"RenoDX","NRSdrBlackRestore")=="3");
    assert(value(migrated.text,"RenoDX","NRDisplayPedestal")=="2");
    assert(value(migrated.text,"RenoDX","NRDetailStability")=="0");
    assert(value(migrated.text,"RenoDX","NRFastMethod")=="4");
    assert(value(migrated.text,"RenoDX","NRFastEditStrength")=="1.25");
    assert(value(migrated.text,"RenoDX","NRPasses")=="7");
    assert(value(migrated.text,"RenoDX","NRResolutionScale")=="0.625");
    assert(value(migrated.text,"Network","Reset Warm-up")=="0");
    assert(value(migrated.text,"Preprocess","Exposure")=="auto");
    assert(value(migrated.text,"RenoDX","NRScreenshotKey").empty());
    assert(value(migrated.text,"RenoDX","NRNoiseEveryFrame")=="1");
    assert(value(migrated.text,"Lemmylevni","LegacyMotionNoise")=="1");
    assert(value(migrated.text,"Lemmylevni","LegacyHostTemporal")=="1");
    assert(migrated.text.find("; model note")!=std::string::npos);
    assert(migrated.text.find("UnknownFutureKey=retain\r\n")!=std::string::npos);
    assert(migrated.text.find("[Other]\r\nDaniel=unchanged\n")!=std::string::npos);
    assert(migrated.text.compare(0,3,"\xEF\xBB\xBF")==0);
    const auto again=Migrate(migrated.text,"[DlssNr]\nMochizukiRenoPasses=1\n");
    assert(again.ok && !again.changed && again.text==migrated.text);

    const auto extrap=Migrate("[Network]\nModel=CC_SMALL_FP8\nFast Passes=1\nFast Method=0\nFast Strength=3\n","");
    assert(extrap.ok && value(extrap.text,"RenoDX","NRFastMethod")=="1");
    assert(value(extrap.text,"RenoDX","NRFastExtrapolationPasses")=="3");
    const auto interleaved=Migrate("[Network]\nFast Method=3\nInterleaved Passes=5\nInterleaved Preset=2\n","");
    assert(value(interleaved.text,"RenoDX","NRFastMethod")=="0");
    assert(value(interleaved.text,"RenoDX","NRFastInterleavedPasses")=="5");
    assert(value(interleaved.text,"RenoDX","NRFastInterleavedPreset")=="2");

    const auto neural=Migrate("[Network]\nModel=CC_SMALL_FP8_EXPERIMENTAL\nFast Passes=1\nFast Method=4\nFast Strength=1\nFast Saved Strength=6.5\nFast Detail Strength=.4\n","");
    assert(value(neural.text,"Network","Model")=="CC_SMALL_FP8_EXPERIMENTAL");
    assert(value(neural.text,"Network","Fast Saved Strength")=="6.5");
    assert(value(neural.text,"Lemmylevni","CompatibilityModel")=="experimental");
    assert(value(neural.text,"Lemmylevni","CompatibilityFast")=="neural detail");
    assert(Route(neural.text).compatibilityModel=="experimental");
    const auto int4=Migrate("[Network]\nModel=CC_SILVER_AARDWOLD\n", "[DlssNr]\nMochizukiInt4=true\n");
    assert(value(int4.text,"Lemmylevni","CompatibilityModel")=="legacy_int4");
    assert(value(int4.text,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers")=="0");

    const auto duplicates=Migrate("[Network]\nModel=optimized\nOptimized=1\nOptimized=0\nResetWarmup=5\nReset Warm-up=0\n[Network]\nModel=old\n", "[DlssNr]\nMochizukiRenoSdrBlackRestore=nan\nMochizukiRenoPasses=7garbage\n");
    assert(value(duplicates.text,"Network","Model")=="CC_SILVER_AARDWOLD");
    assert(value(duplicates.text,"Network","Reset Warm-up")=="0");
    assert(value(duplicates.text,"RenoDX","NRSdrBlackRestore")=="3");
    assert(value(duplicates.text,"RenoDX","NRPasses")=="1");
    assert(Migrate(duplicates.text,"").text==duplicates.text);
    assert(!Migrate(std::string("[Network]\nBad=\0bad",19),"").ok);
    assert(!Migrate("[Network\nModel=old\n","").ok);
    assert(!Migrate("[Lemmylevni]\nSettingsSchema=999\n","").ok);

    const auto nativeReuse=Put(migrated.text,"RenoDX","NRFrameReuse","1");
    const auto blocked=Route(nativeReuse);
    assert(blocked.requiresNative && blocked.blocked && !blocked.reasons.empty());
    const auto enabled=Route(Put(nativeReuse,"Lemmylevni","Adapter","native"));
    assert(enabled.requiresNative && !enabled.blocked);
    const auto experimentalBlocked=Route(Put(neural.text,"Lemmylevni","Adapter","native"));
    assert(experimentalBlocked.blocked);
    assert(!Route(migrated.text).requiresNative);
    const auto nativeExtrap=Put(extrap.text,"Lemmylevni","Adapter","native");
    assert(Route(nativeExtrap).blocked); // custom fitted Fast values are not upstream Fast
    assert(!Route(Put(nativeExtrap,"Network","Fast Match Passes","0")).blocked);
    for(const auto* key:{"Halo Guard","Glow Guard","Reset Warm-up"}){
        const auto requested=Put(Put(migrated.text,"Lemmylevni","Adapter","native"),"Network",key,"1");
        assert(Route(requested).blocked);
        assert(!Route(DisableCompatibilityExtensionsForNative(requested)).blocked);
    }
    const auto explicitOfficial=DisableCompatibilityExtensionsForNative(nativeExtrap);
    assert(!Route(explicitOfficial).blocked);
    assert(value(explicitOfficial,"RenoDX","NRFastMethod")=="1");
    assert(value(explicitOfficial,"RenoDX","NRFastExtrapolationPasses")=="3");
    assert(value(explicitOfficial,"Network","Model")=="CC_SMALL_FP8");
    assert(DisableCompatibilityExtensionsForNative(explicitOfficial)==explicitOfficial);
    assert(Route(DisableCompatibilityExtensionsForNative(Put(neural.text,"Lemmylevni","Adapter","native"))).blocked);
    assert(lemmy::Parse(lemmy::document::Lines(Put(int4.text,"Network","Model","CC_SMALL_FP8"))).networkChoice==MOCHIZUKI_NR_NETWORK_SMALL);

    assert(Route(Put(migrated.text,"Layer3","Network","CC_SMALL_FP8_OPTIMIZED")).requiresNative);
    std::string error;
    assert(!ValidateEdit(migrated.text,Put(migrated.text,"RenoDX","NRScreenshotKey","F5"),error));
    assert(!ValidateEdit(migrated.text,Put(migrated.text,"RenoDX","NRIntensity",".25"),error));
    assert(ValidateEdit(migrated.text,Put(migrated.text,"Network","UnknownFutureKey","retain2"),error));
    const auto explicitNative=Put(migrated.text,"Lemmylevni","Adapter","native");
    assert(ValidateEdit(migrated.text,Put(explicitNative,"RenoDX","NRScreenshotKey","F8"),error));
    assert(!ValidateEdit(explicitNative,Put(explicitNative,"RenoDX","NRScreenshotKey","F5"),error));
    assert(!ValidateEdit(migrated.text,Put(migrated.text,"Preprocess","Enabled","1"),error));
    // Exercise the production transaction. A stale editor, failed staging or failed rename must not publish.
    FileOps file;file.text=native;bool changed=false;
    assert(MigrateFile(file,host,error,nullptr,&changed)&&changed&&file.writes==1&&!file.locked);
    assert(MigrateFile(file,host,error,nullptr,&changed)&&!changed&&file.writes==1);
    const auto seen=file.text;const auto edit=Put(Put(seen,"Lemmylevni","Adapter","native"),"Inspect","Compare","2");
    file.text=Put(file.text,"Network","UnknownFutureKey","external write");
    const auto concurrent=file.text;
    assert(!SaveEdit(file,seen,edit,error)&&file.text==concurrent&&file.writes==1&&!file.locked);
    for(int failure=0;failure<2;++failure){
        file.failStage=failure==0;file.failPublish=failure==1;
        assert(!SaveEdit(file,concurrent,Put(Put(concurrent,"Lemmylevni","Adapter","native"),"Inspect","Compare","2"),error));
        assert(file.text==concurrent&&file.writes==1&&file.staged.empty()&&!file.locked);
    }
    file.failPublish=false;
    assert(SaveEdit(file,concurrent,Put(Put(concurrent,"Lemmylevni","Adapter","native"),"Inspect","Compare","2"),error,nullptr,&changed));
    assert(changed&&file.writes==2&&value(file.text,"Network","UnknownFutureKey")=="external write");
    // The compatibility consumer sees explicit semantic identities, never upstream numeric network2.
    auto consumer=lemmy::Parse(lemmy::document::Lines(migrated.text));
    assert(consumer.networkChoice==MOCHIZUKI_NR_NETWORK_SILVER_OPTIMIZED&&consumer.optimizedLayers==0&&consumer.warmup==0);
    assert(consumer.preHistory&&!consumer.seedFixed);
    const auto spatial=Migrate("[Network]\nModel=old\n","[DlssNr]\nMochizukiTemporal=0\nMochizukiNoiseEveryFrame=0\n");
    assert(value(spatial.text,"RenoDX","NRPreHistory")=="0");
    consumer=lemmy::Parse(lemmy::document::Lines(spatial.text));
    assert(consumer.preHistory&&!consumer.seedFixed); // live host flags still govern motion admission/no-motion noise
    consumer=lemmy::Parse(lemmy::document::Lines(Put(Put(spatial.text,"Lemmylevni","Adapter","native"),"RenoDX","NRNoiseEveryFrame","0")));
    assert(!consumer.preHistory&&consumer.seedFixed); // an explicit 0.1.0 setting really freezes all seeds
    consumer=lemmy::Parse(lemmy::document::Lines(neural.text));
    assert(consumer.networkChoice==MOCHIZUKI_NR_NETWORK_EXPERIMENTAL&&consumer.fast.passes==6.5f);
    consumer=lemmy::Parse(lemmy::document::Lines("[Network]\nModel=CC_SMALL_FP8_OPTIMIZED\nHistory Precision=32\nStyle Grade Acceleration=0\n[CC_SMALL_FP8_OPTIMIZED]\nLayers=3\n[RenoDX]\nNRPreHistory=0\nNRNoiseEveryFrame=0\n"));
    assert(consumer.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED&&consumer.optimizedLayers==3);
    assert(!consumer.historyF16&&!consumer.styleGradeAcceleration&&!consumer.preHistory&&consumer.seedFixed);
    auto custom=DlssNr::LemmylevniControls::ReadOptions(neural.text);
    const auto oldCustom=custom;custom.model=2;custom.optimizedWanted=true;custom.fast.method=nr::lemmy_fast::kExtrapolation;
    const auto customChanged=DlssNr::LemmylevniControls::CompatibilityDocument(neural.text,custom,&oldCustom);
    assert(customChanged&&value(*customChanged,"Network","Model")=="CC_SILVER_AARDWOLD_OPTIMIZED");
    assert(value(*customChanged,"Lemmylevni","CompatibilityModel").empty());
    assert(value(*customChanged,"Lemmylevni","CompatibilityFast").empty());
    assert(value(*customChanged,"RenoDX","NRFastMethod")=="1");
    assert(value(*customChanged,"RenoDX","NRFastExtrapolationPasses")=="6.5");
    assert(value(*customChanged,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers")=="0");
    EditJournal journal;
    const std::string journalSource="; retain\r\n[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=native\r\n[RenoDX]\r\nNRIntensity=1 ; inline\nNRIntensity=1 # duplicate\r\n[Future]\nValue=unchanged\n[Layer2] ; layer note\r\nNetwork=CC_SMALL_FP8";
    journal.Reset(journalSource);journal.Set("RenoDX","NRIntensity","0.75");
    journal.Rename("Layer2","Layer4");
    const auto journalText=journal.Edited();
    assert(value(journalText,"RenoDX","NRIntensity")=="0.75");
    assert(journalText.find("; inline\n")!=std::string::npos&&journalText.find("# duplicate\r\n")!=std::string::npos);
    assert(journalText.find("[Future]\nValue=unchanged\n")!=std::string::npos);
    assert(journalText.find("[Layer4] ; layer note\r\nNetwork=CC_SMALL_FP8")!=std::string::npos);
    FileOps nativeUi;nativeUi.text=journalSource;
    assert(SaveEdit(nativeUi,journal.Original(),journalText,error)&&nativeUi.text==journalText);
    journal.Reset(journalText);journal.Remove("Layer4");
    assert(journal.Edited().find("[Layer4]")==std::string::npos);
    nativeUi.text=Put(nativeUi.text,"Future","NewKey","external");const auto changedExternally=nativeUi.text;
    assert(!SaveEdit(nativeUi,journal.Original(),journal.Edited(),error)&&nativeUi.text==changedExternally);
    std::cout<<"Mochi 1.1 semantic migration, idempotence, preservation and route restrictions passed\n";
}
#else
int main(){std::cerr<<"FAIL: no semantic 0.1.0 migration exists\n";return 1;}
#endif
