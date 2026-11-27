#pragma once
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include "mochizuki_runtime/LemmylevniSettingsStore.h"
#include "NrMochiShaderFiles.h"
#ifdef _WIN32
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#endif
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <map>
#include <optional>
#include <vector>

namespace DlssNr::Backend::Assets {
struct SelectedWeight {
    std::string path,sha256;
    std::filesystem::file_type type=std::filesystem::file_type::none;
    std::uintmax_t bytes=0;std::filesystem::file_time_type stamp{};
    bool operator==(const SelectedWeight&) const=default;
};
struct ModelSelection {
    std::filesystem::path base;
    bool classic=false,int4=false;
    int networkModel=lemmy::kOld;
    bool classicAvailable=false;
    std::filesystem::file_type modelDirectoryType=std::filesystem::file_type::none;
    std::filesystem::file_type int4Type=std::filesystem::file_type::none;
    std::filesystem::file_type baseType=std::filesystem::file_type::none;
    bool valid=false,native=false;uint32_t shaderMask=kMochiCommon;
    std::vector<SelectedWeight> weights;
    std::string reason;
    bool operator==(const ModelSelection&) const=default;
};
inline std::optional<std::string> ReadNetworkDocument(const std::filesystem::path& ini){
    std::string text;
#ifdef _WIN32
    bool missing=false;if(!lemmy::store::ReadText(ini,text,missing)||missing)return {};
#else
    std::ifstream file(ini,std::ios::binary|std::ios::ate);const auto bytes=file.tellg();
    if(bytes<0||bytes>static_cast<std::streamoff>(mochi::settings110::MaximumBytes))return {};
    text.resize(static_cast<size_t>(bytes));file.seekg(0);if(bytes&&!file.read(text.data(),bytes))return {};
#endif
    std::string error;if(!mochi::settings110::Validate(text,error))return {};
    return text;
}
inline lemmy::Settings ReadNetworkSettings(const std::filesystem::path& ini){
    return lemmy::Parse(lemmy::document::Lines(ReadNetworkDocument(ini).value_or("")));
}
inline const char* ModelDigest(const std::string& path){
    const auto leaf=std::filesystem::path(path).filename().string();
    if(leaf=="CC_SILVER_AARDWOLD.bin"||leaf=="dlssnr.bin")return "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd";
    if(leaf=="CC_SMALL_FP8.bin"||leaf=="dlssnr-small.bin")return "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33";
    if(leaf=="CC_SILVER_AARDWOLD_OPTIMIZED.bin")return "6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e";
    if(leaf=="CC_SMALL_FP8_OPTIMIZED.bin")return "af5190597f1b5765d19b5d5881e23d3727ba0e0e2a0217d84778d90b932ac4f4";
    if(leaf=="CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin")return "af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f";
    if(leaf=="CC_SMALL_FP8_OPTIMIZED_INT4.bin")return "6b682c293adf820530b01def10b17fecc744698e6105f7b0dce8483308fd4bdc";
    if(leaf=="CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin")return "2467c90cf3ba494783ca567ad3ed4916c6f669ebd8062105f402dfee42ee3dd2";
    if(leaf=="dlssnr-small-experimental.bin")return "8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755";
    if(leaf=="dlssnr-int4.bin")return "22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c";
    return "";
}
inline int SemanticModel(std::string name){
    name=mochi::settings110::Lower(std::move(name));
    if(name=="cc_silver_aardwold")return 1;if(name=="cc_small_fp8")return 2;
    if(name=="cc_small_fp8_optimized")return 3;if(name=="cc_silver_aardwold_optimized")return 4;
    if(name=="cc_small_fp8_experimental"||name=="experimental")return 5;return 0;
}
inline bool EntryExists(const std::filesystem::path& path){
    std::error_code ec;const auto status=std::filesystem::symlink_status(path,ec);
    return std::filesystem::exists(status)||(ec&&ec!=std::errc::no_such_file_or_directory);
}
// The owner passes the same immutable document to route election, admission and
// native Initialize/Notify. Never re-read the INI within this overload.
inline ModelSelection ResolveModelSelection(const std::filesystem::path& root,bool original,bool int4,const std::string& document){
    using namespace mochi::settings110;
    ModelSelection result;const auto data=root/"dlssnr-amd";std::error_code ec;
    result.modelDirectoryType=std::filesystem::symlink_status(data,ec).type();
    const auto migrated=Migrate(document,std::string("[DlssNr]\nMochizukiOriginalModel=")+(original?"1":"0")+"\nMochizukiInt4="+(int4?"1":"0")+"\n");
    if(!migrated.ok){result.reason=migrated.error;return result;}
    const auto& text=migrated.text;const auto route=Route(text);
    if(route.blocked){result.reason=route.reasons.empty()?"Mochi işleme yolu engellendi.":route.reasons.back();return result;}
    result.native=route.requiresNative||route.preference==Preference::Native;
    if(!result.native)result.shaderMask|=kMochiCompatibility;
    const auto globalName=mochi::settings110::Read(text,"Network","Model").value_or("CC_SMALL_FP8");
    int global=SemanticModel(globalName);
    if(!result.native){
        const auto settings=lemmy::Parse(lemmy::document::Lines(text));
        if(global)global=int(settings.networkChoice);
        if(int4)global=6;else if(original)global=settings.optimizedWanted?4:1;
    }
    const auto silver=Layers(mochi::settings110::Read(text,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers").value_or(""),result.native?3:0);
    const auto smallLayers=Layers(mochi::settings110::Read(text,"CC_SMALL_FP8_OPTIMIZED","Layers").value_or(""),0);
    auto addFile=[&](const std::filesystem::path& path){
        const auto relative=path.lexically_relative(root).generic_string();
        for(const auto& w:result.weights)if(w.path==relative)return;
        SelectedWeight w;w.path=relative;w.sha256=ModelDigest(relative);
        w.type=std::filesystem::symlink_status(path,ec).type();ec.clear();
        if(std::filesystem::is_regular_file(path,ec)){w.bytes=std::filesystem::file_size(path,ec);w.stamp=std::filesystem::last_write_time(path,ec);}ec.clear();
        result.weights.push_back(std::move(w));
    };
    auto legacyFile=[&](const char* name){const auto local=data/"legacy104"/name;return EntryExists(local)?local:data/name;};
    auto addModel=[&](int model){
        if(model<1||model>6||(result.native&&model>=5)){result.reason="Seçili model bu Mochi işleme yolunda desteklenmiyor.";return false;}
        if(model==1)addFile(data/"CC_SILVER_AARDWOLD.bin");
        else if(model==2)addFile(data/"CC_SMALL_FP8.bin");
        else if(model==3){
            addFile(data/"CC_SMALL_FP8.bin"); // actual core fallback when ACO/pipeline binaries are unavailable
            addFile(data/"CC_SMALL_FP8_OPTIMIZED.bin");
            // Upstream can choose Performance for Ultra and Quality for either.
            // Verify every path it may actually load, not only the requested label.
            result.shaderMask|=kMochiSmallQuality;
            if(smallLayers>=2)result.shaderMask|=kMochiSmallPerformance;
            if(smallLayers==3)result.shaderMask|=kMochiSmallUltra;
            if(smallLayers==3){addFile(data/"CC_SMALL_FP8_OPTIMIZED_INT4.bin");addFile(data/"CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin");}
        }else if(model==4){
            addFile(data/"CC_SILVER_AARDWOLD.bin"); // actual core fallback in the same family
            addFile(data/"CC_SILVER_AARDWOLD_OPTIMIZED.bin");
            // Session availability can descend Ultra -> Performance -> Balanced -> Quality.
            result.shaderMask|=kMochiSilverQuality;
            if(silver>=1)result.shaderMask|=kMochiSilverBalanced;
            if(silver>=2)result.shaderMask|=kMochiSilverPerformance;
            if(silver==3)result.shaderMask|=kMochiSilverUltra;
            if(silver)addFile(data/"CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin");
        }else if(model==5){addFile(legacyFile("dlssnr-small-experimental.bin"));result.shaderMask|=kMochiExperimental;}
        else{
            const auto local=nr::model_paths::base(data/"legacy104",false);
            addFile(EntryExists(local)?local:nr::model_paths::base(data,false));addFile(legacyFile("dlssnr-int4.bin"));result.shaderMask|=kMochiLegacyInt4;
        }
        return true;
    };
    if(result.native){
        const auto requests=NativeLayerModels(text);
        for(const auto& name:requests.models)if(!addModel(SemanticModel(name)))return result;
        if(!requests.usesGlobal&&!requests.models.empty())global=SemanticModel(requests.models.front());
    }else if(!addModel(global))return result;
    result.valid=true;result.classic=global==1||global==4||global==6;result.int4=global==6;
    result.networkModel=global==5?lemmy::kExperimental:result.classic?lemmy::kOld:lemmy::kSmall;
    result.classicAvailable=std::filesystem::is_regular_file(data/"CC_SILVER_AARDWOLD.bin",ec);
    if(!result.weights.empty()){result.base=root/result.weights.front().path;result.baseType=result.weights.front().type;}
    if(result.int4&&result.weights.size()>1)result.int4Type=result.weights[1].type;
    return result;
}
inline ModelSelection ResolveModelSelection(const std::filesystem::path& root,bool original,bool int4){
    const auto document=ReadNetworkDocument(root/"dlssnr-amd.ini");
    if(document)return ResolveModelSelection(root,original,int4,*document);
    ModelSelection result;std::error_code ec;
    result.modelDirectoryType=std::filesystem::symlink_status(root/"dlssnr-amd",ec).type();
    result.reason="Mochi ayar dosyası okunamadı.";return result;
}
class ModelSelectionWatch {
    ModelSelection checked_;bool original_=false,int4_=false;std::uint64_t lastPoll_=0;
public:
    const ModelSelection& Refresh(const std::filesystem::path& root,bool original,bool int4,std::uint64_t now){
        checked_=ResolveModelSelection(root,original,int4);original_=original;int4_=int4;lastPoll_=now;return checked_;
    }
    bool Changed(const std::filesystem::path& root,bool original,bool int4,std::uint64_t now){
        if(original!=original_||int4!=int4_)return true;if(now-lastPoll_<1000)return false;lastPoll_=now;
        return checked_!=ResolveModelSelection(root,original,int4);
    }
};
}
