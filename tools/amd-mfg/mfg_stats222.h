#pragma once
#include <atomic>
#include <cstdint>

namespace mfg {
// Private ABI, DLL-lifetime monotonic counts. No allocations, locks, additional clock reads,
// GPU queries or waits in the dispatch, proxy or presentation threads.
class Stats222 {
    static_assert(std::atomic<uint64_t>::is_always_lock_free, "64-bit counters required");
    enum Index : unsigned {
        Groups, RequestedGen, QueuedGen, DispatchFailed,
        PairedOk, FirstOk, ExtraOk, Failed, Occluded, OtherStatus, Skipped,
        ProxyOk, ProxyNotOk, ProxyTicks, ProxyTimed, SingleOk, Count
    };
    alignas(64) std::atomic<uint64_t> data[Count]{};
    // Low 16 bits count writers of multi-field events. Upper 48 bits form a revision.
    // The reader never spins. Independent, single-bucket outcomes need no guard.
    alignas(64) std::atomic<uint64_t> state{0};
    struct Update {
        std::atomic<uint64_t>& s;
        explicit Update(std::atomic<uint64_t>& value) : s(value) {
            s.fetch_add(65537, std::memory_order_acq_rel);
        }
        ~Update() { s.fetch_sub(1, std::memory_order_release); }
    };
    void add(Index i, uint64_t n = 1) { data[i].fetch_add(n, std::memory_order_relaxed); }

public:
    void dispatch(int requested, int accepted, uint32_t result) {
        Update guard(state);
        add(Groups);
        if (requested > 1) add(RequestedGen, uint64_t(requested - 1));
        if (result != 0) add(DispatchFailed);
        else if (accepted > 1) add(QueuedGen, uint64_t(accepted - 1));
    }

    void proxy(int32_t result, int64_t before, int64_t after) {
        Update guard(state);
        add(result == 0 ? ProxyOk : ProxyNotOk);
        if (before > 0 && after >= before) {
            add(ProxyTicks, uint64_t(after - before));
            add(ProxyTimed);
        }
    }

    class Present {
        bool active = false, generated = false, single = false;
        int extra = 0, calls = 0;
        Stats222& owner;

    public:
        explicit Present(Stats222& target) : owner(target) {}
        void begin(bool gen, int mult, int extras) {
            active = true;
            generated = gen;
            single = mult == 1;
            extra = gen ? extras : 0;
        }
        void result(int32_t hr) {
            if (!active) return; // probes, other swapchains, reentry and teardown bypasses
            ++calls;
            if (hr < 0) owner.add(Failed);
            else if (hr == 0x087a0001) owner.add(Occluded); // DXGI_STATUS_OCCLUDED
            else if (hr != 0) owner.add(OtherStatus);
            else if (!generated) owner.add(single ? SingleOk : PairedOk);
            else owner.add(calls == 1 ? FirstOk : ExtraOk);
        }
        ~Present() {
            // A copied texture, failed Present or missing ring is not a successful extra frame.
            if (active && calls < 1 + extra) owner.add(Skipped, uint64_t(1 + extra - calls));
        }
    };

    unsigned read(uint64_t* out, unsigned count) const {
        if (!out || count != Count) return 0;
        const uint64_t epoch = state.load(std::memory_order_acquire);
        if (epoch & 65535u) return 0;
        uint64_t snapshot[Count];
        for (unsigned i = 0; i < Count; ++i) snapshot[i] = data[i].load(std::memory_order_relaxed);
        std::atomic_thread_fence(std::memory_order_acquire);
        if (state.load(std::memory_order_relaxed) != epoch) return 0;
        for (unsigned i = 0; i < Count; ++i) out[i] = snapshot[i];
        return Count;
    }
};
static Stats222 stats222;
} // namespace mfg
