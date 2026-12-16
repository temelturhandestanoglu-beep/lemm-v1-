#pragma once
#include <exception>
#include <semaphore>
#include <thread>
#include <utility>

namespace EngineLab {
struct NoProbe {
    void sleeping() noexcept {}
    void awake() noexcept {}
    void stopped() noexcept {}
};

// One owner posts one borrowed batch. It has to outlive finish() or destruction.
// Only teardown may wait. The renderer takes ready PSOs from First independently.
template<class Task, class Probe=NoProbe> class Worker {
    std::binary_semaphore available{0}, done{0};
    Task* current=nullptr;
    std::exception_ptr failure;
    Probe probe;
    std::thread thread;

    void loop() noexcept {
        for (;;) {
            probe.sleeping();
            available.acquire();
            probe.awake();
            if (!current) break;
            try { (*current)(); }
            catch (...) { failure=std::current_exception(); }
            done.release();
        }
        probe.stopped();
    }
    void retire() noexcept {
        if (current) {
            done.acquire();
            current=nullptr;
        }
    }
public:
    explicit Worker(Probe p={}) : probe(p), thread([this] { loop(); }) {}
    Worker(const Worker&)=delete;
    Worker& operator=(const Worker&)=delete;
    bool post(Task& t) noexcept {
        if (current) return false;
        current=&t;
        available.release();
        return true;
    }
    void finish() {
        retire();
        if (failure) std::rethrow_exception(std::exchange(failure,nullptr));
    }
    ~Worker() {
        retire();
        available.release();
        thread.join();
    }
};
} // namespace EngineLab
