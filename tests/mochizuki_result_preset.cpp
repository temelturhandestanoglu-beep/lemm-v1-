#if __has_include("dlssnr/backend/MochizukiResultPreset.h")
#include "dlssnr/backend/MochizukiResultPreset.h"
#define HAVE_PRESET 1
#endif
#include <iostream>
#include <stdexcept>
static void Check(bool value,const char* text){if(!value)throw std::runtime_error(text);}
int main(){try{
#ifndef HAVE_PRESET
    Check(false,"Model karşılaştırma önayarı geri dönüşü kullanıcı değişikliğini korumalı");
#else
    using namespace DlssNr::Appearance;
    Document before;before.name="Önceki";before.host={{"MochizukiRenoColorStrength","0.4"},{"MochizukiRenoTransferStrength","0.8"},{"MochizukiRenoLookMode","true"},{"MochizukiTemporal","true"},{"MochizukiRenoSourceEncoding","3"},{"NrSourceDetail","true"},{"NrSourceDetailStrength","0.75"},{"DlssNrPresent","false"},{"NativeFrameGenerationOnly","false"}};
    before.network={{"Model","CC_SMALL_FP8"},{"Halo Suppression","0.75"}};
    before.lut={{"Enabled","1"},{"Count","1"},{"File1","Gece.cube"},{"Strength1","0.5"},{"LayerEnabled1","0"}};
    auto applied=ResultPreset::Target(before);ResultPreset preset;preset.Accept(before,applied);
    Check(applied.host.at("MochizukiRenoColorStrength")=="1"&&applied.host.at("MochizukiRenoTransferStrength")=="1"&&applied.host.at("MochizukiRenoLookMode")=="false","Tam renk/parlaklık aktarımı, görünüm düzenlemesi kapalı");
    Check(applied.host.at("NrSourceDetail")=="false"&&applied.host.at("NrSourceDetailStrength")=="0.75","Model karşılaştırması kaynak ayrıntısı korumasını kapatmalı, seçilen gücü korumalı");
    Check(applied.host.at("DlssNrPresent")=="false"&&applied.host.at("NativeFrameGenerationOnly")=="false","Karşılaştırma çalışma yolunu örtük olarak açmamalı");
    Check(applied.host.at("MochizukiTemporal")=="true"&&applied.host.at("MochizukiRenoSourceEncoding")=="3"&&applied.network==before.network,"Temporal, HDR kodlama ve ağ kontrolleri korunmalı");
    Check(applied.lut.at("Enabled")=="0"&&applied.lut.at("File1")=="Gece.cube"&&applied.lut.at("LayerEnabled1")=="0","LUT seçimi ve katman durumu korunmalı");
    Check(preset.Restore(applied)==before,"Tekrar basıldığında önceki ayarlar");
    auto edited=applied;edited.host["MochizukiRenoColorStrength"]="0.7";edited.lut["Enabled"]="1";
    preset.Observe(edited);edited.host["MochizukiRenoColorStrength"]="1";
    const auto restored=preset.Restore(edited);
    Check(restored.host.at("MochizukiRenoColorStrength")=="1","Kullanıcı değeri yeniden aynı yapsa bile müdahale hatırlanmalı");
    Check(restored.host.at("MochizukiRenoTransferStrength")=="0.8"&&restored.lut.at("Enabled")=="1","Değişmemiş alanlar geri alınmalı");
    Check(restored.host.at("MochizukiRenoSourceEncoding")=="3"&&restored.network==before.network,"Kapsam dışı alanlar hiçbir yönde değişmemeli");
    auto detailEdited=applied;detailEdited.host["NrSourceDetail"]="true";detailEdited.host["NrSourceDetailStrength"]="0.25";
    preset.Accept(before,applied);preset.Observe(detailEdited);detailEdited.host["NrSourceDetail"]="false";
    const auto detailRestored=preset.Restore(detailEdited);
    Check(detailRestored.host.at("NrSourceDetail")=="false"&&detailRestored.host.at("NrSourceDetailStrength")=="0.25","Sonradan değiştirilen kaynak ayrıntısı düğmesi ve gücü geri dönüşte ezilmemeli");
    auto defaults=before;defaults.host["NrSourceDetail"]="auto";defaults.host["NrSourceDetailStrength"]="auto";
    const auto defaultsApplied=ResultPreset::Target(defaults);preset.Accept(defaults,defaultsApplied);
    Check(defaultsApplied.host.at("NrSourceDetail")=="false"&&preset.Restore(defaultsApplied)==defaults,"Açık varsayılan seçimi karşılaştırma sonunda aynen geri yüklenmeli");
    auto legacy=before;legacy.host.erase("NrSourceDetail");legacy.host.erase("NrSourceDetailStrength");
    Check(!ResultPreset::Target(legacy).host.contains("NrSourceDetail"),"Eksik alanlı eski yakalamaya yeni ayar eklenmemeli");
#endif
    std::cout<<"Model karşılaştırma önayarı davranışları geçti\n";return 0;
}catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}}
