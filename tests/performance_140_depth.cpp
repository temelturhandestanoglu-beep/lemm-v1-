#include "nr_runtime.hpp"
#include "LmxxfNrApi.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompletion.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string_view>
#include <vector>

using UINT = unsigned;
using D3D12_RESOURCE_STATES = uint32_t;
enum DXGI_FORMAT { DXGI_FORMAT_UNKNOWN, DXGI_FORMAT_D32_FLOAT, DXGI_FORMAT_UNSUPPORTED };
enum { D3D12_RESOURCE_DIMENSION_TEXTURE2D = 3 };
struct D3D12_RESOURCE_DESC {
    DXGI_FORMAT Format = DXGI_FORMAT_D32_FLOAT;
    unsigned Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    struct { unsigned Count = 1; } SampleDesc;
    uint64_t Width = 1920;
    unsigned Height = 1080;
};
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc;
    D3D12_RESOURCE_DESC GetDesc() const { return desc; }
};
struct ID3D12GraphicsCommandList {};
struct Footprint { size_t bytes = 32; };
struct SharedBuffer { ID3D12Resource* resource = nullptr; VkBuffer buffer = nullptr; };
struct Image { VkImage image = nullptr; };
struct Format { VkFormat vk = VK_FORMAT_UNDEFINED; };
Format DepthFormat(DXGI_FORMAT f) { return {f == DXGI_FORMAT_D32_FLOAT ? VK_FORMAT_R32_SFLOAT : VK_FORMAT_UNDEFINED}; }
struct Geometry {
    DXGI_FORMAT depthFormat = DXGI_FORMAT_UNKNOWN;
    DXGI_FORMAT colourFormat = DXGI_FORMAT_UNSUPPORTED;
    DXGI_FORMAT motionFormat = DXGI_FORMAT_UNSUPPORTED;
    UINT width = 1920, height = 1080, motionWidth = 1920, motionHeight = 1080;
    bool bucketed = false;
};

namespace nr {
namespace renodx { struct Settings {}; }
void logf(const char*, ...) {}
}
#include "bridge_job.inc"

struct SelectedRuntime {
    bool without_depth;
    bool reno;
    bool motion_without_depth() const { return without_depth; }
};

ID3D12Resource colour, vectors, guide, input_buffer, motion_buffer, depth_buffer;
constexpr auto kImageUsage = VK_IMAGE_USAGE_SAMPLED_BIT;
const VkImage colour_image = reinterpret_cast<VkImage>(1);
const VkImage motion_image = reinterpret_cast<VkImage>(2);
const VkImage depth_image = reinterpret_cast<VkImage>(3);
std::vector<ID3D12Resource*> producer_sources;
std::vector<VkImage> vk_uploads, vk_pads;
uint32_t depth_source_state;
std::array<uint8_t, 32> original_colour{}, fallback_colour{};

void CopyToBuffer(ID3D12GraphicsCommandList*, ID3D12Resource* source, D3D12_RESOURCE_STATES state,
                  ID3D12Resource* dest, const Footprint&, uint32_t w, uint32_t h) {
    assert(w == 1920 && h == 1080);
    producer_sources.push_back(source);
    if (dest == &depth_buffer) depth_source_state = state;
}

void VkCheck(VkResult r, const char*) { assert(r == VK_SUCCESS); }
VKAPI_ATTR VkResult VKAPI_CALL vkResetCommandBuffer(VkCommandBuffer, VkCommandBufferResetFlags) { return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkBeginCommandBuffer(VkCommandBuffer, const VkCommandBufferBeginInfo*) { return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkEndCommandBuffer(VkCommandBuffer) { return VK_SUCCESS; }
VKAPI_ATTR void VKAPI_CALL vkCmdCopyBuffer(VkCommandBuffer, VkBuffer src, VkBuffer dst, uint32_t count,
                                        const VkBufferCopy* region) {
    assert(src == reinterpret_cast<VkBuffer>(1) && dst == reinterpret_cast<VkBuffer>(2));
    assert(count == 1 && region->srcOffset == 0 && region->dstOffset == 0 && region->size == original_colour.size());
    std::memcpy(fallback_colour.data(), original_colour.data(), region->size);
}

struct Session {
    SelectedRuntime* runtime;
    Geometry geometry;
    MochizukiCompletion::PendingReset resetPending{0};
    std::atomic<uint32_t> depthRefused{0};
    std::mutex jobMutex;
    uint64_t jobGen = 0;
    Job job;
    Footprint colourFootprint, motionFootprint, depthFootprint;
    SharedBuffer input{&input_buffer, reinterpret_cast<VkBuffer>(1)}, output{nullptr, reinterpret_cast<VkBuffer>(2)};
    SharedBuffer motionBuffer{&motion_buffer}, depthBuffer{&depth_buffer};
    VkCommandBuffer fallbackCommands[1] {};
    bool fallbackCurrent[1] {};
#include "bridge_fallback.inc"
};

template<class F> int32_t Guard(Session*, F f) { return f(); }
int32_t Fail(int32_t status, const char*) { return status; }
#define MZ_HOLDS(s, Type, field) ((s)->struct_size >= offsetof(Type, field) + sizeof(Type::field))
#include "bridge_record_inputs.inc"

struct LemmySettings { bool interleaved=false;bool InterleavedOn()const{return interleaved;} };
ID3D12Resource* probe(Session* s, const LmxxfNrFrameInfo* info, bool renodx, Format mf, Geometry& g, UINT w, UINT h,LemmySettings lemmySet={}) {
#include "bridge_probe.inc"
}

void prepare(Session* s, const LmxxfNrFrameInfo* info, Geometry g, bool renodx,
             bool have_motion, bool enabled, bool apply_model,bool interleaved=false) {
    const LemmySettings lemmySet{interleaved};
    const bool ilDepth=renodx&&lemmySet.InterleavedOn();
    const Format mf{have_motion ? VK_FORMAT_R16G16_SFLOAT : VK_FORMAT_UNDEFINED};
    auto* motion = static_cast<ID3D12Resource*>(info->motion);
    const UINT motionW = 1920, motionH = 1080, w = 1920, h = 1080;
    const uint64_t previousFrameId=info->frame_id-1,previousFrameTick=100,now=100;
    auto* depth = probe(s, info, renodx, mf, g, w, h,lemmySet);
    Job next;
    next.colour = &colour;
    next.width = w;
    next.height = h;
    next.controls.enabled = enabled;
    next.controls.apply_model = apply_model;
#include "bridge_prepare.inc"
    next.state = LMXXF_NR_JOB_PREPARED;
    s->job = std::move(next);
    ++s->jobGen;
}

void Pad(VkCommandBuffer, VkImage image, uint32_t, uint32_t, uint32_t, uint32_t) {
    vk_pads.push_back(image);
}

nr::EngineFrame vulkan_depth(Session& s, bool image_available, bool padded) {
    const Job& job = s.job;
    const Image depthImage{image_available ? depth_image : nullptr};
    const VkFormat depthVk = VK_FORMAT_R32_SFLOAT;
    const Footprint& depthFootprint = s.depthFootprint;
    const SharedBuffer& depthBuffer = s.depthBuffer;
    const bool motion = job.motion && motion_image;
    const uint32_t w = job.width, h = job.height, W = w + (padded ? 128 : 0), H = h;
    VkCommandBuffer c{};
    const auto upload = [](const SharedBuffer& from, const Image& to, const Footprint&, uint32_t, uint32_t, bool) {
        assert(from.resource == &depth_buffer);
        vk_uploads.push_back(to.image);
    };
    const auto ready = [](VkImage image) { assert(image == depth_image); };
#include "bridge_upload.inc"
    nr::EngineFrame frame{};
    frame.colour.image = colour_image;
    if (motion) {
        frame.motion.image = motion_image;
#include "bridge_bind.inc"
    }
    return frame;
}

void check(Session& s, const char* scenario, bool copy_depth, bool padded = false, bool image_available = true) {
    producer_sources.clear();
    vk_uploads.clear();
    vk_pads.clear();
    depth_source_state = 0;
    ID3D12GraphicsCommandList command_list;
    assert(RecordInputs(&s, JobHandle(s.jobGen), &command_list) == LMXXF_NR_OK);
    std::vector<ID3D12Resource*> expected{&colour};
    if (s.job.motion) expected.push_back(&vectors);
    if (copy_depth) expected.push_back(&guide);
    if (producer_sources != expected) {
        std::fprintf(stderr, "%s: wrong D3D12 depth admission (expected %d)\n", scenario, int(copy_depth));
        std::exit(1);
    }
    assert(depth_source_state == (copy_depth ? 37u : 0u));
    assert(s.job.depthState == depth_source_state && s.job.depthInverted == copy_depth);
    const auto frame = vulkan_depth(s, image_available, padded);
    const bool bind_depth = copy_depth && image_available;
    assert(vk_uploads.size() == size_t(bind_depth));
    assert(vk_pads.size() == size_t(bind_depth && padded));
    assert(frame.colour.image == colour_image);
    assert(frame.motion.image == (s.job.motion ? motion_image : nullptr));
    assert(frame.depth.image == (bind_depth ? depth_image : nullptr));
    if (bind_depth) {
        assert(frame.depth_inverted && frame.depth.format == VK_FORMAT_R32_SFLOAT);
        assert(frame.depth.width == (padded ? 2048u : 1920u));
    }
}

int main() {
    SelectedRuntime reads_depth{false, false}, ignores_depth{true, false}, reno{false, true};
    Session s{&reads_depth};
    LmxxfNrFrameInfo info{};
    info.struct_size = sizeof info;
    info.motion = &vectors;
    info.depth = &guide;
    info.depth_state = 37;
    info.depth_inverted = 1;
    Geometry exact, bucket;
    bucket.bucketed = true;
    bucket.width = 2048;

    prepare(&s, &info, exact, false, true, true, true);
    check(s, "native runtime uses depth", true);
    s.runtime = &ignores_depth;
    prepare(&s, &info, bucket, false, true, true, true);
    check(s, "selected runtime ignores depth", false, true);
    // A pending build may want depth while the selected runtime ignores it,
    // or vice versa. Replacement takes effect on the next prepared job.
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "pending rebuild does not override active ignore-depth runtime", false);
    s.runtime = &reads_depth;
    prepare(&s, &info, bucket, false, true, true, true);
    check(s, "replacement restores depth and bucket padding", true, true);
    prepare(&s, &info, exact, false, true, true, false);
    check(s, "unapplied model still updates history", true);
    prepare(&s, &info, exact, false, true, false, true);
    check(s, "disabled model", false);
    prepare(&s, &info, exact, false, false, true, true);
    check(s, "no admitted motion", false);
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "missing Vulkan depth image", true, false, false);

    s.geometry.depthFormat = DXGI_FORMAT_D32_FLOAT;
    info.depth = nullptr;
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "absent depth and retained geometry", false);
    info.depth = &guide;
    info.struct_size = offsetof(LmxxfNrFrameInfo, depth);
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "legacy ABI and retained geometry", false);
    info.struct_size = sizeof info;
    guide.desc.Format = DXGI_FORMAT_UNSUPPORTED;
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "unsupported depth", false);
    guide.desc.Format = DXGI_FORMAT_D32_FLOAT;

    s.runtime = &reno;
    prepare(&s, &info, exact, true, true, true, true);
    check(s, "RenoDX request", false);
    prepare(&s, &info, exact, true, true, true, true,true);
    check(s, "RenoDX Interleaved requires current depth", true);
    prepare(&s, &info, exact, true, false, true, true,true);
    check(s, "RenoDX Interleaved without motion rejects depth", false);
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "selected RenoDX runtime while leaving the stage", false);

    for (size_t i = 0; i < original_colour.size(); ++i) original_colour[i] = uint8_t(i + 20);
    const size_t upload_count = vk_uploads.size(), pad_count = vk_pads.size();
    s.RecordFallback(0);
    assert(s.fallbackCurrent[0] && original_colour == fallback_colour);
    assert(vk_uploads.size() == upload_count && vk_pads.size() == pad_count);
    s.runtime = &reads_depth;
    prepare(&s, &info, exact, false, true, true, true);
    check(s, "native runtime after colour-only fallback", true);
    std::puts("PASS real depth probing, selected job admission, producer copies, Vulkan bind/pad and colour fallback");
}
