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
    bool nrRequested=false,mfgRequested=false;
    int requestedMultiplier=0;
};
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
    if(ImGui::Button("Tanılama ZIP dosyası oluştur##LemmyCreateDiagnostic")){
        try{
            Diagnostics::ReportRequest request;request.moduleDirectory=host.moduleDirectory;request.executableDirectory=host.executableDirectory;
            request.settingsPath=host.settingsPath;request.logPath=host.logPath;
            auto& data=request.data;data.createdUtc=Diagnostics::UtcTime();data.productVersion=host.productVersion;
            data.gpuName=host.gpuName;data.apiName=host.apiName;data.architecture=sizeof(void*)==8?"x64":"x86";
            data.nrRequested=host.nrRequested;data.mfgRequested=host.mfgRequested;data.requestedMultiplier=host.requestedMultiplier;
            data.telemetryNow=now;data.runtimeNow=runtimeNow;data.hasRuntime=runtimeInfo!=nullptr;
            data.frameDrop=Diagnostics::FrameDropJson(Telemetry::FrameDrop::Published.Read(now));
            if(runtimeInfo)std::memcpy(&data.runtime,runtimeInfo,(std::min)(std::size_t(runtimeInfo->struct_size),sizeof(data.runtime)));
            for(std::size_t n=0;n<data.routes.size();++n){
                data.routes[n]=Telemetry::For(static_cast<Telemetry::Route>(n)).Read(now);
                if(LastPresentationReportView.hasSnapshot&&Diagnostics::MatchesCachedPresentation(
                    LastPresentationReportView.snapshot,data.routes[n],LastPresentationReportAt,now))
                    data.observers[n]={true,LastPresentationReportView.snapshot};
            }
            for(std::size_t n=0;n<request.modelComparisons.size();++n)request.modelComparisons[n]=ModelComparisonRuns[n].Json();
            Diagnostics::StartReport(std::move(request));
        }catch(...){std::lock_guard lock(Diagnostics::ReportWorker.mutex);Diagnostics::ReportWorker.message="Tanılama anlık kopyası oluşturulamadı.";}
    }
    ImGui::EndDisabled();
    if(view.running){ImGui::SameLine();if(ImGui::Button("Tanılama işlemini iptal et##LemmyCancelDiagnostic"))Diagnostics::CancelReport();}
    if(!view.message.empty())ImGui::TextWrapped("%s",view.message.c_str());
    if(!view.output.empty()){
        const auto path=Diagnostics::Utf8(view.output.native());ImGui::TextWrapped("Rapor dosyası: %s",path.c_str());
        if(ImGui::Button("Rapor yolunu kopyala##LemmyCopyDiagnostic"))ImGui::SetClipboardText(path.c_str());
    }
    ImGui::TextWrapped("Ölçüm kaydı kapalıysa eksik değerler Ölçülemedi olarak yazılır. Tanılama raporu ölçüm kaydını veya sunum gözlemcisini başlatmaz. Çökme belleği dökümleri ZIP'e alınmaz.");
}
} // namespace Lemmylevni::UI
