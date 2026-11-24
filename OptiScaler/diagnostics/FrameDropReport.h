#pragma once
#include <telemetry/FrameDropTrace.h>
#include "GameTestReport.h"
#include "../../external/nlohmann/json.hpp"

namespace Lemmylevni::Diagnostics
{
inline const char* DropTriggerText(Telemetry::FrameDrop::Trigger trigger)
{
    using T=Telemetry::FrameDrop::Trigger;
    switch(trigger){case T::SourceRateDrop:return "Host kare giriş hızında düşüş";
    case T::SdkRateDrop:return "SDK sunum oranında düşüş";
    case T::BridgeFailure:return "Köprü/sunum hatası";default:return "Olay yok";}
}
inline nlohmann::ordered_json FrameDropJson(const Telemetry::FrameDrop::Snapshot& sample)
{
    using Json=nlohmann::ordered_json;
    using namespace Telemetry::FrameDrop;
    const auto value=[](double number)->Json{
        return Telemetry::TimingFinite(number)&&number>=0?Json(number):Json(nullptr);};
    const auto frame=[&](const Frame& f)->Json{
        return {{"zaman_ms",value(f.atMs)},{"kaynak",f.source},{"nesil",f.generation},{"girdi_sirasi",f.sequence},
            {"fg_karesi",f.providerFrame},{"saglayici",f.provider==Provider::ANR?"ANR":f.provider==Provider::XeFG?"XeFG":f.provider==Provider::Daniel?"Daniel DLSS MFG":"Bilinmiyor"},
            {"daniel_degerlendirme_basarili",f.danielEvalKnown?Json(f.danielEvalSucceeded):Json(nullptr)},
            {"daniel_istenen_interpolasyon",f.danielRequestedInterpolations>=0?Json(f.danielRequestedInterpolations):Json(nullptr)},
            {"daniel_uretilen_kare",f.danielGenerated>=0?Json(f.danielGenerated):Json(nullptr)},
            {"daniel_sunulan_kare",f.danielPresented>=0?Json(f.danielPresented):Json(nullptr)},
            {"xefg_istenen_interpolasyon",f.xeRequestedInterpolations>=1&&f.xeRequestedInterpolations<=5?Json(f.xeRequestedInterpolations):Json(nullptr)},
            {"xefg_kabul_edilen_interpolasyon",f.xeAcceptedInterpolations>=1&&f.xeAcceptedInterpolations<=5?Json(f.xeAcceptedInterpolations):Json(nullptr)},
            {"xefg_dinamik_mod_istendi",f.xeDynamicKnown?Json(f.xeDynamicRequested):Json(nullptr)},
            {"xefg_ayar_kapsami","Mevcut CPU istek/kabul sayıları; kesin uygulanmış grup çarpanı veya üretilen kare değildir."},
            {"nr_istendi",f.nrRequested},{"fg_istendi",f.fgRequested},{"f5_istendi",f.f5},{"gercek_derinlik",f.realDepth},
            {"kilavuz_var",f.guideValid},{"gecmis_reset",f.historyReset},{"kalite_uyarisi",f.qualityWarning},
            {"kilavuz_asamasi",Telemetry::GuideStageName(f.guideStage)},
            {"hareket_hazir",f.preparedMotion},{"derinlik_hazir",f.preparedDepth},{"kilavuz_gonderim_serisi",f.guideSubmitSerial},
            {"kilavuz_neden_kodu",f.guideReason>=0?Json(f.guideReason):Json(nullptr)},
            {"kilavuz_yasi_kare",f.guideReason>=0?Json(f.guideAge):Json(nullptr)},
            {"f5_onarim_sayaclari",RecoveryKnown(f)?Json{
                {"ornek_serisi",f.guideSampleSerial},{"kilavuz_donemi",f.guideEpoch},
                {"olculen_piksel",f.guideCounterPixels},{"ozgun_gecersiz",f.guideInvalidPixels},
                {"ozgun_gecersiz_hedef",f.guideTargetInvalidPixels},{"onarilan",f.guideRepairedPixels},
                {"kalan_gecersiz",f.guideInvalidPixels-f.guideRepairedPixels},
                {"basarisiz_onarim",f.guideRepairFailedPixels}}:Json(nullptr)},
            {"gorunur_present_kabul",f.visibleAccepted},{"present_sonucu",f.presentResult},
            {"gorunur_present_sonucu",f.visibleResultKnown?Json(f.visibleResult):Json(nullptr)},
            {"hata_asamasi_kodu",static_cast<unsigned>(f.failure)},
            {"sdk_fps",value(f.sdkFps)},{"sdk_gozlem_zamani_ms",value(f.sdkObservedAt)},
            {"sdk_kuyruk_kare",f.sdkQueued>=0&&f.sdkQueued<=6?Json(f.sdkQueued):Json(nullptr)},
            {"sdk_sonucu",f.sdkResultKnown?Json(f.sdkResult):Json(nullptr)},
            {"cpu_ms",{{"host_present",value(f.cpuTotalMs)},{"allocator_bekleme",value(f.allocatorWaitMs)},
                {"paylasilan_kaynak_bekleme",value(f.sourceWaitMs)},{"kopya_kaydi",value(f.copyRecordMs)},
                {"kilavuz",value(f.guideCpuMs)},{"nr_kaydi",value(f.nrCpuMs)},{"nr_bekleme",value(f.nrWaitMs)},
                {"gorunur_present",value(f.visiblePresentMs)}}}};
    };
    Json out={{"sema","Lemmylevni.FpsDusus.1"},{"acik",sample.enabled},{"guncel",!sample.stale},
        {"ornek_kapasitesi",Capacity},{"mesgulken_atlanan_ornek",sample.missed},
        {"host_giris_fps",value(sample.sourceFps)},{"sdk_orani_fps",value(sample.sdkFps)},
        {"son_kareler",Json::array()},{"olay",nullptr},
        {"kapsam","DX11/DX12 host girişleri ve mevcut sağlayıcı gözlemleri. CPU süreleri GPU süresi değildir. ANR/Daniel SDK hız gözlemi ve XeFG kuyruk sayacı fiziksel ekran ölçümü değildir. Tetikler kök neden teşhisi değildir."},
        {"hata_asamalari",{"Yok","Kurulum","Paylaşılan tampon","DX11 kopya","Queue bekleme","DX12 kopya",
            "Sunum kuyruğu bekleme","Kılavuz askısı","Görünür Present","Cihaz kaybı","Diğer"}}};
    out["oyun_testi"]=GameTestJson(sample.session);
    for(std::size_t i=0;i<std::min(sample.count,Capacity);++i)out["son_kareler"].push_back(frame(sample.frames[i]));
    if(sample.event.triggered)
    {
        const auto& e=sample.event;
        Json entry={{"kimlik",e.id},{"tetik",DropTriggerText(e.reason)},{"zaman_ms",value(e.atMs)},
            {"sonraki_kareler_tamam",e.postCount==PostFrames},{"toplama_kapandi",e.complete},{"toplanan_sonraki_kare",e.postCount},{"referans_host_fps",value(e.referenceSourceFps)},
            {"referans_sdk_fps",value(e.referenceSdkFps)},{"kareler",Json::array()}};
        for(std::size_t i=0;i<std::min(e.count,Capacity);++i)entry["kareler"].push_back(frame(e.frames[i]));
        out["olay"]=std::move(entry);
    }
    return out;
}
}
