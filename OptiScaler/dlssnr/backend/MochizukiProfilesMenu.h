#pragma once
#include "MochizukiNamedProfiles.h"
#include "MochizukiResultPreset.h"
#include "LemmylevniControlsSettings.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include "../LemmyLutControl.h"
#include <Config.h>
#include <Util.h>
#include <imgui/imgui.h>
#include <type_traits>

namespace DlssNr::Appearance {
inline std::string Utf8Name(const std::filesystem::path& path)
{
    const auto text=path.u8string();return {text.begin(),text.end()};
}
inline bool PlainDirectory(const std::filesystem::path& path)
{
    const auto attributes=GetFileAttributesW(path.c_str());
    return attributes!=INVALID_FILE_ATTRIBUTES&&(attributes&FILE_ATTRIBUTE_DIRECTORY)&&!(attributes&FILE_ATTRIBUTE_REPARSE_POINT);
}
inline bool ProfileDirectory(std::filesystem::path& directory,bool exported,std::string& error)
{
    directory=Util::DllPath().parent_path();
    if(!PlainDirectory(directory)){error="Profil kök klasörü doğrulanamadı.";return false;}
    for(const auto* part:{L"Profiller",L"Disa-Aktar"}) {
        directory/=part;std::error_code ec;std::filesystem::create_directory(directory,ec);
        if(ec||!PlainDirectory(directory)){error="Profil klasörü açılamadı veya güvenli değil.";return false;}
        if(!exported)break;
    }
    return true;
}
inline bool ReadProfile(const std::filesystem::path& path,Document& document,std::string& error)
{
    // Reparse points are opened themselves; never follow a profile supplied as a symlink.
    HANDLE file=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                            FILE_ATTRIBUTE_NORMAL|FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if(file==INVALID_HANDLE_VALUE){error="Profil dosyası açılamadı.";return false;}
    struct Close{HANDLE file;~Close(){CloseHandle(file);}} close{file};
    BY_HANDLE_FILE_INFORMATION info{};LARGE_INTEGER size{};
    if(!GetFileInformationByHandle(file,&info)||(info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY))||
       !GetFileSizeEx(file,&size)||size.QuadPart<0||size.QuadPart>static_cast<LONGLONG>(MaximumBytes)){
        error="Profil dosyası güvenli değil veya boyut sınırını aşıyor.";return false;
    }
    std::string text(static_cast<size_t>(size.QuadPart),'\0');size_t offset=0;
    while(offset<text.size()) {DWORD bytes=0;
        if(!ReadFile(file,text.data()+offset,static_cast<DWORD>(text.size()-offset),&bytes,nullptr)||!bytes){
            error="Profil tam okunamadı; ayarlar korunuyor.";return false;
        }
        offset+=bytes;
    }
    return Parse(text,document,error);
}
template<class Option> std::string OptionText(Option& option)
{
    const auto value=option.value_as_chosen();
    if(!value)return "auto";
    using T=std::remove_cvref_t<decltype(*value)>;
    if constexpr(std::is_same_v<T,bool>)return *value?"true":"false";
    else {char buffer[64];const auto result=std::to_chars(buffer,buffer+sizeof buffer,*value);
        return result.ec==std::errc{}?std::string(buffer,result.ptr):std::string{};}
}
template<class Option> void ApplyOption(Option& option,const std::string& text)
{
    using T=std::remove_cvref_t<decltype(option.value_or_default())>;
    if(text=="auto"){option=std::optional<T>{};return;}
    if constexpr(std::is_same_v<T,bool>)option=text=="true"||text=="1";
    else {double value=0;Number(text,value);option=static_cast<T>(value);}
}
struct MenuAdapter {
    Config& config;
    LemmylevniControls::Options runtime;
    LemmyLut::PreparedSettings preparedLut;
    Document Capture(const LemmylevniControls::Options* observation=nullptr)
    {
        Document result;result.name="Mevcut görünüm";result.game=Utf8Name(Util::ExePath().filename());
        if(!SafeName(result.game))result.game.clear();
        VisitHost(config,[&](const char* key,auto& option){if(std::string_view(key)=="MochizukiOriginalModel"){
            const auto choice=config.NrOriginalChoice();result.host[key]=choice?(*choice?"true":"false"):"auto";
        } else result.host[key]=OptionText(option);});
        const auto options=observation?*observation:LemmylevniControls::Read();
        if(options.officialModelExplicit)result.host["MochizukiOriginalModel"]=options.model==2?"true":"false";
        if(const auto values=LemmylevniControls::Updates(options,nullptr))
            for(const auto& [key,value]:*values)result.network[key]=value;
        const auto settings=LemmyLut::Controls().CurrentSettings();
        result.lut["Enabled"]=settings.enabled?"1":"0";result.lut["Count"]=std::to_string(settings.layers.size());
        for(size_t i=0;i<settings.layers.size();++i){
            const auto suffix=std::to_string(i+1);const auto& r=settings.layers[i];char strength[64];
            const auto converted=std::to_chars(strength,strength+sizeof strength,r.strength);
            result.lut["File"+suffix]=r.file;result.lut["Strength"+suffix]=std::string(strength,converted.ptr);
            result.lut["Input"+suffix]=std::to_string(r.input);result.lut["LayerEnabled"+suffix]=r.enabled?"1":"0";
        }
        return result;
    }
    bool Prepare(const Document& value,std::string& error)
    {
        runtime=LemmylevniControls::ReadOptions(SectionText("Network",value.network));
        // Schema1 profiles own the compatibility preferences, not native model
        // layer sections. Preserve the document's existing official level.
        runtime.optimizedLayers=UINT32_MAX;
        const auto flag=[&](const char* key){const auto i=value.host.find(key);return i!=value.host.end()&&(i->second=="true"||i->second=="1");};
        runtime.model=LemmylevniControls::SelectedModel(runtime.model,flag("MochizukiOriginalModel"),false);
        const auto& roots=LemmylevniControls::StorageRoots();
        if(!mochi::storage::Usable(roots)){
            error="Mochizuki veri klasörü güvenli değil; bütün ayarlar korunuyor.";return false;
        }
        const auto modelRoot=roots.data/L"dlssnr-amd";
        std::error_code ec;const auto model=nr::model_paths::base(modelRoot,runtime.model<2);
        const auto attributes=GetFileAttributesW(model.c_str());
        if(attributes==INVALID_FILE_ATTRIBUTES||(attributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY))||
           !std::filesystem::is_regular_file(model,ec)||!std::filesystem::file_size(model,ec)||ec){
            error="Profilin modeli bulunamadı; mevcut model ve bütün ayarlar korunuyor.";return false;
        }
        LemmyLut::Settings lut;
        if(!LemmyLut::ParseSettings(SectionText("PostNRLUT",value.lut),lut,error))return false;
        if(!LemmyLut::Controls().PrepareSettings(lut,preparedLut)){
            error="Profilin etkin LUT dosyası okunamadı; bütün ayarlar korunuyor.";return false;
        }
        return true;
    }
    bool PersistNetwork(const Document&){return LemmylevniControls::Write(runtime);}
    void Commit(const Document& value)
    {
        VisitHost(config,[&](const char* key,auto& option){const auto item=value.host.find(key);
            if(item==value.host.end())return;
            if(std::string_view(key)=="MochizukiOriginalModel"){
                const auto& text=item->second;
                config.SetNrAssetOriginal(text=="auto"?std::nullopt:std::optional{text=="true"||text=="1"});
            } else ApplyOption(option,item->second);
        });
        LemmyLut::Controls().CommitPrepared(std::move(preparedLut));
    }
};
// The comparison owns host/LUT fields only. Reject a stale or changed Network
// request without rewriting the user's model spelling or implicit preferences.
struct ResultPresetAdapter : MenuAdapter {
    bool PersistNetwork(const Document& requested) {return requested.network==Capture().network;}
};
inline void DrawResultPreset(Config& config,const LemmylevniControls::Options& observedOptions)
{
    static ResultPreset preset;static std::string status;
    ResultPresetAdapter adapter{{config,{}, {}}};
    preset.Observe(adapter.Capture(&observedOptions));
    const bool returning=preset.Active();
    if(ImGui::Button(returning?"Karşılaştırma öncesine dön":"Model Sonucunu Göster")){
        const auto current=adapter.Capture();
        const auto target=returning?preset.Restore(current):ResultPreset::Target(current);
        std::optional<Document> unused;
        if(ApplyDocument(target,adapter,unused,status)){
            if(returning){preset.Clear();status="Karşılaştırma sona erdi; sonradan değiştirdiğiniz alanlar korundu.";}
            else {preset.Accept(current,adapter.Capture());status="Model karşılaştırması açık. Yeniden basınca değişmemiş alanlar önceki değerine döner.";}
        }
    }
    if(preset.Active()){
        ImGui::TextWrapped("RenoDX içindeki her geçişin renk ve parlaklık aktarımı tam uygulanır. Görünüm düzenlemesi (bu katmanın halo ve sabitlemesi dahil), kaynak ayrıntısı koruması ve son LUT başlangıçta kapatılır. RenoDX bileşimi, HDR kodlaması, ağın halo/glow koruması ve zamansal işleme kendi ayarında kalır. Bu görünüm ham ağ tensörü değildir.");
        const auto& runtime=observedOptions;
        ImGui::Text("Zamansal ağ geçmişi: %s | Artık stabilizatörü: %s",
            config.MochizukiTemporal.value_or_default()?"Açık":"Kapalı",
            config.MochizukiStabilizerStrength.value_or_default()>0?"Açık":"Kapalı");
        ImGui::Text("Ağ halo koruması: %.2f | Ağ glow koruması: %.2f",runtime.fast.halo_guard,runtime.fast.glow_guard);
        ImGui::Text("Görünüm düzenlemesi: %s | Genel LUT: %s",
            config.MochizukiRenoLookMode.value_or_default()?"Açık":"Kapalı",
            LemmyLut::Controls().CurrentSettings().enabled?"Açık":"Kapalı");
        ImGui::Text("Kaynak ayrıntısı koruması: %s", config.NrSourceDetail.value_or_default()?"Açık":"Kapalı");
    }
    if(!status.empty())ImGui::TextWrapped("%s",status.c_str());
}
inline bool Draw(Config& config)
{
    if(!ImGui::CollapsingHeader("Görünüm profilleri##MochizukiNamedProfiles"))return false;
    static char name[97]="Doğal";
    static std::string status;
    static std::vector<std::string> names;
    static std::optional<Document> previous;
    bool applied=false;MenuAdapter adapter{config,{}, {}};
    ImGui::TextWrapped("Model, Fast, görünüm, zamansal işleme, LUT ve odaklı işleme ayarlarını kaydeder. Çalışma modu, yükseltici, sağlayıcılar ve oyun kalibrasyonu korunur.");
    ImGui::TextWrapped("Yükleme görünümü hemen uygular. Ağ ayarları çalışma zamanı dosyasına yazılır; host ve LUT ayarlarını bir sonraki açılışta da kullanmak için Ayarları Kaydet ve LUT ayarlarını kaydet düğmeleri gerekir.");
    ImGui::InputText("Profil adı",name,sizeof name);
    auto scan=[&]{
        names.clear();std::filesystem::path directory;
        if(!ProfileDirectory(directory,false,status))return;
        std::error_code ec;
        for(std::filesystem::directory_iterator it(directory,ec),end;!ec&&it!=end;it.increment(ec)){
            const auto& path=it->path();
            if(path.extension()!=L".ini")continue;
            const auto stem=Utf8Name(path.stem());const auto attributes=GetFileAttributesW(path.c_str());
            if(SafeName(stem)&&attributes!=INVALID_FILE_ATTRIBUTES&&!(attributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)))names.push_back(stem);
            if(names.size()>=256)break;
        }
        std::sort(names.begin(),names.end());
    };
    if(ImGui::Button("Profilleri yenile"))scan();
    if(ImGui::BeginCombo("Kayıtlı profil",name)){
        for(const auto& item:names)if(ImGui::Selectable(item.c_str(),item==name))std::snprintf(name,sizeof name,"%s",item.c_str());
        ImGui::EndCombo();
    }
    const bool validName=SafeName(name);
    ImGui::BeginDisabled(!validName);
    const auto save=[&](bool exported){
        auto document=adapter.Capture();document.name=name;std::filesystem::path directory;
        if(!ProfileDirectory(directory,exported,status))return;
        const auto destination=directory/std::filesystem::u8path(std::string(name)+".ini");
        lemmy::store::WindowsOps ops(destination);
        if(!SaveDocument(document,ops)){status="Profil kaydedilemedi; önceki dosya korunuyor.";return;}
        status=exported?"Profil dışa aktarıldı: Profiller/Disa-Aktar. LUT dosyaları ve model ağırlıkları bu dosyaya eklenmez.":"Profil kaydedildi.";
        if(!exported)scan();
    };
    if(ImGui::Button("Profili kaydet"))save(false);
    ImGui::SameLine();
    if(ImGui::Button("Profili yükle")){
        std::filesystem::path directory;Document document;
        if(ProfileDirectory(directory,false,status)&&ReadProfile(directory/std::filesystem::u8path(std::string(name)+".ini"),document,status)){
            applied=ApplyDocument(document,adapter,previous,status);
            if(applied)status="Profil uygulandı. Kalıcı host ayarları için Ayarları Kaydet, LUT için LUT ayarlarını kaydet düğmesini kullanın.";
        }
    }
    if(ImGui::Button("Profili dışa aktar"))save(true);
    ImGui::EndDisabled();
    ImGui::BeginDisabled(!previous.has_value());
    if(ImGui::Button("Önceki ayarlara dön")&&previous){
        const auto target=*previous;
        applied=ApplyDocument(target,adapter,previous,status);
        if(applied)status="Önceki görünüm ayarları geri yüklendi.";
    }
    ImGui::EndDisabled();
    if(!validName)ImGui::TextWrapped("Profil adı geçerli Türkçe metin olmalı; yol veya özel dosya adı içeremez.");
    if(!status.empty())ImGui::TextWrapped("%s",status.c_str());
    return applied;
}
} // namespace DlssNr::Appearance
