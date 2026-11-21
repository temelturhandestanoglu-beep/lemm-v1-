#ifndef NR_IDLE_W1_EXPORT_BOUNDARY_H
#define NR_IDLE_W1_EXPORT_BOUNDARY_H

#include <atomic>
#include <chrono>
#include <thread>

// A single worker can be permitted only after publishing its arrival. Both
// waits can cancel the rendezvous, and cancellation cannot be reversed.
class ExportBoundary {
    enum class State { BeforeEntry, AtEntry, Permitted, Cancelled };
    std::atomic<State> state{State::BeforeEntry};

    bool WaitFor(State target,std::chrono::milliseconds timeout) noexcept {
        const auto deadline=std::chrono::steady_clock::now()+timeout;
        for(;;) {
            const auto current=state.load();
            if(current==target) return true;
            if(current==State::Cancelled) return false;
            if(std::chrono::steady_clock::now()>=deadline) {
                Cancel();
                return state.load()==target;
            }
            try {
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            } catch(...) {
                Cancel();
                return false;
            }
        }
    }

public:
    bool AwaitPermission(std::chrono::milliseconds timeout) noexcept {
        auto expected=State::BeforeEntry;
        return state.compare_exchange_strong(expected,State::AtEntry) && WaitFor(State::Permitted,timeout);
    }
    bool WaitForEntry(std::chrono::milliseconds timeout) noexcept {
        return WaitFor(State::AtEntry,timeout);
    }
    bool Permit() noexcept {
        auto expected=State::AtEntry;
        return state.compare_exchange_strong(expected,State::Permitted);
    }
    void Cancel() noexcept {
        auto expected=State::BeforeEntry;
        if(!state.compare_exchange_strong(expected,State::Cancelled) && expected==State::AtEntry)
            state.compare_exchange_strong(expected,State::Cancelled);
    }
};

#endif
