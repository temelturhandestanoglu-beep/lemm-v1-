#pragma once
#include <telemetry/FrameDropTrace.h>
#include "../../external/nlohmann/json.hpp"
#include <string>

// Pure CPU evidence policy. Session totals are not reconstructed from the tail.
namespace Lemmylevni::Diagnostics
{
inline nlohmann::ordered_json GameTestJson(const Telemetry::FrameDrop::Session& s)
{
    using Json=nlohmann::ordered_json;
    using namespace Telemetry::FrameDrop;
    const auto value=[](double n)->Json{return Telemetry::TimingFinite(n)&&n>=0?Json(n):Json(nullptr);};
    const bool finished=s.state==SessionState::Finished;
    const double duration=s.startedAt>=0&&s.stoppedAt>=s.startedAt?s.stoppedAt-s.startedAt:-1;
    std::uint64_t failures=0;for(std::size_t i=1;i<s.failures.size();++i)failures+=s.failures[i];
    const bool issue=failures||s.danielEvalError||s.invalidMotion||s.sourceDropTriggers||s.sdkDropTriggers;
    const bool observedEvent=issue||s.xeZero||s.xeSingle||s.resetKnownGuide;
    const bool stable=!s.epochChanges && s.fgMask!=3 && s.f5Mask!=3 && s.nrMask!=3;
    const bool complete=!s.clockErrors&&!s.lockMisses&&!s.sequenceGaps&&!s.interruptions&&!s.staleAtFinish&&!s.xeConditionUnknown;
    const bool fgCovered=s.recordedFrames&&s.fgRequested==s.recordedFrames&&s.acceptedPresentFrames==s.recordedFrames&&
        ((s.providerMask==4&&s.xeMultiple>0&&!s.xeUnknown&&s.xeMultiple+s.xeSingle+s.xeZero==s.recordedFrames)||
         (s.providerMask==2&&s.anrObservations>0&&!s.anrUnknown));
    const bool f5Covered=s.recordedFrames&&s.f5Requested==s.recordedFrames&&s.guideKnown==s.recordedFrames&&
        s.guideReasons[12]==s.recordedFrames;
    const bool clean=finished&&duration>=60000&&s.sourceElapsedMs>=60000&&s.recordedFrames>=300&&stable&&complete&&fgCovered&&f5Covered&&!observedEvent;
    Json limits=Json::array();
    if(!finished)limits.push_back(s.state==SessionState::Interrupted?"Kayıt kapatıldığı için test yarıda kesildi.":s.state==SessionState::Running?"Test henüz bitirilmedi.":"Oyun testi başlatılmadı.");
    if(duration<60000)limits.push_back("En az 60 saniyelik tamamlanmış test süresi yok.");
    if(s.sourceElapsedMs<60000)limits.push_back("Kesintiler ve koşul sınırları dışındaki kapsanan kaynak aralığı 60 saniyeden kısa.");
    if(s.recordedFrames<300)limits.push_back("300 tamamlanmış Present kaydından az örnek var.");
    if(!stable)limits.push_back("Kaynak, sağlayıcı veya FG/F5/NR koşulları değişti; tek sabit koşul testi değildir.");
    if(!complete)limits.push_back("Güncellik, saat, kesinti veya eksik kayıt nedeniyle kapsam tamamlanmadı.");
    if(s.xeConditionUnknown)limits.push_back("XeFG istenen/kabul edilen interpolasyon sayısı veya dinamik mod isteği bilinmeyen kayıt var; sabit koşul doğrulanamadı.");
    if(!fgCovered)limits.push_back("FG istek ve geçerli SDK gözlem kapsamı eksik veya kapalı.");
    if(s.providerMask==4&&!s.xeMultiple)limits.push_back("Gözlenen gruplarda çoklu kuyruk bildirimi yok; ara kare üretimi: Bilmiyorum.");
    if(!f5Covered)limits.push_back("F5 istek ve Ready gözlem kapsamı eksik veya kapalı; varsayılan false ölçüm değildir.");
    if(s.providerMask&8)limits.push_back("Daniel DLSS MFG değerlendirme başarısı CPU teslim bilgisidir; üretilen ve sunulan kareler açık sayaç kanıtı olmadan bilinmez.");
    if(s.providerMask&2)limits.push_back("ANR SDK hız çıktısı kesin ara kare üretimi veya tam çarpan kanıtı değildir; bağımsız oturum boyu üretim kanıtı yok.");
    return {{"sema","Lemmylevni.OyunTesti.1"},{"kimlik",s.id},
        {"durum",finished?"Bitti":s.state==SessionState::Running?"Sürüyor":s.state==SessionState::Interrupted?"Yarıda kesildi":"Başlatılmadı"},
        {"baslangic_ms",value(s.startedAt)},{"bitis_ms",value(s.stoppedAt)},{"sure_ms",value(duration)},
        {"ilk_giris_ms",value(s.firstEntryAt)},{"son_giris_ms",value(s.lastEntryAt)},{"son_kayit_tamamlama_ms",value(s.lastReceiptAt)},
        {"temiz_ornek",clean},{"gozlenen_sorun",issue},{"gozlenen_olay",bool(observedEvent)},
        {"sonuc",issue?"İzlenen kayıtlarda aşağıdaki olaylar gözlendi.":observedEvent?"Gözlenen olay: SDK sıfır/tek kuyruk veya reset isteği kaydedildi. Kesin neden: Bilmiyorum.":clean?"Bu test aralığında izlenen hata belirtileri görülmedi":"Bilmiyorum. Karar için veri eksik."},
        {"toplamlar",{{"kaydedilen_kare",s.recordedFrames},{"kabul_edilen_present",s.acceptedPresentFrames},
            {"gorunur_sonuc_bilinen",s.visibleKnown},{"hata_asamalari",s.failures},{"kopru_hatasi",failures},
            {"saglayici_maskesi",s.providerMask},{"fg_istek_maskesi",s.fgMask},{"f5_istek_maskesi",s.f5Mask},{"nr_istek_maskesi",s.nrMask},
            {"xefg_kosul_bilinen",s.xeConditionKnown},{"xefg_kosul_bilinmeyen",s.xeConditionUnknown},
            {"xefg_istenen_interpolasyon_maskesi",s.xeRequestedMask},{"xefg_kabul_edilen_interpolasyon_maskesi",s.xeAcceptedMask},
            {"xefg_dinamik_istek_maskesi",s.xeDynamicMask},{"fg_istendi",s.fgRequested},{"f5_istendi",s.f5Requested},{"kosul_degisimi",s.epochChanges},
            {"kesinti",s.interruptions},{"kaydi_tutulmayan_kaynak_girisi",s.sequenceGaps},
            {"saat_hatasi",s.clockErrors},{"mesgulken_atlanan_ornek_ust_siniri",s.lockMisses},{"bitiste_eski",s.staleAtFinish},
            {"kilavuz_bilinen",s.guideKnown},{"kilavuz_bilinmeyen",s.guideUnknown},{"kilavuz_nedenleri",s.guideReasons},
            {"invalid_motion",s.invalidMotion},{"reset_istegi_bilinen_kilavuz",s.resetKnownGuide},
            {"invalid_motion_ve_reset_ayni_kare",s.invalidMotionAndReset},
            {"xefg_sifir",s.xeZero},{"xefg_tek",s.xeSingle},{"xefg_coklu",s.xeMultiple},{"xefg_bilinmeyen",s.xeUnknown},
            {"xefg_kuyruk_toplami",s.xeQueuedTotal},{"sdk_sonuc_bilinen",s.sdkResults},{"sdk_hata",s.sdkErrors},{"sdk_uyari",s.sdkWarnings},
            {"daniel_benzersiz_hiz_gozlemi",s.danielObservations},{"daniel_gecersiz_veya_eksik",s.danielUnknown},
            {"daniel_sdk_min_fps",value(s.danielMinFps)},{"daniel_sdk_max_fps",value(s.danielMaxFps)},
            {"daniel_sdk_son_fps",value(s.danielLatestFps)},{"daniel_son_gozlem_ms",value(s.danielObservedAt)},
            {"daniel_istendi",s.danielRequested},{"daniel_degerlendirme_basarili",s.danielEvalSuccess},
            {"daniel_degerlendirme_hata",s.danielEvalError},{"daniel_degerlendirme_bilinmeyen",s.danielEvalUnknown},
            {"daniel_uretim_gozlemi",s.danielGeneratedKnown},{"daniel_uretilen_kare",s.danielGeneratedKnown?Json(s.danielGenerated):Json(nullptr)},
            {"daniel_sunum_gozlemi",s.danielPresentedKnown},{"daniel_sunulan_kare",s.danielPresentedKnown?Json(s.danielPresented):Json(nullptr)},
            {"anr_benzersiz_hiz_gozlemi",s.anrObservations},{"anr_gecersiz_veya_eksik",s.anrUnknown},
            {"anr_sdk_min_fps",value(s.anrMinFps)},{"anr_sdk_max_fps",value(s.anrMaxFps)},{"anr_sdk_son_fps",value(s.anrLatestFps)},
            {"anr_son_gozlem_ms",value(s.anrObservedAt)},
            {"kaynak_kapsanan_aralik",s.sourceIntervals},{"kaynak_aralik_girdi_farki",s.sourceDelta},
            {"kaynak_kapsanan_sure_ms",value(s.sourceElapsedMs)},
            {"kaynak_aralik_fps",value(Telemetry::FrameDrop::WeightedRate(s.sourceDelta,s.sourceElapsedMs))},
            {"kaynak_dusus_tetigi",s.sourceDropTriggers},{"sdk_dusus_tetigi",s.sdkDropTriggers}}},
        {"f5_onarimi",{
            {"olcum_var",s.guideRecoveryObservations>0},{"sayac_gozlemi",s.guideRecoveryObservations},
            {"sayac_bilinmeyen",s.guideRecoveryUnknown},{"ozgun_gecersiz_piksel_gozlemi",s.guideOriginalInvalidPixels},
            {"ozgun_gecersiz_hedef_gozlemi",s.guideTargetInvalidPixels},{"onarilan_piksel_gozlemi",s.guideRepairedPixels},
            {"kalan_gecersiz_piksel_gozlemi",s.guideUnrepairedPixels},{"basarisiz_onarim_gozlemi",s.guideRepairFailedPixels},
            {"tam_onarilan_kare_gozlemi",s.guideFullyRepairedFrames},{"tam_onarim_ve_reset",s.guideFullyRepairedAndReset},
            {"sonuc",!s.guideRecoveryObservations?"Bilmiyorum.":s.guideUnrepairedPixels?"Onarılamayan geçersiz hareket gözlendi.":
                s.guideRepairedPixels?"Ölçülen geçersiz piksellerin tamamı onarıldı. FG sonucu ayrıca değerlendirilir.":
                "Sayaç örneklerinde geçersiz hareket görülmedi."},
            {"kapsam","Fence ile tamamlandığı doğrulanmış sayaçların Present sırasında gözlemleri; bir kare gecikmeli aynı örnek tekrar gözlenebilir. Piksel toplamları benzersiz çıktı piksel sayısı değildir. Onarım, özgün InvalidMotion kaydını veya eksik ölçümü silmez."}}},
        {"kapsam_eksikleri",limits},{"os_son_iki_saniye",nullptr},
        {"kapsam","Başlat–Bitir aralığında başlayıp bitişten önce kayda ulaşmış DX11/DX12 köprü Present çağrıları. Tam oturum toplamları son 512 kare ve olaydan ayrıdır. Uçuşta kalan bitişler beklenmez. Kaynak aralık hızı kesinti ve koşul sınırlarını birleştirmez."}};
}
inline std::string GameTestText(const nlohmann::ordered_json& result)
{
    if(!result.is_object())return "Bilmiyorum. Karar için veri eksik.\n";
    const auto& t=result.at("toplamlar");
    auto n=[&](const char* key){return std::to_string(t.at(key).get<std::uint64_t>());};
    std::string out="Lemmylevni oyun testi sonucu\n\n"+result.at("sonuc").get<std::string>()+"\n";
    out+="Durum: "+result.at("durum").get<std::string>()+"; süre (ms): "+result.at("sure_ms").dump()+"; kayıt: "+n("kaydedilen_kare")+" Present.\n";
    out+="Köprü hatası: "+n("kopru_hatasi");
    constexpr const char* stages[]={"Yok","Kurulum","Paylaşılan tampon","DX11 kopya","Queue bekleme","DX12 kopya","Sunum bekleme","Kılavuz askısı","Görünür Present","Cihaz kaybı","Diğer"};
    for(std::size_t i=1;i<11;++i)if(t.at("hata_asamalari")[i].get<std::uint64_t>())
        out+="; "+std::string(stages[i])+" "+t.at("hata_asamalari")[i].dump();
    out+=". Kesin neden: Bilmiyorum.\n";
    if(t.at("f5_istendi").get<std::uint64_t>())
        out+="F5: bilinen "+n("kilavuz_bilinen")+", Ready "+t.at("kilavuz_nedenleri")[12].dump()+", bilinmeyen "+n("kilavuz_bilinmeyen")+"; InvalidMotion "+n("invalid_motion")+", aynı karede reset isteği "+n("invalid_motion_ve_reset_ayni_kare")+", toplam bilinen reset isteği "+n("reset_istegi_bilinen_kilavuz")+". Birliktelik nedensellik veya GPU reset tamamlanması kanıtı değildir.\n";
    else out+="F5: Bu testte seçilmedi; hareket denetimi hakkında Bilmiyorum.\n";
    if(result.contains("f5_onarimi"))
    {
        const auto& repair=result.at("f5_onarimi");
        out+="F5 onarımı: "+repair.at("sonuc").get<std::string>()+"\n";
        if(repair.at("olcum_var").get<bool>())
            out+="Sayaç gözlemleri: özgün geçersiz "+repair.at("ozgun_gecersiz_piksel_gozlemi").dump()+
                ", onarılan "+repair.at("onarilan_piksel_gozlemi").dump()+", kalan geçersiz "+
                repair.at("kalan_gecersiz_piksel_gozlemi").dump()+". Tam onarım ve FG reset isteği birlikte "+
                repair.at("tam_onarim_ve_reset").dump()+" kare gözleminde var. "+repair.at("kapsam").get<std::string>()+"\n";
    }
    const auto providers=t.at("saglayici_maskesi").get<unsigned>();
    if(providers&4)
    {
        out+="XeFG SDK kuyruk grupları: sıfır "+n("xefg_sifir")+", tek "+n("xefg_tek")+", çoklu "+n("xefg_coklu")+", bilinmeyen "+n("xefg_bilinmeyen")+". Çoklu kuyruk bildirimi bağımsız görüntülenme kanıtı değildir.\n";
        out+="XeFG SDK sonuçları: bilinen "+n("sdk_sonuc_bilinen")+", hata "+n("sdk_hata")+", uyarı "+n("sdk_uyari")+".\n";
    }
    else out+="XeFG: Bu testte seçilmedi.\n";
    if(providers&2)
        out+="ANR ara kare üretimi: Bilmiyorum. Benzersiz SDK hız gözlemi "+n("anr_benzersiz_hiz_gozlemi")+"; SDK FPS aralığı "+t.at("anr_sdk_min_fps").dump()+" – "+t.at("anr_sdk_max_fps").dump()+". Tam çarpan veya ara kare üretimi hesaplanmaz.\n";
    else out+="ANR: Bu testte seçilmedi.\n";
    if(providers&8)
        out+="Daniel DLSS MFG: istek "+n("daniel_istendi")+", değerlendirme başarılı "+n("daniel_degerlendirme_basarili")+", hata "+n("daniel_degerlendirme_hata")+", bilinmeyen "+n("daniel_degerlendirme_bilinmeyen")+". Üretilen kare "+t.at("daniel_uretilen_kare").dump()+", sunulan kare "+t.at("daniel_sunulan_kare").dump()+". CPU değerlendirme başarısı GPU üretimi veya fiziksel sunum kanıtı değildir.\n";
    out+="Recorder düşüş tetikleri: kaynak "+n("kaynak_dusus_tetigi")+", SDK "+n("sdk_dusus_tetigi")+"; kök neden değildir. Kapsanan kaynak hızı "+t.at("kaynak_aralik_fps").dump()+" FPS / "+t.at("kaynak_kapsanan_sure_ms").dump()+" ms.\n";
    const auto& os=result.at("os_son_iki_saniye");
    if(os.is_object() && os.value("xefg_sunum_gozlendi",false))out+="Son geçerli OS gözlem penceresi (en fazla 2 saniye genişliğinde): XeFG etiketli ara karelerin işletim sistemi sunumu gözlendi. Bütün oturuma veya fiziksel ekrana yayılamaz.\n";
    else out+="Son geçerli OS gözlem penceresi (en fazla 2 saniye genişliğinde): Bilmiyorum; kullanılabilir eşleşmiş bağımsız sunum kanıtı yok.\n";
    for(const auto& limit:result.at("kapsam_eksikleri"))out+="Kapsam eksikliği: "+limit.get<std::string>()+"\n";
    out+="Kapsam: "+result.at("kapsam").get<std::string>()+"\n";
    return out;
}
}
