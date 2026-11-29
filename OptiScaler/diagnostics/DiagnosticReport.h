#pragma once
#include "FaultEvidenceReport.h"
#include <telemetry/MfgTelemetry.h>
#include <telemetry/PresentationObservation.h>
#include "FrameDropReport.h"
#include "GameTestReport.h"
#include "F5GuideCaptureReport.h"
#include "../../external/nlohmann/json.hpp"
#include "../../third_party/mochizuki/windows/src/core/nr_experimental_weights.hpp"
#include <chrono>
#include <set>
#include <stdexcept>
#include <string_view>

// A bounded, local report of evidence that already exists. It never enables a
// recorder, queries a graphics API, infers scanout from SDK counts or uploads.
namespace Lemmylevni::Diagnostics
{
inline constexpr std::size_t MaxArchiveBytes=32u*1024u*1024u;
inline constexpr std::size_t MaxAttachmentBytes=4u*1024u*1024u;
inline constexpr std::size_t MaxEntries=32;
using Json=nlohmann::ordered_json;
struct ReportError : std::runtime_error { using std::runtime_error::runtime_error; };

class JobGate
{
    std::atomic<unsigned> state{0}; // active=1, cancellation requested=2
public:
    bool TryStart() {unsigned idle=0;return state.compare_exchange_strong(idle,1,std::memory_order_acq_rel);}
    bool Active() const {return (state.load(std::memory_order_acquire)&1u)!=0;}
    void Cancel() {
        auto value=state.load(std::memory_order_acquire);
        while((value&1u) && !state.compare_exchange_weak(value,value|2u,std::memory_order_acq_rel)){}
    }
    bool Cancelled() const {return (state.load(std::memory_order_acquire)&2u)!=0;}
    void Release() {state.store(0,std::memory_order_release);}
};
class Budget
{
    const JobGate* gate;
    std::chrono::steady_clock::time_point deadline;
public:
    explicit Budget(const JobGate* owner=nullptr,std::chrono::milliseconds duration=std::chrono::seconds(20))
        :gate(owner),deadline(std::chrono::steady_clock::now()+duration){}
    void Check() const {
        if(gate && gate->Cancelled())throw ReportError("Tanılama raporu iptal edildi.");
        if(std::chrono::steady_clock::now()>=deadline)throw ReportError("Tanılama raporu süre sınırına ulaştı.");
    }
};
inline std::string HashText(std::string_view text)
{
    return nr::experimental::sha256_hex(reinterpret_cast<const std::uint8_t*>(text.data()),text.size());
}
inline bool CompleteHash(const std::string& hash)
{
    return hash.size()==64 && Telemetry::ModelIdentity::Hash(hash.c_str());
}

class Redactor
{
    std::vector<std::pair<std::string,std::string>> literals;
    static unsigned char Lower(unsigned char c) {return c>='A'&&c<='Z'?c+('a'-'A'):c;}
    static bool Word(unsigned char c) {return c>=128 || (Lower(c)>='a'&&Lower(c)<='z') || (c>='0'&&c<='9') || c=='_';}
    static bool Match(std::string_view text,std::size_t at,std::string_view value) {
        if(value.size()>text.size()-at)return false;
        for(std::size_t i=0;i<value.size();++i)if(Lower(text[at+i])!=Lower(value[i]))return false;
        return true;
    }
    static bool PathStart(std::string_view text,std::size_t at) {
        const auto left=text.size()-at;
        const auto slash=[](char c){return c=='/'||c=='\\';};
        if(left>=3 && Lower(text[at])>='a'&&Lower(text[at])<='z'&&text[at+1]==':'&&slash(text[at+2]))return true;
        if(left>=2 && slash(text[at])&&slash(text[at+1]) && (at==0||text[at-1]!=':'))return true;
        for(const auto prefix:{"/home/","/Users/","/root/","/tmp/","/var/","/mnt/","/media/","/workspace/"})
            if(Match(text,at,prefix))return true;
        return false;
    }
public:
    void AddLiteral(std::string value,std::string mask) {
        if(value.empty()||value.size()>32768||mask.size()>64||literals.size()>=48)return;
        literals.emplace_back(std::move(value),std::move(mask));
        std::stable_sort(literals.begin(),literals.end(),[](const auto&a,const auto&b){return a.first.size()>b.first.size();});
    }
    std::string Apply(std::string_view text) const {
        if(text.size()>MaxAttachmentBytes)throw ReportError("Tanılama metni boyut sınırını aşıyor.");
        std::string out;out.reserve(text.size());
        for(std::size_t at=0;at<text.size();) {
            if(PathStart(text,at)) {
                // Paths may contain whitespace, Turkish characters and brackets.
                // Redact conservatively through the quoted/line value boundary.
                out+="[DOSYA YOLU]";
                do{++at;}while(at<text.size()&&text[at]!='\r'&&text[at]!='\n'&&text[at]!='\t'&&
                    text[at]!='\"'&&text[at]!='\''&&text[at]!=';'&&text[at]!='|');
                continue;
            }
            bool replaced=false;
            for(const auto&[value,mask]:literals) {
                if(!Match(text,at,value))continue;
                if(at&&Word(value.front())&&Word(text[at-1]))continue;
                if(at+value.size()<text.size()&&Word(value.back())&&Word(text[at+value.size()]))continue;
                out+=mask;at+=value.size();replaced=true;break;
            }
            if(!replaced)out+=text[at++];
            if(out.size()>MaxAttachmentBytes)throw ReportError("Maskelenen metin boyut sınırını aşıyor.");
        }
        return out;
    }
    void ApplyJson(Json& value) const {
        if(value.is_string())value=Apply(value.get_ref<const std::string&>());
        else if(value.is_array()||value.is_object())for(auto& child:value)ApplyJson(child);
    }
};

struct ComponentIdentity
{
    std::string name,version,sha256;
    std::uint64_t bytes=0;
    std::string status;
};
struct ObserverEvidence {bool available=false;Telemetry::Presentation::Snapshot snapshot{};};
inline bool MatchesCachedPresentation(const Telemetry::Presentation::Snapshot& observed,const Telemetry::Snapshot& route,
                                      double capturedAt,double now)
{
    const auto& target=route.displayTarget;
    return route.enabled&&route.context&&target.processId&&target.hwnd&&target.epoch&&
        Telemetry::TimingFinite(capturedAt)&&Telemetry::TimingFinite(now)&&capturedAt>=0&&now>=capturedAt&&now-capturedAt<=2000&&
        observed.source.processId==target.processId&&observed.source.hwnd==target.hwnd&&observed.source.epoch==target.epoch;
}
// Only the already-validated UI cache is used. QPC is rechecked at the user
// action; host cache age does not include the age before the cache was read.
inline Telemetry::Presentation::Snapshot RefreshPresentationClock(Telemetry::Presentation::Snapshot observed,
                                                                  std::uint64_t qpcNow,std::uint64_t frequency)
{
    using namespace Telemetry::Presentation;
    if(!qpcNow||!frequency||frequency!=observed.qpcFrequency)
    {observed.flags|=ClockInvalid;InvalidateValues(observed);}
    else ApplyFreshness(observed,qpcNow);
    return observed;
}
inline Json GameTestOsWindow(const Telemetry::Presentation::Snapshot& cached,const Telemetry::Snapshot& route,
                             double capturedAt,double now,std::uint64_t qpcNow=0,std::uint64_t frequency=0)
{
    using namespace Telemetry::Presentation;
    const auto observed=RefreshPresentationClock(cached,qpcNow,frequency);
    const bool usable=MatchesCachedPresentation(observed,route,capturedAt,now)&&observed.state==ObserverState::Running&&
        !(observed.flags&(WindowEventLoss|WindowOverflow|WindowInvalidRecord|Stale|ClockInvalid|StreamAmbiguous|EtwStatusUnavailable))&&
        !observed.etwEventsLost&&!observed.etwBuffersLost&&!observed.consumerOverflowedPresents&&!observed.localOverflowedRecords&&
        observed.qpcFrequency&&observed.windowEndQpc>=observed.windowStartQpc&&observed.windowEndQpc<=observed.producedAtQpc&&
        double(observed.windowEndQpc-observed.windowStartQpc)/double(observed.qpcFrequency)<=2.0;
    if(!usable)return nullptr;
    return {{"kapsam","Son geçerli OS gözlem penceresi en fazla 2 saniye genişliğindedir; bitişten tam 2 saniye geriye uzandığı veya bütün testi kapsadığı söylenemez."},
        {"xefg_sunum_gozlendi",observed.counts.displayedXeFG>0},{"xefg_os_sunum_sayisi",observed.counts.displayedXeFG},
        {"qpc_denetim_zamani",qpcNow},{"qpc_frekansi",frequency},{"uretim_qpc",observed.producedAtQpc},{"son_olay_qpc",observed.lastEventQpc},
        {"uretim_yasi_ms",double(qpcNow-observed.producedAtQpc)*1000./double(frequency)},
        {"son_olay_yasi_ms",double(qpcNow-observed.lastEventQpc)*1000./double(frequency)},
        {"pencere_baslangic_qpc",observed.windowStartQpc},{"pencere_bitis_qpc",observed.windowEndQpc}};
}
struct ReportData
{
    nlohmann::ordered_json frameDrop=nullptr,gameTest=nullptr,faultEvidence=nullptr;
    AmdPresentExperimental::LegacyGuideSafety::FirstInvalidCapture firstInvalidGuide{};
    bool firstInvalidGuideSessionMatched=false;
    std::string createdUtc,productVersion,gpuName,apiName,architecture;
    std::string requestedFgEngine,activeFgEngine,danielStatus;
    bool nrRequested=false,mfgRequested=false,hasRuntime=false;
    int requestedMultiplier=0;
    double telemetryNow=0;
    std::uint64_t runtimeNow=0;
    MochizukiNrInfo runtime{};
    std::array<Telemetry::Snapshot,static_cast<std::size_t>(Telemetry::Route::Count)> routes{};
    std::array<ObserverEvidence,static_cast<std::size_t>(Telemetry::Route::Count)> observers{};
    std::vector<ComponentIdentity> components;
};
inline Json Metric(Telemetry::Metric metric,bool permitted=true)
{
    return permitted&&metric.known&&Telemetry::TimingFinite(metric.value)&&metric.value>=0?Json(metric.value):Json(nullptr);
}
inline Json ModelJson(const Telemetry::ModelIdentity& model)
{
    return {{"ad",Telemetry::ModelName(model.kind)},{"kimlik_dogrulandi",model.Verified()},
        {"nesil",model.generation},{"ayar_nesli",model.settingsGeneration},
        {"sha256",model.Verified()?Json(model.baseSha.data()):Json(nullptr)},
        {"model_bayt",model.baseBytes},{"yardimci_bayt",model.auxiliaryBytes},
        {"yardimci_sha256",model.Verified()&&model.kind==MOCHIZUKI_NR_MODEL_INT4?Json(model.auxiliarySha.data()):Json(nullptr)},
        {"kare_genislik",model.frameWidth},{"kare_yukseklik",model.frameHeight},
        {"ag_genislik",model.modelWidth},{"ag_yukseklik",model.modelHeight},
        {"kaynak","Yükleme boyunca yazmaya karşı kilitlenen gerçek model dosyası; bulunmayan kimlik tahmin edilmez."}};
}
inline const char* MotionText(Telemetry::Motion motion)
{
    switch(motion){
    case Telemetry::Motion::Native:return "Oyunun sağladığı hareket vektörleri";
    case Telemetry::Motion::Estimated:return "Optik akışla tahmin edildi; gerçek derinlik değildir";
    case Telemetry::Motion::Invalid:return "Geçersiz; kare üretiminde kullanılamaz";
    default:return "Doğrulanamadı";}
}
inline const char* HealthText(Telemetry::Health health)
{
    switch(health){case Telemetry::Health::Ready:return "Başlatıldığı doğrulandı";
    case Telemetry::Health::Off:return "Kapalı";case Telemetry::Health::Failed:return "Başlatılamadı";
    default:return "Doğrulanamadı";}
}
inline Json BuildSummary(const ReportData& data)
{
    const auto& info=data.runtime;
    const auto model=data.hasRuntime?Telemetry::ModelIdentity::FromInfo(info):Telemetry::ModelIdentity{};
    const auto& neural=data.routes[static_cast<std::size_t>(Telemetry::Route::Neural)];
    const bool completed=neural.enabled&&neural.context&&model.Resolved()&&neural.model==model&&
        Telemetry::TimingFinite(data.telemetryNow)&&Telemetry::TimingFinite(neural.neuralSampleAt)&&
        neural.neuralSampleAt>=0&&data.telemetryNow>=neural.neuralSampleAt&&data.telemetryNow-neural.neuralSampleAt<=2000;
    const bool fast=data.hasRuntime&&info.struct_size>=offsetof(MochizukiNrInfo,fast_observed_tick)+sizeof(info.fast_observed_tick);
    const bool fastTime=fast&&info.fast_observed_tick&&data.runtimeNow>=info.fast_observed_tick;
    const bool memory=data.hasRuntime&&info.struct_size>=offsetof(MochizukiNrInfo,memory_retry_tick)+sizeof(info.memory_retry_tick);
    const bool synthetic=memory&&(info.memory_flags&2u);
    const bool memoryTime=memory&&info.memory_observed_tick&&data.runtimeNow>=info.memory_observed_tick;
    const bool realMemory=memoryTime&&(info.memory_flags&1u)&&!synthetic;
    Json nr={{"istek_acik",data.nrRequested},{"calisma_zamani_bilgisi_var",data.hasRuntime},
        {"model",ModelJson(model)},{"guncel_gpu_ms",Metric(neural.neuralMs,completed)},
        {"guncel_tamamlama_kaniti",completed&&Metric(neural.neuralMs).is_number()},
        {"gpu_ornek_zamani_ms",completed?Json(neural.neuralSampleAt):Json(nullptr)},
        {"gpu_olcum_kapsami","Tamamlanmış NR kuyruk aralığı; hazırlık, odaklı işleme ve beklemeler dahildir. Toplam giriş gecikmesi değildir."},
        {"durum",data.hasRuntime?(info.failed?"Çalışma zamanı hatası":info.building?"Ağ hazırlanıyor":"Çalışma zamanı bilgisi alındı"):"Doğrulanamadı"},
        {"fast",{{"guncel",fastTime&&data.runtimeNow-info.fast_observed_tick<=2000},
            {"son_plan_yasi_ms",fastTime?Json(data.runtimeNow-info.fast_observed_tick):Json(nullptr)},
            {"durum_kodu",fast?Json(info.fast_state):Json(nullptr)},{"engel_kodu",fast?Json(info.fast_reason):Json(nullptr)},
            {"istenen_gecis",fast?Json(info.fast_requested_passes):Json(nullptr)},
            {"kuyruga_verilen_gercek_gecis",fast?Json(info.fast_real_passes):Json(nullptr)},
            {"kare_kimligi",fast?Json(info.fast_frame_id):Json(nullptr)},
            {"ayar_anahtari",fast?Json(std::to_string(info.fast_settings_key)):Json(nullptr)},
            {"kapsam","Son plan; SUBMITTED başarılı Vulkan kuyruk teslimidir. GPU tamamlanması veya görüntü kalitesi kanıtı değildir."}}},
        {"vram",{{"yapay",synthetic},{"son_kontrol_yasi_ms",memoryTime?Json(data.runtimeNow-info.memory_observed_tick):Json(nullptr)},
            {"kullanim_bayt",realMemory?Json(info.memory_usage_bytes):Json(nullptr)},
            {"butce_bayt",realMemory?Json(info.memory_budget_bytes):Json(nullptr)},
            {"ek_ihtiyac_tahmini_bayt",realMemory?Json(info.memory_required_bytes):Json(nullptr)},
            {"engel_kodu",memory?Json(info.memory_reason):Json(nullptr)},
            {"yeniden_deneme_tick",memory?Json(info.memory_retry_tick):Json(nullptr)},
            {"kaynak",realMemory?"Son D3DKMT süreç bütçesi kabul kontrolü; anlık VRAM sayacı değildir":synthetic?"Yapay tanılama bütçesi; donanım ölçümü değildir":"Ölçülemedi"}}}};
    if(data.hasRuntime&&info.struct_size>=offsetof(MochizukiNrInfo,last_error)+sizeof(info.last_error))
        nr["ham_saglayici_hata_metni"]=std::string(info.last_error,std::find(info.last_error,info.last_error+sizeof(info.last_error),'\0'));
    Json report={{"sema","Lemmylevni.Tanilama.1"},{"olusturma_zamani_utc",data.createdUtc},
        {"surum",data.productVersion},{"gpu",data.gpuName},{"api",data.apiName},{"mimari",data.architecture},
        {"anlik_kopya_zamani_ms",Telemetry::TimingFinite(data.telemetryNow)?Json(data.telemetryNow):Json(nullptr)},
        {"calisma_zamani_tick",data.runtimeNow},{"nr",std::move(nr)},
        {"mfg",{{"istek_acik",data.mfgRequested},{"istenen_carpan",data.requestedMultiplier},
            {"istenen_motor",data.requestedFgEngine.empty()?Json(nullptr):Json(data.requestedFgEngine)},
            {"etkin_motor",data.activeFgEngine.empty()?Json(nullptr):Json(data.activeFgEngine)},
            {"daniel_durumu",data.danielStatus.empty()?Json(nullptr):Json(data.danielStatus)},
            {"kapsam","İstek, SDK kabulü, kapasite, üretilen kare ve sunum kanıtı ayrı tutulur."}}},
        {"bilesenler",Json::array()},{"olcum_yollari",Json::array()},
        {"sinirlar",{"Kaynak yoksa null: Ölçülemedi veya Doğrulanamadı.",
            "SDK sunum kuyruğu sayısı bağımsız ekran gözlemi değildir.",
            "ETW işletim sistemi sunum kanıtıdır; fiziksel ekran veya toplam giriş gecikmesi ölçümü değildir.",
            "İkili dosya SHA-256 kimliği diskten okunan tüm dosyaya aittir; süreç belleğinin doğrulaması değildir.",
            "Bu rapor kendiliğinden gönderilmez. Paylaşmadan önce içeriğini gözden geçirin."}}};
    if(data.faultEvidence.is_object())report["olay_kaydi"]=FaultEvidence::Report::Text(data.faultEvidence);
    for(const auto& component:data.components)report["bilesenler"].push_back({{"ad",component.name},
        {"surum",component.version},{"sha256",CompleteHash(component.sha256)?Json(component.sha256):Json(nullptr)},
        {"bayt",component.bytes},{"durum",component.status}});
    constexpr const char* names[]={"Yerel DirectX 12","OpenGL / DirectX yardımcı pencere","Vulkan yardımcı pencere","32 bit / DX9 yardımcı uygulama","NR kuyruk ölçümü"};
    for(std::size_t n=0;n<data.routes.size();++n) {
        const auto& s=data.routes[n];const bool native=n==static_cast<std::size_t>(Telemetry::Route::Native);
        Json route={{"yol",names[n]},{"telemetri_acik",s.enabled},{"baglam_gozlendi",s.context!=0},
            {"kaynak_nesli",s.sourceEpoch},{"istenen_carpan",s.requested},{"kabul_edilen_carpan",s.accepted},{"sdk_kapasitesi",s.capacity},
            {"oyun_fps",Metric(s.gameFps,s.enabled&&native)},{"sdk_girdi_fps",Metric(s.gameFps,s.enabled&&!native)},
            {"sdk_kuyruk_fps",Metric(s.sdkQueuedFps,s.enabled)},{"son_sdk_kuyruk_kare",Metric(s.lastSdkQueued,s.enabled)},
            {"uretilen_kare",Metric(s.generatedFrames,s.enabled)},{"kesin_grup_carpani",Metric(s.appliedMultiplier,s.enabled)},
            {"nr_gpu_ms",Metric(s.neuralMs,s.enabled)},{"fg_gpu_ms",Metric(s.generationMs,s.enabled)},
            {"optik_akis_gpu_ms",Metric(s.flowMs,s.enabled)},{"ortalama_kare_ms",Metric(s.averageFrameMs,s.enabled)},
            {"en_uzun_kare_ms",Metric(s.maximumFrameMs,s.enabled)},{"kare_sapmasi_ms",Metric(s.frameDeviationMs,s.enabled)},
            {"hareket",MotionText(s.motion)},{"hareket_gecerliligi",s.motion==Telemetry::Motion::Invalid?"Geçersiz":s.motion==Telemetry::Motion::Unknown?"Doğrulanamadı":"Üretici tarafından geçerli bildirildi; en fazla 2 saniyelik pencere"},
            {"xell",HealthText(s.xell)},{"anti_lag",HealthText(s.antiLag)},{"engel",Telemetry::IssueText(s.issue)},
            {"sdk_sonuc_kodu",s.sdkResult},{"ornek_sayisi",s.sampleCount},
            {"olcum_modeli",ModelJson(s.model)}};
        using namespace Telemetry::Presentation;
        const auto& observed=data.observers[n];const auto& o=observed.snapshot;
        const bool usable=observed.available&&o.state==ObserverState::Running&&
            !(o.flags&(WindowEventLoss|WindowOverflow|WindowInvalidRecord|Stale|ClockInvalid|StreamAmbiguous|EtwStatusUnavailable));
        const auto value=[usable](Value v){return usable&&v.known&&Finite(v.value)&&v.value>=0?Json(v.value):Json(nullptr);};
        route["sunum_gözlemi"]={{"kaynak","PresentMon ETW; işletim sistemi sunum zaman damgaları"},
            {"anlik_kopya_var",observed.available},{"kullanilabilir",usable},{"durum_kodu",static_cast<unsigned>(o.state)},
            {"bayraklar",o.flags},{"uretim_qpc",o.producedAtQpc},{"qpc_frekansi",o.qpcFrequency},
            {"pencere_baslangic_qpc",o.windowStartQpc},{"pencere_bitis_qpc",o.windowEndQpc},
            {"görüntülenen_fps",value(o.displayedFps)},{"ozgun_fps",value(o.originalFps)},{"xefg_fps",value(o.xeFGFps)},
            {"pencere_ortalama_carpani",value(o.observedMultiplier)},{"kesin_grup_carpani",value(o.exactGroupMultiplier)},
            {"yalitilmis_fg_gpu_ms",value(o.fgGpuMs)},{"giris_isaretinden_os_sunumuna_ms",value(o.inputToDisplayMs)},
            {"kare_baslangicindan_os_sunumuna_ms",value(o.frameStartToDisplayMs)},
            {"kayip_olay",o.etwEventsLost},{"kayip_tampon",o.etwBuffersLost}};
        report["olcum_yollari"].push_back(std::move(route));
    }
    report["fps_dusus_kaydi"]=data.frameDrop;
    report["oyun_testi"]=data.gameTest;
    report["f5_ilk_gecersiz_hedef"]=F5CaptureJson(data.firstInvalidGuide,data.firstInvalidGuideSessionMatched);
    return report;
}

class ZipBuilder
{
    struct Entry {std::string name;std::uint32_t size,crc,offset;};
    std::vector<std::uint8_t> bytes;
    std::vector<Entry> entries;
    std::set<std::string> names;
    std::size_t centralSize=0;
    bool finished=false;
    void U16(std::uint16_t v){bytes.push_back(v&255);bytes.push_back(v>>8);}
    void U32(std::uint32_t v){U16(v&65535);U16(v>>16);}
    void Text(std::string_view s){bytes.insert(bytes.end(),s.begin(),s.end());}
    static std::uint32_t Crc(std::string_view s) {
        static const auto table=[] {std::array<std::uint32_t,256> t{};for(unsigned n=0;n<256;++n){auto v=n;for(int k=0;k<8;++k)v=(v>>1)^(0xedb88320u&-(v&1u));t[n]=v;}return t;}();
        std::uint32_t v=0xffffffffu;for(unsigned char c:s)v=(v>>8)^table[(v^c)&255];return v^0xffffffffu;
    }
public:
    void Add(std::string name,std::string_view content) {
        if(finished||entries.size()>=MaxEntries||name.empty()||name.size()>240||name.front()=='/'||name.back()=='/'||
            name.find('\\')!=std::string::npos||name.find(':')!=std::string::npos||name.find('\0')!=std::string::npos||
            name==".."||name=="."||name.find("../")!=std::string::npos||name.find("/..")!=std::string::npos||
            name.find("//")!=std::string::npos||name.find("./")!=std::string::npos||!names.insert(name).second)
            throw ReportError("Tanılama ZIP dosya adı veya kayıt sayısı geçersiz.");
        if(content.size()>MaxAttachmentBytes)throw ReportError("Tanılama eki 4 MiB sınırını aşıyor.");
        const auto needed=30+name.size()+content.size()+46+name.size();
        if(bytes.size()+centralSize+needed+22>MaxArchiveBytes)throw ReportError("Tanılama ZIP dosyası 32 MiB sınırını aşıyor.");
        Entry e{std::move(name),static_cast<std::uint32_t>(content.size()),Crc(content),static_cast<std::uint32_t>(bytes.size())};
        U32(0x04034b50);U16(20);U16(0x800);U16(0);U16(0);U16(33);U32(e.crc);U32(e.size);U32(e.size);U16(static_cast<std::uint16_t>(e.name.size()));U16(0);Text(e.name);Text(content);
        centralSize+=46+e.name.size();entries.push_back(std::move(e));
    }
    std::vector<std::uint8_t> Finish() {
        if(finished)throw ReportError("Tanılama ZIP dosyası zaten kapatıldı.");finished=true;
        const auto offset=static_cast<std::uint32_t>(bytes.size());
        for(const auto&e:entries){U32(0x02014b50);U16(20);U16(20);U16(0x800);U16(0);U16(0);U16(33);U32(e.crc);U32(e.size);U32(e.size);
            U16(static_cast<std::uint16_t>(e.name.size()));U16(0);U16(0);U16(0);U16(0);U32(0);U32(e.offset);Text(e.name);}
        U32(0x06054b50);U16(0);U16(0);U16(static_cast<std::uint16_t>(entries.size()));U16(static_cast<std::uint16_t>(entries.size()));
        U32(static_cast<std::uint32_t>(bytes.size())-offset-12);U32(offset);U16(0);
        if(bytes.size()>MaxArchiveBytes)throw ReportError("Tanılama ZIP dosyası boyut sınırını aşıyor.");
        return std::move(bytes);
    }
};
struct Attachment {std::string name,text;bool truncated=false;std::string status;};
inline bool AllowedAttachment(const std::string& name)
{
    constexpr const char* allowed[]={"ayarlar/OptiScaler.ini","ayarlar/etkin-ayarlar.ini","gunlukler/OptiScaler.log",
        "gunlukler/etkin-gunluk.log","gunlukler/mochizuki_nr.log","kimlik/components.json","kimlik/runtime-manifest.json",
        "kimlik/SOURCE_REVISION","kimlik/SHA256SUMS.txt","olcum/model-A.json","olcum/model-B.json","gunlukler/cokme-yigini.txt",
        "ayarlar/dlssnr-amd.ini","ayarlar/lemmylevni-lut.ini","gunlukler/olay-kaydi.json"};
    return std::find(std::begin(allowed),std::end(allowed),name)!=std::end(allowed);
}
inline std::vector<std::uint8_t> BuildArchive(const ReportData& data,const std::vector<Attachment>& attachments,
                                            const Redactor& redactor,const Budget& budget)
{
    budget.Check();if(attachments.size()>MaxEntries-4)throw ReportError("Tanılama eki sayısı sınırı aşıldı.");
    ZipBuilder zip;std::string sums;Json summary=BuildSummary(data);summary["ekler"]=Json::array();
    const auto add=[&](const std::string& name,const std::string& text){budget.Check();zip.Add(name,text);sums+=HashText(text)+"  "+name+"\n";};
    for(const auto& attachment:attachments) {
        if(!AllowedAttachment(attachment.name))throw ReportError("Tanılama eki izin listesinde değil.");
        summary["ekler"].push_back({{"ad",attachment.name},{"son_kisim_alindi",attachment.truncated},{"durum",attachment.status}});
        if(attachment.status!="Okundu")continue;
        if(attachment.name=="gunlukler/olay-kaydi.json"){
            if(attachment.text.size()>MaxAttachmentBytes)throw ReportError("Olay kaydı eki boyut sınırını aşıyor.");
            auto json=Json::parse(attachment.text);redactor.ApplyJson(json);
            add(attachment.name,json.dump(-1,' ',false,Json::error_handler_t::replace)+"\n");
        }else add(attachment.name,redactor.Apply(attachment.text));
    }
    redactor.ApplyJson(summary);
    add("SONUC.txt",redactor.Apply(GameTestText(data.gameTest)+"\n"+
        F5CaptureText(data.firstInvalidGuide,data.firstInvalidGuideSessionMatched)+"\n"+FaultEvidence::Report::Text(data.faultEvidence)));
    add("Rapor.json",summary.dump(2,' ',false,Json::error_handler_t::replace)+"\n");
    add("Beni-oku.txt","Lemmylevni Türkçe tanılama raporu\r\n\r\n"
        "Bu ZIP yalnız kullanıcı isteğiyle oluşturuldu; kendiliğinden gönderilmez.\r\n"
        "Kullanıcı ve bilgisayar adları ile kişisel dosya yolları maskelendi. Paylaşmadan önce içeriği gözden geçirin.\r\n"
        "Rapor.json içindeki null değerler Ölçülemedi veya Doğrulanamadı anlamına gelir.\r\n"
        "Logların en fazla son 4 MiB bölümü alınır. ZIP üst sınırı 32 MiB'dir.\r\n"
        "SHA256SUMS.txt maskelenmiş rapor eklerinin tamamını doğrular. Model kimliği ayrıca gerçek yüklenen modelden gelir.\r\n"
        "Bileşen kimlikleri okunan disk dosyalarına aittir; bellekteki kodun veya Windows/GPU çalışma başarısının kanıtı değildir.\r\n"
        "SDK sunum kuyruğu bağımsız görüntüleme ölçümü değildir. ETW fiziksel ekranı ölçmez.\r\n"
        "CPU/GPU süreleri ve sunum aralıkları toplam giriş gecikmesi değildir.\r\n");
    zip.Add("SHA256SUMS.txt",sums);budget.Check();return zip.Finish();
}
} // namespace Lemmylevni::Diagnostics
