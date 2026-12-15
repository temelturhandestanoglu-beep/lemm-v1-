#pragma once
// Included inside the reader's anonymous namespace. Neither arm selects a
// cache. Both use the same device and the same ordinary PSO creation call.
struct PairStep {
    unsigned group, slot, arm;
};

constexpr auto pairSchedule() {
    // Fixed shuffle, independent of library-specific RNG distributions.
    // Each block of eight groups has one of each (root, leading arm).
    unsigned seed = 0x982bd671u;
    auto pick = [&seed](unsigned count) {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return seed % count;
    };
    std::array<unsigned,32> groups{};
    for (unsigned i=0;i<32;++i) groups[i]=i;
    for (unsigned root=0;root<4;++root)
        for (unsigned n=8;n>1;--n)
            std::swap(groups[root+4*(n-1)],groups[root+4*pick(n)]);

    std::array<PairStep,256> steps{};
    unsigned used=0;
    for (unsigned block=0;block<4;++block) {
        std::array<unsigned,8> order{0,1,2,3,4,5,6,7};
        for (unsigned n=8;n>1;--n) std::swap(order[n-1],order[pick(n)]);
        for (const auto index:order) {
            const unsigned group=groups[8*block+index];
            // Compare the two first-use calls adjacently. Reverse the
            // leading arm in each subsequent matched pair of variants.
            for (unsigned slot=0;slot<4;++slot)
                for (unsigned turn=0;turn<2;++turn)
                    steps[used++]={group,slot,(index/4) ^ (slot&1u) ^ turn};
        }
    }
    return steps;
}

constexpr auto pairSteps=pairSchedule();
constexpr bool balancedPairs() {
    std::array<bool,32> seen{};
    for (unsigned block=0;block<4;++block) {
        std::array<bool,8> starts{};
        for (unsigned j=0;j<8;++j) {
            const unsigned base=block*64+j*8;
            const auto start=pairSteps[base];
            if (start.group>=32 || start.arm>=2 || seen[start.group]) return false;
            seen[start.group]=true;
            const unsigned index=start.group%4+4*start.arm;
            if (starts[index]) return false;
            starts[index]=true;
            for (unsigned k=0;k<8;++k) {
                const auto s=pairSteps[base+k];
                if (s.group!=start.group || s.slot!=k/2 ||
                    s.arm!=(start.arm ^ (s.slot&1u) ^ (k&1u))) return false;
            }
        }
    }
    return true;
}
static_assert(balancedPairs() && pairSteps.size()==2*N);

int measure(ID3D12Device* device, ID3D12DeviceStatistics* stats, const Snapshot first) {
    constexpr unsigned count=static_cast<unsigned>(pairSteps.size());
    auto states=std::make_unique<Case[]>(count);
    std::array<ComPtr<ID3D12PipelineState>,count> objects;
    std::array<Snapshot,count> observations{};
    std::array<double,count> microseconds{};
    for (unsigned i=0;i<count;++i) {
        const auto s=pairSteps[i];
        make_paired(states[i],s.group+32*s.arm,s.slot,device);
    }
    LARGE_INTEGER freq{};
    if (!QueryPerformanceFrequency(&freq) || freq.QuadPart<=0) return failed;
    Stats ready{};
    if (!ok("ReadyStatistics",stats->GetStateObjectStatistics(&ready))) return inconclusive;
    // No successful-call logging, file reads or root creation inside this loop.
    for (unsigned i=0;i<count;++i) {
        LARGE_INTEGER a{},b{};
        if (!QueryPerformanceCounter(&a)) return failed;
        const HRESULT hr=device->CreateGraphicsPipelineState(&states[i].g,IID_PPV_ARGS(&objects[i]));
        if (!QueryPerformanceCounter(&b) || b.QuadPart<a.QuadPart) return failed;
        if (hr!=S_OK || !objects[i]) {
            std::printf("KIT PSO index=%u hr=0x%08lX\n",i,static_cast<unsigned long>(hr));
            return failed;
        }
        microseconds[i]=1.0e6*double(b.QuadPart-a.QuadPart)/double(freq.QuadPart);
        Stats raw{};
        const HRESULT read=stats->GetStateObjectStatistics(&raw);
        if (read!=S_OK) {
            ok("PerObjectStatistics",read);
            return inconclusive;
        }
        observations[i]=snapshot(raw);
    }
    Stats after{},later{};
    if (!ok("FinalStatistics",stats->GetStateObjectStatistics(&after))) return inconclusive;
    Sleep(15);
    if (!ok("DelayedStatistics",stats->GetStateObjectStatistics(&later))) return inconclusive;
    showStats("after",after);
    showStats("delayed",later);

    auto previous=snapshot(ready);
    bool stable=previous==first && observations.back()==snapshot(after) && snapshot(after)==snapshot(later);
    unsigned conflicts=0;
    for (unsigned i=0;i<count;++i) {
        const auto s=pairSteps[i];
        const auto now=observations[i];
        const auto made=static_cast<long long>(now.created)-previous.created;
        const auto miss=static_cast<long long>(now.miss)-previous.miss;
        const auto total=static_cast<long long>(now.total)-previous.total;
        const auto unknown=static_cast<long long>(now.unknown)-previous.unknown;
        const bool valid=previous.validStep(now);
        if (!valid) ++conflicts;
        // Aligned samples can still violate the documented subset relation.
        // Preserve them verbatim, never convert them into a hit ratio.
        if (now.registered!=first.registered || made!=1 || miss<0 || miss>1 ||
            total<0 || total>1 || unknown<0 || unknown>1) stable=false;
        std::printf("KIT PAIR seq=%u group=%u slot=%u arm=%u us=%.3f registered=%d"
                    " made=%lld miss=%lld total=%lld unknown=%lld valid=%d\n",
                    i,s.group,s.slot,s.arm,microseconds[i],int(now.registered),
                    made,miss,total,unknown,int(valid));
        previous=now;
    }
    std::printf("KIT PAIRED calls=%u groups=32 stable=%d conflicts=%u\n",count,int(stable),conflicts);
    return stable ? measured : inconclusive;
}
