#pragma once
#include <diagnostics/DiagnosticReportWorker.h>
#include "ModelComparisonMenu.h"
#include "PresentationObserverMenu.h"

namespace Lemmylevni::UI
{
inline bool DrawFrameDropTrace(bool& enabled,double now)
{
    if(!ImGui::CollapsingHeader("FPS düşüş kaydı##LemmyFrameDrop"))return false;
    const bool changed=ImGui::Checkbox("Son kareleri bellekte tut##LemmyFrameDropEnabled",&enabled);
    Telemetry::FrameDrop::Published.SetEnabled(enabled);
    if(!enabled){ImGui::TextWrapped("Kayıt kapalı; önceki düşüş kaydı temizlendi.");return changed;}
    const auto snapshot=Telemetry::FrameDrop::Published.ReadSummary(now);
    if(!snapshot.available){ImGui::TextUnformatted("Kayıt özeti şu anda okunamadı.");return changed;}
    ImGui::Text("Saklanan kare: %u / 512 | Meşgulken atlanan örnek: %llu",
        static_cast<unsigned>(snapshot.count),static_cast<unsigned long long>(snapshot.missed));
    if(snapshot.sourceFps>=0)ImGui::Text("Host kare giriş hızı: %.1f FPS",snapshot.sourceFps);
    else ImGui::TextUnformatted("Host kare giriş hızı: ölçülemedi");
    if(snapshot.sdkFps>=0)ImGui::Text("SDK sunum oranı: %.1f FPS",snapshot.sdkFps);
    else ImGui::TextUnformatted("SDK sunum oranı: ölçülemedi");
    if(snapshot.event.triggered)
        ImGui::TextWrapped("Son kayıt: %s; %u kare%s",Diagnostics::DropTriggerText(snapshot.event.reason),
            static_cast<unsigned>(snapshot.event.count),snapshot.event.complete?"":"; sonraki kareler toplanıyor");
    else ImGui::TextUnformatted("Henüz düşüş veya köprü hatası kaydedilmedi.");
    if(snapshot.stale)ImGui::TextUnformatted("Güncel köprü örneği yok.");
    ImGui::TextWrapped("En fazla 512 son kare ve bir olay bellekte tutulur. Disk kaydı yalnız aşağıdaki tanılama ZIP düğmesiyle yapılır. SDK oranı fiziksel ekran FPS ölçümü değildir; kayıt düşüşün nedenini tek başına kanıtlamaz.");
    return changed;
}
struct DiagnosticReportHost
{
    std::filesystem::path moduleDirectory,executableDirectory,settingsPath,logPath;
    std::string productVersion,gpuName,apiName;
    std::string requestedFgEngine,activeFgEngine,danielStatus;
    bool nrRequested=false,mfgRequested=false;
    bool* frameDropEnabled=nullptr;
    int requestedMultiplier=0;
};
inline nlohmann::ordered_json LastGameTestResult=nullptr;
inline AmdPresentExperimental::LegacyGuideSafety::FirstInvalidCapture LastGameTestCapture{};
inline std::uint64_t GameTestCaptureEpoch=0,GameTestCaptureSessionId=0;
inline void DrawDiagnosticReport(const DiagnosticReportHost& host,double now,
                                const MochizukiNrInfo* runtimeInfo=nullptr,std::uint64_t runtimeNow=0,
                                const PresentationPanelHost* observer=nullptr)
{
    (void)observer; // Its read callback can stop a mismatched observer; never call it here.
    if(!ImGui::CollapsingHeader("Türkçe tanılama raporu##LemmyDiagnosticReport"))return;
    const auto view=Diagnostics::ReportStatus();
    ImGui::TextWrapped("Ayarlar, izin verilen günlükler, tam dosya kimlikleri ve mevcut ölçümler tek ZIP dosyasında toplanır. Kişisel adlar ve dosya yolları maskelenir. Rapor kendiliğinden gönderilmez.");
    ImGui::TextWrapped("En fazla 32 MiB; her günlükten en fazla son 4 MiB. İşçi 20 saniyelik işlem bütçesiyle çalışır. İptal, devam eden yerel dosya işlemi döndüğünde uygulanır.");
    ImGui::BeginDisabled(view.running);
    if(ImGui::Button("Oyun testini başlat##LemmyStartGameTest")){
        GameTestCaptureEpoch=AmdPresentExperimental::LegacyGuideSafety::FirstInvalid.BeginSession();
        Telemetry::FrameDrop::Published.StartSession(now);
        const auto started=Telemetry::FrameDrop::Published.ReadSummary(now);
        GameTestCaptureSessionId=started.available?started.session.id:0;
        if(host.frameDropEnabled)*host.frameDropEnabled=true;
        LastGameTestResult=nullptr;
        LastGameTestCapture={};
    }
    ImGui::TextWrapped("Başlat, FPS düşüş kaydını açar. Tek sağlayıcı ve sabit FG/F5/NR ayarlarıyla en az 60 saniye oynayın. 300 örnek asgari kapsamdır; başarı veya performans garantisi değildir. Sunum gözlemcisi kendiliğinden başlamaz.");
    const auto sessionView=Telemetry::FrameDrop::Published.ReadSummary(now);
    const bool running=sessionView.available&&sessionView.session.state==Telemetry::FrameDrop::SessionState::Running;
    if(sessionView.available)ImGui::Text("Test örneği: %llu",static_cast<unsigned long long>(sessionView.session.recordedFrames));
    ImGui::BeginDisabled(!running);
    const bool finish=ImGui::Button("Testi bitir ve sonucu yaz##LemmyFinishGameTest");
    ImGui::EndDisabled();
    const bool create=ImGui::Button("Tanılama ZIP dosyası oluştur##LemmyCreateDiagnostic");
    if(finish||create){
        try{
            Diagnostics::ReportRequest request;request.moduleDirectory=host.moduleDirectory;request.executableDirectory=host.executableDirectory;
            request.settingsPath=host.settingsPath;request.logPath=host.logPath;
            auto& data=request.data;data.createdUtc=Diagnostics::UtcTime();data.productVersion=host.productVersion;
            data.gpuName=host.gpuName;data.apiName=host.apiName;data.architecture=sizeof(void*)==8?"x64":"x86";
            data.requestedFgEngine=host.requestedFgEngine;data.activeFgEngine=host.activeFgEngine;data.danielStatus=host.danielStatus;
            data.nrRequested=host.nrRequested;data.mfgRequested=host.mfgRequested;data.requestedMultiplier=host.requestedMultiplier;
            data.telemetryNow=now;data.runtimeNow=runtimeNow;data.hasRuntime=runtimeInfo!=nullptr;
            const auto drop=finish?Telemetry::FrameDrop::Published.FinishSessionAndRead(now):Telemetry::FrameDrop::Published.Read(now);
            data.frameDrop=Diagnostics::FrameDropJson(drop);
            const bool saved=LastGameTestResult.is_object()&&LastGameTestResult.value("kimlik",std::uint64_t(0))==drop.session.id;
            data.gameTest=saved?LastGameTestResult:Diagnostics::GameTestJson(drop.session);
            data.firstInvalidGuide=saved?LastGameTestCapture:AmdPresentExperimental::LegacyGuideSafety::FirstInvalid.Read();
            data.firstInvalidGuideSessionMatched=GameTestCaptureEpoch &&
                data.firstInvalidGuide.sessionEpoch==GameTestCaptureEpoch && GameTestCaptureSessionId &&
                drop.session.id==GameTestCaptureSessionId;
            if(runtimeInfo)std::memcpy(&data.runtime,runtimeInfo,(std::min)(std::size_t(runtimeInfo->struct_size),sizeof(data.runtime)));
            LARGE_INTEGER reportQpc{},reportFrequency{};
            const bool reportClockKnown=QueryPerformanceCounter(&reportQpc)&&QueryPerformanceFrequency(&reportFrequency)&&
                reportQpc.QuadPart>0&&reportFrequency.QuadPart>0;
            const auto qpcNow=reportClockKnown?static_cast<std::uint64_t>(reportQpc.QuadPart):0;
            const auto qpcFrequency=reportClockKnown?static_cast<std::uint64_t>(reportFrequency.QuadPart):0;
            for(std::size_t n=0;n<data.routes.size();++n){
                data.routes[n]=Telemetry::For(static_cast<Telemetry::Route>(n)).Read(now);
                if(LastPresentationReportView.hasSnapshot&&Diagnostics::MatchesCachedPresentation(
                    LastPresentationReportView.snapshot,data.routes[n],LastPresentationReportAt,now))
                {
                    const auto observed=Diagnostics::RefreshPresentationClock(LastPresentationReportView.snapshot,qpcNow,qpcFrequency);
                    data.observers[n]={true,observed};
                    if(finish&&!saved&&data.gameTest["os_son_iki_saniye"].is_null())
                        data.gameTest["os_son_iki_saniye"]=Diagnostics::GameTestOsWindow(
                            observed,data.routes[n],LastPresentationReportAt,now,qpcNow,qpcFrequency);
                }
            }
            if(drop.session.state==Telemetry::FrameDrop::SessionState::Finished||drop.session.state==Telemetry::FrameDrop::SessionState::Interrupted){
                LastGameTestResult=data.gameTest;
                LastGameTestCapture=data.firstInvalidGuide;
            }
            for(std::size_t n=0;n<request.modelComparisons.size();++n)request.modelComparisons[n]=ModelComparisonRuns[n].Json();
            Diagnostics::StartReport(std::move(request));
        }catch(...){std::lock_guard lock(Diagnostics::ReportWorker.mutex);Diagnostics::ReportWorker.message="Tanılama anlık kopyası oluşturulamadı.";}
    }
    ImGui::EndDisabled();
    if(LastGameTestResult.is_object()){
        const auto resultText=Diagnostics::GameTestText(LastGameTestResult);
        ImGui::TextWrapped("%s",resultText.c_str());
        if(LastGameTestCapture.available)
            ImGui::TextWrapped("İlk geçersiz F5 hareketinin girdileri raporda saklandı. Onarılan ve kalan piksel gözlemleri sonuçta ayrı gösterilir.");
    }else if(sessionView.available&&sessionView.session.state==Telemetry::FrameDrop::SessionState::Interrupted)
        ImGui::TextWrapped("Test yarıda kesildi; bitmiş toplamlar korundu. Sonucu yazmak için tanılama ZIP dosyası oluşturun.");
    if(view.running){ImGui::SameLine();if(ImGui::Button("Tanılama işlemini iptal et##LemmyCancelDiagnostic"))Diagnostics::CancelReport();}
    if(!view.message.empty())ImGui::TextWrapped("%s",view.message.c_str());
    if(!view.output.empty()){
        const auto path=Diagnostics::Utf8(view.output.native());ImGui::TextWrapped("Rapor dosyası: %s",path.c_str());
        if(ImGui::Button("Rapor yolunu kopyala##LemmyCopyDiagnostic"))ImGui::SetClipboardText(path.c_str());
    }
    ImGui::TextWrapped("Ölçüm kaydı kapalıysa eksik değerler Ölçülemedi olarak yazılır. Tanılama raporu ölçüm kaydını veya sunum gözlemcisini başlatmaz. Çökme belleği dökümleri ZIP'e alınmaz.");
}
} // namespace Lemmylevni::UI
