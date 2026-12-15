#pragma once
// Adapter for an isolated, unmodified SCSKiller reader. Built from pinned
// excerpts in reference.inc. See NOTICE and upstream.py for attribution.
#include "records.h"
#include <algorithm>
#include <deque>
#include <set>
#include <string_view>
#include <utility>

namespace upstream_reader {
// Reader::sh uses string views backed by the current synthetic fixture.
// Only these two names connect the original reader to the test harness.
inline thread_local std::map<asd_gc::Key, std::string_view> g_blob_bytes;
#include "reference.inc"

struct Session;
inline thread_local Session* active = nullptr;
struct Session {
    ID3D12Device2* device;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    explicit Session(ID3D12Device2* dev) : device(dev) {
        if (!dev || active) throw std::runtime_error("upstream: invalid WARP session");
        active = this;
    }
    ~Session() { g_blob_bytes.clear(); active = nullptr; }
    Session(const Session&) = delete;
    Session& operator=(const Session&) = delete;
};

inline void check_hr(HRESULT hr, const char* api) {
    if (FAILED(hr)) {
        char msg[128];
        std::snprintf(msg, sizeof(msg), "upstream: %s hr=0x%08lX", api, static_cast<unsigned long>(hr));
        throw std::runtime_error(msg);
    }
}

static ID3D12RootSignature* warm_rootsig(const Hash& h) {
    const auto blob = g_blob_bytes.find(h);
    if (!active || active->root.Get() || blob == g_blob_bytes.end()) return nullptr;
    check_hr(active->device->CreateRootSignature(0, blob->second.data(), blob->second.size(),
             IID_PPV_ARGS(active->root.GetAddressOf())), "CreateRootSignature");
    return active->root.Get();
}

// Independent outer framing. The upstream Reader receives only a PSO payload.
// The input is exclusively the lab's own synthetic fixtures, never an external DB.
inline std::pair<char, std::string> unpack(const asd_gc::Buffer& wire) {
    std::span<const unsigned char> rest{wire};
    while (rest.size() >= 5) {
        const char tag = static_cast<char>(rest[0]);
        uint32_t len;
        std::memcpy(&len, rest.data() + 1, sizeof(len));
        rest = rest.subspan(5);
        if (len > rest.size()) throw std::runtime_error("upstream: truncated frame");
        auto body = rest.first(len);
        rest = rest.subspan(len);
        if (tag != 'B') {
            if ((tag != 'G' && tag != 'C' && tag != 'S') || !rest.empty())
                throw std::runtime_error("upstream: expected one final G, C or S");
            return {tag, std::string(reinterpret_cast<const char*>(body.data()), body.size())};
        }
        Hash id{};
        if (body.size() <= id.size()) throw std::runtime_error("upstream: short blob");
        std::memcpy(id.data(), body.data(), id.size());
        body = body.subspan(id.size());
        if (id != asd_gc::key(body)) throw std::runtime_error("upstream: B SHA-1 mismatch");
        std::string_view bytes(reinterpret_cast<const char*>(body.data()), body.size());
        auto [it, fresh] = g_blob_bytes.emplace(id, bytes);
        if (!fresh && it->second != bytes) throw std::runtime_error("upstream: conflicting blobs");
    }
    throw std::runtime_error("upstream: missing pipeline frame");
}

// Exclude pointer-bearing cached data and stream output from our stream subset.
inline void validate_stream(const D3D12_PIPELINE_STATE_STREAM_DESC& d) {
    auto base = static_cast<const unsigned char*>(d.pPipelineStateSubobjectStream);
    size_t pos = 0;
    while (pos < d.SizeInBytes) {
        uint32_t t;
        if (d.SizeInBytes - pos < sizeof(t)) throw std::runtime_error("upstream: short subobject");
        std::memcpy(&t, base + pos, sizeof(t));
        Sub s{};
        if (!sub_info(t, s) || t == D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CACHED_PSO ||
            t == D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_STREAM_OUTPUT)
            throw std::runtime_error("upstream: excluded stream subobject");
        pos = align(align(pos + sizeof(t), s.align) + s.size, sizeof(void*));
    }
    if (pos != d.SizeInBytes) throw std::runtime_error("upstream: stream boundary");
}

inline void create(ID3D12Device2* dev, const asd_gc::Buffer& wire) {
    Session session(dev);
    auto [tag, payload] = unpack(wire);
    Reader r{payload};
    D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
    D3D12_COMPUTE_PIPELINE_STATE_DESC c{};
    D3D12_PIPELINE_STATE_STREAM_DESC stream{};
    std::vector<uint64_t> storage;
    if (tag == 'G') io_gfx(r, g);
    else if (tag == 'C') io_cs(r, c);
    else stream = read_stream(r, storage);
    if (!r.ok) throw std::runtime_error(std::string("upstream: ") + r.why);
    if (r.pos != payload.size()) throw std::runtime_error("upstream: unread payload bytes");
    if (!session.root.Get() || r.tup.empty() || g.StreamOutput.NumEntries)
        throw std::runtime_error("upstream: unsupported synthetic PSO");
    std::set<Hash> used{r.rsh};
    for (const auto& stage : r.tup) used.insert(stage.second);
    if (used.size() != g_blob_bytes.size()) throw std::runtime_error("upstream: unused blob");
    Microsoft::WRL::ComPtr<ID3D12PipelineState> pso;
    if (tag == 'C') check_hr(dev->CreateComputePipelineState(&c, IID_PPV_ARGS(&pso)), "CreateComputePipelineState");
    else if (tag == 'G') check_hr(dev->CreateGraphicsPipelineState(&g, IID_PPV_ARGS(&pso)), "CreateGraphicsPipelineState");
    else {
        validate_stream(stream);
        check_hr(dev->CreatePipelineState(&stream, IID_PPV_ARGS(&pso)), "CreatePipelineState");
    }
    if (!pso.Get()) throw std::runtime_error("upstream: no pipeline returned");
}
} // namespace upstream_reader

inline void upstream_create(ID3D12Device2* dev, const asd_gc::Buffer& wire) {
    upstream_reader::create(dev, wire);
}
