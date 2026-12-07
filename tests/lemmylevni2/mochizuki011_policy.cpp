#include <cassert>
#include <cstring>
#include <thread>
#include <iostream>
#include "../third_party/mochizuki/windows/src/core/nr_frame_reuse_policy.hpp"

int main() {
    using namespace nr::frame_reuse;
    static_assert(bridge_allows(0, true, 1, false, false));
    static_assert(bridge_allows(1, false, 1, false, false));
    static_assert(bridge_allows(2, false, 3, false, false));
    static_assert(bridge_allows(3, true, 3, false, false));
    static_assert(!bridge_allows(0, false, 1, false, false));
    static_assert(!bridge_allows(3, false, 1, false, false));
    static_assert(!bridge_allows(1, true, 2, false, false));
    static_assert(!bridge_allows(2, true, 1, true, false));
    static_assert(!bridge_allows(2, true, 1, false, true));
    static_assert(!bridge_allows(4, true, 1, false, false));

    for (uint32_t mode = 0; mode < 4; ++mode) {
        assert(mode_uni(mode) == (mode == 1 || mode == 2));
        assert(mode_whole(mode) == (mode == 2 || mode == 3));
    }
    assert(!mode_uni(4) && !mode_whole(4));
    assert(!mode_uni(UINT32_MAX) && !mode_whole(UINT32_MAX));
    ran_at_ms.store(0);
    assert(!ran_lately());
    ran_at_ms.store(ran_clock_ms() - 2000);
    assert(!ran_lately());
    note_ran();
    assert(ran_lately());
    assert(last_blocked[0] == '\0');
    std::strcpy(last_blocked, motion_missing);
    std::thread worker([] {
        assert(last_blocked[0] == '\0');
        std::strcpy(last_blocked, guides_off);
        assert(std::strcmp(last_blocked, guides_off) == 0);
    });
    worker.join();
    assert(std::strcmp(last_blocked, motion_missing) == 0);
    std::cout << "four modes, invalid modes, pacing recency, thread-local diagnostics\n";
}
