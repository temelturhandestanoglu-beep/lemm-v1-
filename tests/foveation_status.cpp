#include "../OptiScaler/dlssnr/amd/FoveationStatus.h"
#include <iostream>
#include <stdexcept>

namespace Fov=AmdPreSr::Foveation;
using DlssNr::LegacyFrame::Transport;
static unsigned checks=0;
static void Require(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
int main()
{
    try
    {
        Require(Fov::Supported(Transport::Dx11) && Fov::Supported(Transport::Dx12), "D3D11/D3D12 yolu reddedildi");
        for(auto route : {Transport::Unknown,Transport::Dx9Host,Transport::Dx9,Transport::Vulkan,Transport::OpenGL})
            Require(!Fov::Supported(route), "Uygulanmamış API odaklı NR destekli gösterildi");
        for(auto route : {Transport::Dx9Host,Transport::Dx9,Transport::Vulkan,Transport::OpenGL}) {
            Require(Fov::Supported(route,"auto",true), "Kanıtlı D3D12 yürütme yolu reddedildi");
            Require(!Fov::Supported(route,"always",true), "Taşıma kabiliyeti DRS sınırını kaldırdı");
        }
        Require(!Fov::Supported(Transport::Unknown,"auto",true), "Bilinmeyen taşıma yalnız cihaz türüyle açıldı");
        Require(Fov::Supported(Transport::Dx12,"auto") && Fov::Supported(Transport::Dx12,"exact"),
                "Küçültülmüş giriş boyutunu izleyen runtime yolu reddedildi");
        Require(!Fov::Supported(Transport::Dx12,"always"),
                "Eski büyük ağı tutabilen DRS yolu gerçek hesap azaltımı sayıldı");
        Require(!Fov::Supported(Transport::Dx12,"unknown"), "Bilinmeyen DRS davranışı destekli gösterildi");
        Fov::Report report;
        report.context=9; report.selectedProfile=2; report.pathSupported=true; report.atMs=100;
        report.pass.reason=Fov::Reason::Recorded;
        report.pass.requestedGrid=Fov::MakeGrid(1920,1080,Fov::Preset(2));
        report.pass.grid=report.pass.requestedGrid;
        Require(!report.ReductionRecorded(), "Yalnız warp kaydı ağ çalışması sayıldı");
        report.networkRecorded=true;
        Require(!report.ReductionRecorded(), "Unwarp olmadan küçültülmüş çıktı uygulanmış sayıldı");
        report.imageRecorded=true;
        Require(report.ReductionRecorded(), "Gerçek küçültülmüş kayıt raporu reddedildi");
        report.networkRecorded = false;
        Require(!report.ReductionRecorded(), "Doğrulanmamış Daniel çıktısı kabul edildi");
        report.publicOutputRecorded = true;
        Require(report.ReductionRecorded() && !report.networkRecorded, "Public çıktı ile ağ kaydı ayrı tutulmadı");
        report.imageRecorded = false;
        Require(!report.ReductionRecorded(), "Geri açma olmadan public çıktı kabul edildi");
        report.imageRecorded = true;
        report.pass.grid=Fov::MakeGrid(1920,1080,Fov::Preset(0));
        Require(!report.ReductionRecorded(), "İstenen profil gerçek tam boyut geri dönüşünü gizledi");
        report.pass.grid=report.pass.requestedGrid; report.pass.reason=Fov::Reason::Unsupported;
        Require(!report.ReductionRecorded(), "Desteklenmeyen yol başarılı gösterildi");
        report.pass.reason=Fov::Reason::Recorded; report.selectedProfile=0;
        Require(!report.ReductionRecorded(), "Kapalı profil odaklı kayıt olarak gösterildi");
        report.selectedProfile=7;
        Require(!report.ReductionRecorded(), "Geçersiz profil açık gösterildi");
        report.selectedProfile=2; report.pathSupported=false;
        Require(!report.ReductionRecorded(), "Desteklenmeyen taşıma kayıt olarak gösterildi");
        report.pathSupported=true;
        Fov::ReportStore store; store.Publish(report);
        Require(store.Read().context==9, "Kopyalanan tanı raporu kayboldu");
        store.Reset(8);
        Require(store.Read().context==9, "Başka bağlam etkin tanıyı sildi");
        store.Reset(9);
        Require(store.Read().context==0 && !store.Read().ReductionRecorded(), "Bağlam sıfırlanmadı");
        std::cout<<"Odaklı NR destek ve kanıt kontrolleri: "<<checks<<" başarılı. Gerçek GPU çalıştırılmadı.\n";
        return 0;
    }
    catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
