#pragma once
#include "MochizukiNativeApi.h"
#include <atomic>
#include <mutex>
#include <utility>

namespace mochi::native {
enum class State : uint32_t {
    Uninitialized = MOCHI_NATIVE_UNINITIALIZED, Idle = MOCHI_NATIVE_IDLE, Active = MOCHI_NATIVE_ACTIVE,
    Draining = MOCHI_NATIVE_DRAINING, Drained = MOCHI_NATIVE_DRAINED,
    Quarantined = MOCHI_NATIVE_STATE_QUARANTINED, Failed = MOCHI_NATIVE_STATE_FAILED
};
enum class Reason : uint32_t {
    None = MOCHI_NATIVE_REASON_NONE, NotInitialized = MOCHI_NATIVE_REASON_NOT_INITIALIZED,
    Callbacks = MOCHI_NATIVE_REASON_CALLBACKS, GpuTickets = MOCHI_NATIVE_REASON_GPU_TICKETS,
    PendingTails = MOCHI_NATIVE_REASON_PENDING_TAILS, BuildWorkers = MOCHI_NATIVE_REASON_BUILD_WORKERS,
    GpuCompletionUnknown = MOCHI_NATIVE_REASON_GPU_COMPLETION_UNKNOWN, Hooks = MOCHI_NATIVE_REASON_HOOKS,
    StateContract = MOCHI_NATIVE_REASON_STATE_CONTRACT, StaleEpoch = MOCHI_NATIVE_REASON_STALE_EPOCH,
    Internal = MOCHI_NATIVE_REASON_INTERNAL, ProviderLifetime = MOCHI_NATIVE_REASON_PROVIDER_LIFETIME
};
struct GateSnapshot {
    State state = State::Uninitialized;
    Reason reason = Reason::NotInitialized;
    uint64_t epoch = 0, admitted = 0, inflight = 0, tails = 0, tickets = 0, workers = 0;
};
class AdmissionGate {
    std::mutex mutex_;
    GateSnapshot data_;
    std::atomic<bool> accepting_{false};
    int (MOCHI_NATIVE_CALL* host_admit_)(void*, uint64_t) = nullptr;
    void* host_user_ = nullptr;
    inline static thread_local AdmissionGate* local_ = nullptr;
    inline static thread_local unsigned depth_ = 0;
    void release() {
        if (--depth_) return;
        local_ = nullptr;
        std::lock_guard<std::mutex> lock(mutex_);
        --data_.inflight;
    }
    bool finish_locked(uint64_t tails, uint64_t tickets, uint64_t workers) {
        data_.tails = tails; data_.tickets = tickets; data_.workers = workers;
        if (data_.state == State::Drained) return !tails && !tickets && !workers && !data_.inflight;
        if (data_.state != State::Draining) return false;
        data_.reason = data_.inflight ? Reason::Callbacks : tails ? Reason::PendingTails :
                       tickets ? Reason::GpuTickets : workers ? Reason::BuildWorkers : Reason::None;
        if (data_.reason != Reason::None) return false;
        data_.state = State::Drained; return true;
    }
public:
    void configure(int (MOCHI_NATIVE_CALL* check)(void*, uint64_t), void* user) {
        std::lock_guard<std::mutex> lock(mutex_); host_admit_ = check; host_user_ = user;
    }
    class Lease {
        AdmissionGate* gate_ = nullptr;
        friend class AdmissionGate;
        explicit Lease(AdmissionGate* g) : gate_(g) {}
    public:
        Lease() = default;
        Lease(const Lease&) = delete;
        Lease& operator=(const Lease&) = delete;
        Lease(Lease&& o) noexcept : gate_(std::exchange(o.gate_, nullptr)) {}
        Lease& operator=(Lease&& o) noexcept {
            if (gate_) gate_->release();
            gate_ = std::exchange(o.gate_, nullptr); return *this;
        }
        ~Lease() { if (gate_) gate_->release(); }
        explicit operator bool() const { return gate_ != nullptr; }
    };
    class DrainGuard {
        AdmissionGate* gate_;
        std::unique_lock<std::mutex> lock_;
        friend class AdmissionGate;
        explicit DrainGuard(AdmissionGate* gate) : gate_(gate), lock_(gate->mutex_, std::try_to_lock) {
            if (lock_.owns_lock() && (gate_->data_.state != State::Draining || gate_->data_.inflight)) lock_.unlock();
        }
    public:
        explicit operator bool() const { return lock_.owns_lock(); }
        bool finish(uint64_t tails, uint64_t tickets, uint64_t workers) {
            return lock_.owns_lock() && gate_->finish_locked(tails, tickets, workers);
        }
        void reason(Reason reason) { if (lock_.owns_lock()) gate_->data_.reason = reason; }
        void quarantine(Reason reason) {
            if (!lock_.owns_lock()) return;
            gate_->accepting_.store(false, std::memory_order_release);
            gate_->data_.state = State::Quarantined; gate_->data_.reason = reason;
        }
    };
    // Serializes the nonblocking drain inspection against accepted continuations.
    // It never waits for a callback/GPU; a busy gate makes this poll try again later.
    DrainGuard lock_drain() { return DrainGuard(this); }
    bool initialize() {
        std::lock_guard<std::mutex> lock(mutex_);
        if (data_.state == State::Uninitialized) { data_.state = State::Idle; data_.reason = Reason::None; }
        return data_.state != State::Failed;
    }
    Lease acquire() {
        if (local_ == this && depth_) { ++depth_; return Lease(this); }
        if (!accepting_.load(std::memory_order_acquire)) return {};
        std::lock_guard<std::mutex> lock(mutex_);
        if (data_.state != State::Active || local_) return {};
        if (host_admit_ && !host_admit_(host_user_, data_.epoch)) return {};
        ++data_.admitted; ++data_.inflight; local_ = this; depth_ = 1;
        return Lease(this);
    }
    // Internal completion path for a retained job accepted by this epoch before Stop.
    // The caller must own that queued obligation. This cannot create a fresh request.
    Lease continue_work(uint64_t epoch) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (epoch != data_.epoch || (data_.state != State::Active && data_.state != State::Draining)) return {};
        if (local_ == this && depth_) { ++depth_; return Lease(this); }
        if (local_) return {};
        ++data_.inflight; local_ = this; depth_ = 1;
        return Lease(this);
    }
    bool resume(uint64_t epoch) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (data_.state == State::Active && data_.epoch == epoch) return true;
        if ((data_.state != State::Idle && data_.state != State::Drained) || epoch <= data_.epoch ||
            data_.inflight || data_.tails || data_.tickets || data_.workers) return false;
        data_.epoch = epoch; data_.state = State::Active; data_.reason = Reason::None;
        accepting_.store(true, std::memory_order_release); return true;
    }
    bool stop(uint64_t epoch) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (epoch != data_.epoch) return false;
        if (data_.state == State::Draining || data_.state == State::Drained) return true;
        if (data_.state != State::Active) return false;
        accepting_.store(false, std::memory_order_release);
        data_.state = State::Draining; data_.reason = Reason::Callbacks; return true;
    }
    bool finish_drain(uint64_t tails, uint64_t tickets, uint64_t workers) {
        std::lock_guard<std::mutex> lock(mutex_);
        return finish_locked(tails, tickets, workers);
    }
    void quarantine(Reason reason) {
        std::lock_guard<std::mutex> lock(mutex_);
        accepting_.store(false, std::memory_order_release);
        data_.state = State::Quarantined; data_.reason = reason;
    }
    void set_reason(Reason reason) { std::lock_guard<std::mutex> lock(mutex_); data_.reason = reason; }
    GateSnapshot snapshot() { std::lock_guard<std::mutex> lock(mutex_); return data_; }
    bool owns_thread() const { return local_ == this && depth_ != 0; }
};
} // namespace mochi::native
