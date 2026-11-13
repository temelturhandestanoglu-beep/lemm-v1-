#pragma once
#include <diagnostics/DiagnosticReportWorker.h>
#include "ModelComparisonMenu.h"
#include "PresentationObserverMenu.h"

namespace Lemmylevni::UI
{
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
