#pragma once
// The model's own pipeline.cache is finished before prepare_fast. Give each warmed
// RenoDX SPIR-V module its own short-lived cache on that builder thread only.
#include "nr_log.hpp"
#include <vulkan/vulkan.h>
#include <array>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace nr::renodx::cache217 {
namespace fs = std::filesystem;

// One replaceable slot per warmed module. Driver data must carry its native v1
// header AND match this build's actual shader and specialization configuration.
inline constexpr size_t maxBytes = 16u << 20;
using Header = std::array<uint64_t, 8>;
inline uint64_t checksum(const void* data, size_t size) noexcept {
    const auto* p = static_cast<const unsigned char*>(data);
    uint64_t h = 14695981039346656037ull;
    for (size_t i = 0; i < size; ++i) h = (h ^ p[i]) * 1099511628211ull;
    return h;
}

class WarmCache {
    VkDevice device{};
    VkPipelineCache handle{};
    PFN_vkDestroyPipelineCache destroy{};
    PFN_vkGetPipelineCacheData getData{};
    fs::path path;
    Header key{};
    VkPipelineCacheHeaderVersionOne native{};
    uint64_t previous{};
    size_t loaded{};
    std::string module;

    bool valid(const std::vector<char>& blob) const noexcept {
        return blob.size() > sizeof native && !std::memcmp(blob.data(), &native, sizeof native);
    }
    bool read(std::vector<char>& data) const {
        std::ifstream f(path, std::ios::binary | std::ios::ate);
        if (!f) return false;
        const auto bytes = std::streamoff(f.tellg());
        if (bytes <= std::streamoff(sizeof(Header) + sizeof native) ||
            bytes > std::streamoff(sizeof(Header) + maxBytes)) return false;
        f.seekg(0);
        Header file{};
        if (!f.read(reinterpret_cast<char*>(file.data()), sizeof file)) return false;
        const uint64_t payload = file.back();
        file.back() = 0;
        if (file != key) return false;
        data.resize(size_t(bytes) - sizeof file);
        return f.read(data.data(), std::streamsize(data.size())) && valid(data) &&
               checksum(data.data(), data.size()) == payload;
    }
    bool write(const std::vector<char>& data, uint64_t digest) const {
        fs::create_directories(path.parent_path());
        // Exclusive creation also serializes concurrent processes. Never truncate the old
        // entry. An interrupted writer can only prevent a write, not invalidate a reader.
        fs::path pending = path;
        pending += ".writing";
        if (!fs::create_directory(pending)) return false;
        struct Cleanup {
            fs::path folder, part;
            ~Cleanup() {
                std::error_code ec;
                fs::remove(part, ec);
                fs::remove(folder, ec);
            }
        } tmp{pending, pending / "blob"};
        std::ofstream out(tmp.part, std::ios::binary);
        Header file = key;
        file.back() = digest;
        out.write(reinterpret_cast<const char*>(file.data()), sizeof file);
        out.write(data.data(), std::streamsize(data.size()));
        out.close();
        if (!out) return false;
        fs::rename(tmp.part, path);
        return true;
    }
    void release() noexcept {
        if (handle) destroy(device, handle, nullptr);
        handle = VK_NULL_HANDLE;
    }

public:
    WarmCache() = default;
    WarmCache(const WarmCache&) = delete;
    WarmCache& operator=(const WarmCache&) = delete;
    ~WarmCache() { release(); }

    void open(VkDevice d, VkPhysicalDevice physical, const std::string& name,
              const std::vector<uint32_t>& code, uint32_t push, uint32_t steps, bool robust) noexcept try {
        const char* enabled = std::getenv("LEMMY_217_RENODX_CACHE");
        if (!enabled || std::strcmp(enabled, "1") || !physical || !d || code.empty() || handle) return;
        if (name != "il" && name != "il_ga" && name != "il_pp" && name != "il_mv" && name != "st_apply") return;
#ifdef _WIN32
        const auto* location = _wgetenv(L"LOCALAPPDATA");
#else
        const auto* location = std::getenv("XDG_CACHE_HOME");
#endif
        if (!location || !*location || !fs::path(location).is_absolute()) return;
        device = d;
        const auto make = reinterpret_cast<PFN_vkCreatePipelineCache>(vkGetDeviceProcAddr(d, "vkCreatePipelineCache"));
        destroy = reinterpret_cast<PFN_vkDestroyPipelineCache>(vkGetDeviceProcAddr(d, "vkDestroyPipelineCache"));
        getData = reinterpret_cast<PFN_vkGetPipelineCacheData>(vkGetDeviceProcAddr(d, "vkGetPipelineCacheData"));
        if (!make || !destroy || !getData) return;
        module = name;
        path = fs::path(location) / "Lemmylevni" / "RenoDX217" / (name + ".vkc");
        VkPhysicalDeviceProperties gpu{};
        vkGetPhysicalDeviceProperties(physical, &gpu);
        native.headerSize = sizeof native;
        native.headerVersion = VK_PIPELINE_CACHE_HEADER_VERSION_ONE;
        native.vendorID = gpu.vendorID;
        native.deviceID = gpu.deviceID;
        std::memcpy(native.pipelineCacheUUID, gpu.pipelineCacheUUID, VK_UUID_SIZE);
        key = {0x5244583231370001ull, (uint64_t(gpu.driverVersion) << 32) | gpu.apiVersion,
               checksum(name.data(), name.size()), checksum(code.data(), code.size() * sizeof(uint32_t)),
               (uint64_t(push) << 32) | steps, uint64_t(robust), sizeof(void*), 0};
        std::vector<char> data;
        if (!read(data)) data.clear();
        VkPipelineCacheCreateInfo ci{};
        ci.sType = VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO;
        ci.initialDataSize = data.size();
        ci.pInitialData = data.empty() ? nullptr : data.data();
        VkPipelineCache candidate{};
        auto r = make(d, &ci, nullptr, &candidate);
        if (r != VK_SUCCESS && r != VK_ERROR_DEVICE_LOST && !data.empty()) {
            nr::logf("[nr] RenoDX cache name=%s input rejected=%d, retry empty", module.c_str(), int(r));
            data.clear();
            candidate = VK_NULL_HANDLE;
            ci.initialDataSize = 0;
            ci.pInitialData = nullptr;
            r = make(d, &ci, nullptr, &candidate);
        }
        if (r == VK_SUCCESS && candidate) {
            handle = candidate;
            loaded = data.size();
            if (loaded) previous = checksum(data.data(), loaded);
        }
        // Input bytes only establish that the driver was given a compatible blob.
        nr::logf("[nr] RenoDX cache name=%s input_bytes=%zu result=%d", module.c_str(), loaded, int(r));
    } catch (...) { release(); }

    // Refusal by the driver is not a reason to disable the original shader path.
    template<class Build> VkResult create(Build build, VkPipeline& output) {
        const auto result = build(handle);
        if (!handle || result == VK_SUCCESS || result == VK_ERROR_DEVICE_LOST || output) return result;
        release();
        nr::logf("[nr] RenoDX cache name=%s pipeline rejected=%d, retry uncached", module.c_str(), int(result));
        return build(VK_NULL_HANDLE);
    }

    void finish() noexcept try {
        size_t bytes = 0;
        if (!handle || getData(device, handle, &bytes, nullptr) != VK_SUCCESS ||
            bytes <= sizeof native || bytes > maxBytes) return;
        std::vector<char> data(bytes);
        if (getData(device, handle, &bytes, data.data()) != VK_SUCCESS ||
            bytes != data.size() || !valid(data)) return;
        const auto digest = checksum(data.data(), bytes);
        if (bytes == loaded && previous == digest) return;
        if (write(data, digest))
            nr::logf("[nr] RenoDX cache name=%s saved_bytes=%zu", module.c_str(), bytes);
    } catch (...) { /* Optional storage must not fail the stage. */ }
};
} // namespace nr::renodx::cache217
