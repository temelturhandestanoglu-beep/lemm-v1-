#pragma once
// Only our own freshly sealed 88-row SDK database, copied to scratch.
// Use the writer's explicit P<n> group, never the database enumeration order.
namespace aa {
class ReplayImages {
    using Blob = std::vector<unsigned char>;
    Draw draw;
    ID3D12Device2* device;
    ComPtr<ID3D12StateObjectDatabase1> db;
    std::array<Blob,88> keys;
    std::array<unsigned,11> mapping{};
    std::array<bool,88> seen{};
    std::ofstream pixels;
    unsigned count = 0;
    bool valid = true;

    static BOOL __stdcall index(const D3D12_DATABASE_GROUP_KEY* groups,
                                const UINT* versions, UINT n,
                                const D3D12_DATABASE_PIPELINE_STATE_KEY* key, void* ctx) {
        auto& r = *static_cast<ReplayImages*>(ctx);
        try {
            asd_gc::require(n == 1 && groups && versions && *versions == 1 &&
                            groups->pKey && groups->KeySize >= 2 && groups->KeySize <= 3 &&
                            key && key->pKey && key->KeySize && key->KeySize <= 128,
                            "AA database entry");
            std::string label(static_cast<const char*>(groups->pKey), groups->KeySize);
            unsigned slot = std::stoul(label.substr(1));
            asd_gc::require(slot < r.keys.size() && "P"+std::to_string(slot) == label &&
                            r.keys[slot].empty(), "AA duplicate or invalid slot");
            auto start = static_cast<const unsigned char*>(key->pKey);
            r.keys[slot].assign(start, start+key->KeySize);
            return TRUE;
        } catch (const std::exception& err) {
            std::printf("AA group index error: %s groups=%u\n",err.what(), n);
            r.valid = false;
            return FALSE;
        }
    }

    struct Lookup {
        ID3D12Device2* device;
        ComPtr<ID3D12PipelineState> state;
        unsigned calls = 0;
        HRESULT status = E_FAIL;
    };

    static void __stdcall recreate(const D3D12_DATABASE_GROUP_KEY*, const UINT*, UINT,
                                   const D3D12_DATABASE_PIPELINE_STATE_KEY*,
                                   const D3D12_PIPELINE_STATE_STREAM_DESC* desc, void* ctx) {
        auto& found = *static_cast<Lookup*>(ctx);
        if (++found.calls != 1 || !desc) return;
        found.status = found.device->CreatePipelineState(desc, IID_PPV_ARGS(&found.state));
    }

public:
    ReplayImages(ID3D12Device2* d, ID3D12RootSignature* root, bool alternate)
        : draw(d, root, alternate), device(d), pixels("aa-images.bin", std::ios::binary) {
        auto base = open_db("aa-images.sodb",false);
        require_ok("AA database", base.As(&db));
        require_ok("AA enumerate groups", db->EnumeratePipelineStates(index,this));
        asd_gc::require(valid && std::all_of(keys.begin(),keys.end(),[](const Blob& b){return !b.empty();}),
                        "AA incomplete group map");
        std::ifstream file("aa-slots.txt");
        std::array<bool,11> unique{};
        for (auto& slot : mapping) {
            asd_gc::require((file >> slot) && slot < 11 && !unique[slot], "AA effect order");
            unique[slot] = true;
        }
        std::string extra;
        asd_gc::require(!(file >> extra), "AA excess mappings");
    }

    void compare(ID3D12PipelineState* direct, unsigned effect, unsigned m,
                 DXGI_FORMAT fmt, unsigned samples) {
        unsigned slot = 11*m + mapping.at(effect);
        asd_gc::require(!seen.at(slot), "AA duplicate draw");
        auto& id = keys.at(slot);
        D3D12_DATABASE_PIPELINE_STATE_KEY k{id.data(), asd_gc::narrow(id.size())};
        Lookup found{device, {}};
        require_ok("AA find state",db->FindPipelineStateDesc1(nullptr,&k,
                   D3D12_FIND_PIPELINE_STATE_DESC_FLAG_NO_GROUPS,recreate,nullptr,nullptr,&found));
        require_ok("AA rebuild",found.status);
        asd_gc::require(found.calls == 1 && found.state.Get(), "AA missing PSO");
        const auto a = draw.pixels(direct,effect,fmt,samples);
        const auto b = draw.pixels(found.state.Get(),effect,fmt,samples);
        if (a.empty() || a != b) {
            std::printf("AA mismatch mode=%u effect=%u slot=%u\n",m,effect,slot);
            throw std::runtime_error("AA readback mismatch");
        }
        pixels.write(reinterpret_cast<const char*>(a.data()),a.size());
        pixels.write(reinterpret_cast<const char*>(b.data()),b.size());
        seen[slot] = true;
        ++count;
    }

    void finish() {
        pixels.close();
        asd_gc::require(count == 88 && pixels.good(), "AA incomplete draw set");
        std::printf("AA DRAW pairs=%u calls=%u mismatch=0\n",count,count*2);
    }
};
} // namespace aa
