// Only used in diagnostic route 4. The ordinary GL path does not instantiate it.
#pragma once
#include <array>
#include <chrono>
#include <future>
#include <fstream>
#include <iomanip>
#include <stdexcept>

namespace lnr {
template<class T, class Write> class Blocks {
public:
    static constexpr size_t batch = 2048;
private:
    std::array<T, batch> store[2];
    std::ofstream output;
    Write put;
    unsigned active = 0;
    size_t count = 0;
    bool broken = false;
    std::future<void> task;
    void flush(unsigned slot, size_t length) {
        for (size_t i = 0; i < length; ++i) put(output,store[slot][i]);
        output.flush();
        if (!output) throw std::runtime_error("telemetry output failed");
    }
public:
    Blocks(const char* path, const char* header, Write fn): output(path), put(fn) {
        output << header << std::setprecision(10);
        if (!output) throw std::runtime_error("telemetry open failed");
    }
    size_t payload() const { return sizeof(store); }
    void add(const T& row) {
        if (broken) return;
        store[active][count++] = row;
        if (count != batch) return;
        broken = true;
        if (task.valid()) {
            if (task.wait_for(std::chrono::seconds(0)) != std::future_status::ready)
                throw std::runtime_error("telemetry writer behind");
            task.get();
        }
        unsigned slot = active;
        task = std::async(std::launch::async,[this,slot] { flush(slot,batch); });
        active ^= 1;
        count = 0;
        broken = false;
    }
    void finish() {
        if (task.valid()) task.get();
        if (broken) throw std::runtime_error("incomplete telemetry");
        flush(active,count);
        output.close();
        if (!output) throw std::runtime_error("close failed");
    }
};
}
