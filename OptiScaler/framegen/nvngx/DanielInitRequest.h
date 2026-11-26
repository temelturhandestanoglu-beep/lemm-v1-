#pragma once
#include <nvsdk_ngx.h>
#include <optional>
#include <string>
#include <vector>

// Owned arguments for a deferred public Init. InternalData has no ownership
// contract here, so requests containing it are only legal during their explicit
// synchronous Init call and are never retained for a later capability/frame call.
class DanielInitRequest
{
  public:
    static bool CanDefer(const NVSDK_NGX_FeatureCommonInfo* info)
    {
        return !info || (!info->InternalData && !info->LoggingInfo.LoggingCallback);
    }
    DanielInitRequest(unsigned long long app, const wchar_t* path, ID3D12Device* device,
                      const NVSDK_NGX_FeatureCommonInfo* info, NVSDK_NGX_Version version)
        : applicationId(app), device(device), version(version)
    {
        if (path) dataPath_ = path;
        if (!info) return;
        valid_ = CanDefer(info) && (!info->PathListInfo.Length || info->PathListInfo.Path);
        if (!valid_) return;
        info_ = *info;
        paths_.reserve(info->PathListInfo.Length);
        pointers_.reserve(info->PathListInfo.Length);
        for (unsigned i = 0; i < info->PathListInfo.Length; ++i)
        {
            if (!info->PathListInfo.Path[i]) { valid_ = false; return; }
            paths_.emplace_back(info->PathListInfo.Path[i]);
        }
        for (const auto& value : paths_) pointers_.push_back(value.c_str());
        info_->PathListInfo = { pointers_.empty() ? nullptr : pointers_.data(),
                                static_cast<unsigned>(pointers_.size()) };
    }
    DanielInitRequest(const DanielInitRequest&) = delete;
    DanielInitRequest& operator=(const DanielInitRequest&) = delete;
    bool Valid() const { return valid_; }
    const wchar_t* DataPath() const { return dataPath_ ? dataPath_->c_str() : nullptr; }
    const NVSDK_NGX_FeatureCommonInfo* Info() const { return info_ ? &*info_ : nullptr; }
    const unsigned long long applicationId;
    ID3D12Device* const device; // Borrowed from the provider's retained ComPtr.
    const NVSDK_NGX_Version version;
  private:
    bool valid_ = true;
    std::optional<std::wstring> dataPath_;
    std::optional<NVSDK_NGX_FeatureCommonInfo> info_;
    std::vector<std::wstring> paths_;
    std::vector<const wchar_t*> pointers_;
};
