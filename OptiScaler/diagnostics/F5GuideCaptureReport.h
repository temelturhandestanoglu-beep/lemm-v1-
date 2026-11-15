#pragma once
#include <dlssnr/amd/F5GuideCapture.h>
#include "../../external/nlohmann/json.hpp"
#include <string>

namespace Lemmylevni::Diagnostics
{
inline std::string F5Hex(std::uint64_t value,unsigned digits=8)
{
    constexpr char hex[]="0123456789abcdef";
    std::string result(digits+2,'0');result[1]='x';
    for(unsigned i=0;i<digits;++i){result[digits+1-i]=hex[value&15];value>>=4;}
    return result;
}
inline nlohmann::ordered_json F5BitsValue(std::uint32_t bits)
{
    using Json=nlohmann::ordered_json;
    // The release uses fast floating-point math. Inspect the IEEE bits before
    // converting; do not let a compiler assume an observed NaN is impossible.
    const bool finite=(bits&0x7f800000u)!=0x7f800000u;
    return {{"fp32_bits",F5Hex(bits)},
        {"deger",finite?Json(AmdPresentExperimental::LegacyGuideSafety::CaptureFloat(bits)):Json(nullptr)}};
}
inline nlohmann::ordered_json F5CaptureJson(
    const AmdPresentExperimental::LegacyGuideSafety::FirstInvalidCapture& capture,bool sessionMatched)
{
    using Json=nlohmann::ordered_json;
    using namespace AmdPresentExperimental::LegacyGuideSafety;
    Json out={{"sema","Lemmylevni.F5IlkGecersizHedef.1"},{"kayit_var",ValidCapture(capture)},
        {"oyun_testi_oturumu_eslesiyor",sessionMatched&&ValidCapture(capture)},
        {"kapsam","Oturumda GPU tamamlanması doğrulanarak saklanan ilk hata karesindeki atomik kayıt kazananı. En küçük piksel koordinatı değildir. Geçmiş bir kayıttır; sonraki temiz kare veya kılavuz reseti bu kanıtı silmez."},
        {"bit_kapsami","Texture yüklemesinden sonra FP32'ye çözümlenmiş değerlerin bitleri. Kaynak FP16 NaN yükünün ham baytları değildir. Aday yeniden hesaplanmıştır; üreticinin depolama öncesi sonucu ölçülmemiştir."}};
    if(!ValidCapture(capture))return out;
    const auto& c=capture.originalCounters;
    const auto& h=capture.gpu.header;
    const auto vector=[](const std::uint32_t* values,unsigned count){Json result=Json::array();
        for(unsigned i=0;i<count;++i)result.push_back(F5BitsValue(values[i]));return result;};
    out["oturum_donemi"]=capture.sessionEpoch;
    out["kare"]={{"kaynak",F5Hex(capture.frame.source.identity,16)},{"kaynak_nesli",capture.frame.source.generation},
        {"kilavuz_donemi",capture.frame.epoch},{"gonderim_serisi",capture.frame.serial},
        {"genislik",capture.frame.width},{"yukseklik",capture.frame.height},{"yakalama_tick_ms",capture.capturedTick}};
    out["tamamlanma"]={{"fence",F5Hex(capture.fence,16)},{"gonderilen",capture.submittedValue},{"tamamlanan",capture.completedValue}};
    out["kaynak_kimlikleri"]={{"uretilmis_hedef",F5Hex(capture.producerMotion,16)},
        {"gercek_uretim_girdisi",F5Hex(capture.guideInput,16)},{"ham_akis",F5Hex(capture.rawMotion,16)},
        {"tam_derinlik",F5Hex(capture.fullDepth,16)},{"proxy_derinlik",F5Hex(capture.proxyDepth,16)},
        {"ret_maskesi",F5Hex(capture.trustMask,16)}};
    out["sayaclar"]={{"piksel",c.pixels},{"ozgun_gecersiz",c.invalid},{"ozgun_gecersiz_hedef",c.invalidTargetMotion},
        {"gecersiz_ham_akis",c.invalidRawMotion},{"gecersiz_guven",c.invalidConfidence},{"gecersiz_maske",c.invalidMask},
        {"onarilan",capture.recovery.repairedOnly},{"kalan_gecersiz",c.invalid-capture.recovery.repairedOnly},
        {"basarisiz_onarim",capture.recovery.failedRepair},{"reddedilen",c.rejected},{"guvenilmez",c.unreliable}};
    out["piksel"]={h[PixelX],h[PixelY]};out["neden_bitleri"]=h[ReasonMask];out["mod_bitleri"]=h[ModeFlags];
    out["onarim_bitleri"]=h[RepairFlags];out["onarildi"]=bool(h[RepairFlags]&RepairSuccess);
    out["yuzey_derinligi_kullanildi"]=bool(h[ModeFlags]&SurfaceApplied);
    out["ozgun_hedef"]=vector(&h[OriginalX],4);
    out["yeniden_hesaplanan_aday"]=vector(&h[CandidateXBits],2);
    out["tam_derinlik"]=F5BitsValue(h[FullDepthBits]);out["donusturulen_derinlik"]=F5BitsValue(h[ConvertedHereBits]);
    out["eslenen_ham_hareket"]=vector(&h[MappedRawMotionXBits],2);
    const auto mappedCoordinate=[](std::uint32_t pixel,std::uint32_t flow,std::uint32_t full){
        const auto coordinate=std::uint64_t(pixel)*flow/full;
        return std::uint32_t(coordinate<flow?coordinate:flow-1);
    };
    out["eslenen_ham_koordinat"]={mappedCoordinate(h[PixelX],h[ExpectedFlowW],h[ExpectedFullW]),
        mappedCoordinate(h[PixelY],h[ExpectedFlowH],h[ExpectedFullH])};
    out["eslenen_maske"]=F5BitsValue(h[MappedMaskBits]);
    out["boyutlar"]={{"beklenen_tam",{h[ExpectedFullW],h[ExpectedFullH]}},
        {"beklenen_akis",{h[ExpectedFlowW],h[ExpectedFlowH]}},{"gozlenen_hedef",{h[ObservedSourceW],h[ObservedSourceH]}},
        {"gozlenen_girdi",{h[ObservedInputW],h[ObservedInputH]}},{"gozlenen_ham",{h[ObservedRawW],h[ObservedRawH]}},
        {"gozlenen_tam_derinlik",{h[ObservedDepthW],h[ObservedDepthH]}},{"gozlenen_proxy",{h[ObservedProxyW],h[ObservedProxyH]}}};
    out["dort_ornek"]=Json::array();
    for(const auto& donor:capture.gpu.donors)
        out["dort_ornek"].push_back({{"koordinat",{donor.x,donor.y}},
            {"gercek_girdi",vector(donor.guideInputBits,4)},{"ham_akis",vector(donor.rawFlowBits,4)},
            {"proxy_derinlik",F5BitsValue(donor.proxyDepthBits)},{"bilinear_agirlik",F5BitsValue(donor.bilinearWeightBits)},
            {"ret_maskesi",F5BitsValue(donor.maskBits)}});
    out["ham_baslik_sozcukleri"]=Json::array();
    for(const auto word:h)out["ham_baslik_sozcukleri"].push_back(F5Hex(word));
    return out;
}
inline std::string F5CaptureText(const AmdPresentExperimental::LegacyGuideSafety::FirstInvalidCapture& capture,bool sessionMatched)
{
    using namespace AmdPresentExperimental::LegacyGuideSafety;
    if(!ValidCapture(capture))return "İlk geçersiz F5 hedefi: Saklanmış doğrulanmış örnek yok. Hatanın hiç oluşmadığı sonucu çıkarılamaz.\n";
    const auto& h=capture.gpu.header;
    return "İlk geçersiz F5 hedefi saklandı: kaynak karesi "+std::to_string(capture.frame.serial)+
        ", piksel ("+std::to_string(h[PixelX])+", "+std::to_string(h[PixelY])+
        "), neden bitleri "+F5Hex(h[ReasonMask])+", onarım "+((h[RepairFlags]&RepairSuccess)?"başarılı":"başarısız")+
        ". "+(sessionMatched?"Bu oyun testinin tanılama oturumuna ait.":"Bu oyun testiyle oturum eşleşmesi doğrulanmadı.")+
        " Özgün hareket, dört girdi ve derinlikler Rapor.json içindeki f5_ilk_gecersiz_hedef alanında.\n";
}
}
