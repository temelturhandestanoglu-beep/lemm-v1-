// WARP-only. Verify complete bytecode against an independent reference
// baked into this temporary executable before creating any D3D device.
#define ENGINE_SCENE_FIXTURE
#include "pipeline_warp.cpp"
#include "record_pins.h"

struct Programs {
    unsigned count=0, mask=0;
    std::array<unsigned,4> order{};
    std::array<std::vector<unsigned char>,4> input;

    bool receive() {
        if (_setmode(_fileno(stdin),_O_BINARY)==-1 ||
            std::fread(&count,4,1,stdin)!=1 || count>4) return false;
        for (unsigned j=0;j<count;++j) {
            unsigned i=0,n=0;
            if (std::fread(&i,4,1,stdin)!=1 || std::fread(&n,4,1,stdin)!=1 ||
                i>=4 || (mask & (1u<<i)) || n!=trusted[i].BytecodeLength) return false;
            auto& v=input[i];
            v.resize(n);
            if (std::fread(v.data(),1,n,stdin)!=n ||
                std::memcmp(v.data(),trusted[i].pShaderBytecode,n)) return false;
            order[j]=i;
            mask|=1u<<i;
        }
        return std::fgetc(stdin)==EOF && !std::ferror(stdin);
    }
};

static long long elapsed(Clock::time_point t) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
}

int main() try {
    Programs programs;
    if (!programs.receive()) {
        std::puts("RECORD REJECT");
        return 2;
    }
    Lab lab;
    auto create=[&](D3D12_SHADER_BYTECODE bytecode) {
        D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
        desc.pRootSignature=lab.root.Get();
        desc.CS=bytecode;
        State pso;
        check(lab.d->CreateComputePipelineState(&desc,IID_PPV_ARGS(&pso)));
        return pso;
    };
    // The record contributes the order and the bytes that create each PSO.
    // Distinct states are requested once each. No repeated-frame shortcuts.
    std::array<State,4> ready{},live{};
    const auto start=Clock::now();
    for (unsigned j=0;j<programs.count;++j) {
        const auto i=programs.order[j];
        const auto& blob=programs.input[i];
        ready[i]=create({blob.data(),blob.size()});
    }
    const auto prep=elapsed(start);
    Stats stats;
    check(lab.allocator->Reset());
    check(lab.list->Reset(lab.allocator.Get(),nullptr));
    long long request=0;
    for (unsigned i:{2u,0u,3u,1u}) {
        const auto t=Clock::now();
        if (ready[i]) {
            live[i]=std::move(ready[i]);
            ++stats.hits;
        } else {
            // Missing rows use exactly the same SM6 program as the direct arm.
            live[i]=create(trusted[i]);
            ++stats.creates;
        }
        request+=elapsed(t);
        lab.issue(Recipe{8+i},live[i]);
    }
    lab.verify(stats,0xf00u);
    require(stats.hits==programs.count && stats.values==4,"unexpected PSO coverage");
    std::printf("RECORD OK prepared_mask=%u hits=%u fallback=%u verified=%u prep_ns=%lld request_ns=%lld\n",
                programs.mask,stats.hits,stats.creates,stats.values,prep,request);
    return 0;
} catch (const std::exception& e) {
    std::printf("RECORD FAIL %s\n",e.what());
    return 1;
}
