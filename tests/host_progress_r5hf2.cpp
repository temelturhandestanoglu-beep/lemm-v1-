#define LMV_HOST_PROGRESS_TEST
#include "diagnostics/HostProgress.h"
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <thread>

namespace P = Lemmylevni::Diagnostics::HostProgress;
int main()
{
    P::Shared shared;
    constexpr std::uint64_t session = 0x12345678abcdef01ull;
    P::Initialize(shared, 41, session);
    shared.hostPid.store(42);
    shared.writerThread.store(43);
    assert(sizeof(shared) == 320 && offsetof(P::Shared, slots) == 64);
    assert(P::Valid(&shared, 41, 42, session));
    assert(!P::Valid(&shared, 40, 42, session));
    assert(!P::Valid(&shared, 41, 99, session));
    assert(!P::Valid(&shared, 41, 42, session+1));
    shared.version.store(99); assert(!P::Valid(&shared, 41, 42)); shared.version.store(P::Version);
    shared.bytes.store(319); assert(!P::Valid(&shared, 41, 42)); shared.bytes.store(sizeof(shared));
    P::BindForTest(&shared, 42, 43);
    P::testNow = 1000;
    assert(!P::BeginFrame(session+1, 2, 3, 4, 5, 1, 1075));
    assert(P::BeginFrame(session, 2, 3, 4, 5, 1, 1075));
    P::Snapshot value;
    assert(P::Read(shared, value) && value.phase == P::Phase::HostFrame && value.startedAt == 1000);
    int calls = 0, object = 7;
    int& reference = P::Call(P::Phase::HostPresent, [&]() -> int& {
        ++calls;
        assert(P::Read(shared, value) && value.phase == P::Phase::HostPresent);
        P::testNow = 1020;
        const auto result = P::Call(P::Phase::NrEnqueue, [&] {
            ++calls;
            assert(P::Read(shared, value) && value.phase == P::Phase::NrEnqueue && value.enteredAt == 1020);
            P::MarkFailure(P::Phase::NrException, 0x80004005u);
            return 19;
        });
        assert(result == 19 && P::Read(shared, value) && value.phase == P::Phase::HostPresent);
        assert(value.startedAt == 1000 && value.failureFrame == 3 && value.failureCode == 0x80004005u);
        return object;
    });
    assert(&reference == &object && calls == 2);
    assert(P::Read(shared, value) && value.phase == P::Phase::HostFrame);
    try {
        P::Call(P::Phase::SdkPresent, [&]() -> void {
            ++calls;
            assert(P::Read(shared, value) && value.phase == P::Phase::SdkPresent);
            throw std::runtime_error("expected");
        });
        assert(false);
    } catch (const std::runtime_error&) {}
    assert(calls == 3 && P::Read(shared, value) && value.phase == P::Phase::HostFrame);

    // A different worker cannot overwrite the host's single-writer frame.
    P::testThread = 99;
    P::Call(P::Phase::NrInfo, [&] { ++calls; });
    assert(P::Read(shared, value) && value.phase == P::Phase::HostFrame);
    assert(!P::Publish(shared, value, 42, 99));
    P::testThread = 43;

    // Simulate a writer killed while filling the inactive slot: the publication
    // word is deliberately not advanced, so the previous complete frame survives.
    const auto saved = value;
    auto halfWritten = value;
    halfWritten.frame = 999; halfWritten.phase = P::Phase::NrEnqueue;
    P::Encode(shared.slots[(shared.published.load()+1u)&1u], halfWritten);
    assert(P::Read(shared, value) && value.frame == saved.frame && value.phase == saved.phase);

    // A concurrent reader must never report a hybrid identity/phase. No field is
    // non-atomic, and Read has a fixed three-attempt bound even under a busy writer.
    std::atomic<bool> done {false};
    std::atomic<unsigned> observed {0};
    std::thread reader([&] {
        P::Snapshot read;
        while (!done.load()) if (P::Read(shared, read)) {
            assert(read.session == session && read.generation == 2);
            if (read.frame >= 100) {
                assert(read.present == read.frame*3 && read.render == read.frame*2);
                assert(read.enteredAt == read.frame*7 && read.phase == P::Phase::CoreGuides);
                ++observed;
            }
        }
    });
    for (std::uint64_t frame = 100; frame < 50100; ++frame) {
        auto write = saved;
        write.frame = frame; write.render = frame*2; write.present = frame*3;
        write.enteredAt = frame*7; write.phase = P::Phase::CoreGuides;
        assert(P::Publish(shared, write, 42, 43));
    }
    done.store(true); reader.join(); assert(observed.load() > 0);

    P::testNow = 2000;
    assert(P::BeginFrame(session, 2, 60000, 60001, 60002, 1, 2075));
    assert(P::Read(shared, value) && value.failureFrame == 3);
    P::FinishFrame(1);
    assert(P::Read(shared, value) && value.phase == P::Phase::Complete && value.completedAt == 2000);
    P::Call(P::Phase::CoreVisiblePresent, [&] { ++calls; });
    assert(P::Read(shared, value) && value.phase == P::Phase::Complete);
    P::BindForTest(nullptr, 0, 0);
    assert(P::Call(P::Phase::SdkPresent, [] { return 123; }) == 123);
    std::cout << "PASS exact fixed layout, owner/session isolation, nested phase visibility, exactly-once/reference/exception, sticky failure, interrupted write, concurrent bounded snapshot, complete/no-map no-op\n";
}
