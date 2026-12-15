#pragma once
// Included in auto_reader.cpp's anonymous namespace. All three banks use
// the same ordinary device. The reader receives no bank selection.
struct TrioStep {
    unsigned group, slot, bank;
};

constexpr auto trioSchedule() {
    // Shuffle group IDs within each root, then shuffle each block of eight.
    // The fixed seed makes the order independent of the C++ library.
    unsigned seed=0x982bd671u;
    auto pick=[&seed](unsigned n) {
        seed^=seed<<13;
        seed^=seed>>17;
        seed^=seed<<5;
        return seed%n;
    };
    unsigned groups[32]{};
    for (unsigned i=0;i<32;++i) groups[i]=i;
    for (unsigned root=0;root<4;++root)
        for (unsigned n=8;n>1;--n)
            std::swap(groups[root+4*(n-1)],groups[root+4*pick(n)]);

    std::array<TrioStep,384> steps{};
    unsigned used=0;
    for (unsigned block=0;block<4;++block) {
        unsigned order[]{0,1,2,3,4,5,6,7};
        for (unsigned n=8;n>1;--n) std::swap(order[n-1],order[pick(n)]);
        for (const auto index:order) {
            const unsigned group=groups[8*block+index];
            // The two groups with the same root use reverse permutations
            // in every slot. Rotate the middle bank and alternate direction
            // so the last call of one slot never leads the next slot.
            for (unsigned slot=0;slot<4;++slot) {
                const unsigned middle=(block+group%4+slot)%3;
                const unsigned offset=1+((index/4)^(slot&1u));
                steps[used++]={group,slot,(middle+offset)%3};
                steps[used++]={group,slot,middle};
                steps[used++]={group,slot,(middle+3-offset)%3};
            }
        }
    }
    return steps;
}

constexpr auto trioSteps=trioSchedule();
constexpr bool balancedTrios() {
    bool seen[32]{};
    unsigned permutations[4][3][3]{}, positions[4][3][3]{};
    for (unsigned block=0;block<4;++block) {
        unsigned roots[4]{}, firstGroup[4][4][3]{};
        for (unsigned j=0;j<8;++j) {
            const unsigned base=block*96+j*12;
            const unsigned group=trioSteps[base].group;
            if (group>=32 || seen[group]) return false;
            seen[group]=true;
            const unsigned root=group%4;
            if (++roots[root]>2) return false;
            for (unsigned slot=0;slot<4;++slot) {
                const unsigned start=base+3*slot;
                unsigned mask=0;
                for (unsigned turn=0;turn<3;++turn) {
                    const auto s=trioSteps[start+turn];
                    if (s.group!=group || s.slot!=slot || s.bank>=3) return false;
                    mask|=1u<<s.bank;
                    ++positions[slot][turn][s.bank];
                    // Exact reversal balances every bank comparison per
                    // root, block and slot, even within the first 8 groups.
                    if (roots[root]==1) firstGroup[root][slot][turn]=s.bank;
                    else if (firstGroup[root][slot][2-turn]!=s.bank) return false;
                }
                if (mask!=7) return false;
                const unsigned first=trioSteps[start].bank;
                const unsigned middle=trioSteps[start+1].bank;
                if (slot && (first==trioSteps[start-1].bank ||
                             middle==trioSteps[start-2].bank)) return false;
                ++permutations[slot][first][middle];
            }
        }
    }
    for (unsigned slot=0;slot<4;++slot)
        for (unsigned a=0;a<3;++a)
            for (unsigned b=0;b<3;++b) {
                const unsigned n=permutations[slot][a][b];
                if (a!=b && (n<5 || n>6)) return false;
                if (positions[slot][a][b]<10 || positions[slot][a][b]>12) return false;
            }
    return true;
}
static_assert(trioSteps.size()==3*N && balancedTrios());

int measure(ID3D12Device* device, ID3D12DeviceStatistics* stats, const Snapshot first) {
    constexpr unsigned count=static_cast<unsigned>(trioSteps.size());
    auto states=std::make_unique<Case[]>(count);
    std::array<ComPtr<ID3D12PipelineState>,count> objects;
    std::array<Snapshot,count> observations{};
    std::array<double,count> microseconds{};
    for (unsigned i=0;i<count;++i) {
        const auto s=trioSteps[i];
        make_paired(states[i],s.group+32*s.bank,s.slot,device);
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
        const auto s=trioSteps[i];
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
        std::printf("KIT TRIO seq=%u group=%u slot=%u bank=%u us=%.3f registered=%d"
                    " made=%lld miss=%lld total=%lld unknown=%lld valid=%d\n",
                    i,s.group,s.slot,s.bank,microseconds[i],int(now.registered),
                    made,miss,total,unknown,int(valid));
        previous=now;
    }
    std::printf("KIT TRIPLES calls=%u groups=32 stable=%d conflicts=%u\n",count,int(stable),conflicts);
    return stable ? measured : inconclusive;
}
