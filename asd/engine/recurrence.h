#pragma once
#include <array>
#include <algorithm>

namespace EngineLab {
// Masks are fixture-local roles within a pinned region catalog, not handles
// or full PSO identities. No PSO or bytecode is reused across regions.
class Recurrence {
    std::array<unsigned,12> h{};
    unsigned n=0,bad=0,skip=0;
public:
    void observe(unsigned completed) noexcept {
        if(n==h.size()) {
            std::move(h.begin()+1,h.end(),h.begin());
            --n;
        }
        h[n++]=completed;
    }
    unsigned predict(unsigned cold,bool fallback=false) const noexcept {
        if(n<2) return cold;
        for(unsigned p=1;p<=n/2;++p)
            if(std::equal(h.begin()+n-p,h.begin()+n,h.begin()+n-2*p))
                return h[n-p];
        return fallback?cold:(h[n-1]&h[n-2]&(n>=3?h[n-3]:~0u));
    }
    bool allowed() noexcept {
        if(!skip) return true;
        --skip;
        return false;
    }
    void end(unsigned issued,unsigned hits,unsigned late) noexcept {
        bad=(!issued || 2*hits<issued)?bad+1:0;
        if(late || bad>=2) { skip=3; bad=0; }
    }
};
} // namespace EngineLab
