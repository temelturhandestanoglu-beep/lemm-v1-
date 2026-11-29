#pragma once
#include "../../dlssnr/backend/NrAssetValidity.h"
#include <array>
#include <filesystem>
#include <optional>
#include <string>

namespace DanielRuntime {
namespace Asset = DlssNr::AssetValidity;
struct NrAssetInputs {
    Asset::View publication;
    std::uint64_t bootstrap{};
    bool started{}, nrStarted{}, wantFg{}, original{}, pendingInt4{};
    std::filesystem::path module, legacy, runtime, data;
    std::string startedVersion;
};
struct NrFileIdentity {
    std::filesystem::path path, target;
    std::filesystem::file_type type{};
    std::uintmax_t size{};
    std::filesystem::file_time_type stamp{};
    std::uint64_t volume{}, file{};
    enum class Failure { None, Status, Target, Regular, Size, Stamp, Open, ObjectId };
    Failure failure{};
    bool operator==(const NrFileIdentity&) const = default;
};
struct NrAssetIdentity {
    std::array<NrFileIdentity,5> files;
    std::filesystem::path runtime, data, indexedFile;
    std::string indexedSha;
    bool complete = true;
    bool operator==(const NrAssetIdentity&) const = default;
};
struct NrAssetResult {
    Asset::View publication;
    std::uint64_t bootstrap{};
    Asset::Reason reason=Asset::Reason::Error;
    NrAssetIdentity identity;
    bool stable=false, valid=false;
};
std::optional<NrAssetInputs> CaptureNrAssetInputs();
NrAssetIdentity ObserveNrAssets(const NrAssetInputs&);
NrAssetResult ProbeNrAssets(const NrAssetInputs&);
bool AcceptNrAssetResult(const NrAssetInputs&, const NrAssetResult&, bool mochi=false);
const char* NrAssetStatus(Asset::View);
}
