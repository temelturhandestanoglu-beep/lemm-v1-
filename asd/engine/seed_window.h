#pragma once
#include "cpu.h"

namespace EngineLab::Cpu {
// A single owner calls claim just before starting work, never on Present.
// One window per immutable ordered list and device generation (max 32).
// A failed, cancelled or late job is not retried by this speculative path.
class SeedWindow {
    Governor governor;
    Tick stamp=0;
    unsigned issued=0,spent=0;
public:
    void update(Reading r) noexcept {
        governor.update(r);
        stamp=r.ms;
        spent=0;
    }
    unsigned claim(Tick now,unsigned approved,unsigned owned,unsigned pending,
                   bool memoryOk) noexcept {
        if(!memoryOk || now<stamp || spent>=governor.quota(now)) return 0;
        const auto ready=remaining(approved,owned,pending|issued);
        if(!ready) return 0;
        const unsigned next=1u<<std::countr_zero(ready);
        issued|=next;
        ++spent;
        return next;
    }
};
} // namespace EngineLab::Cpu
