#include <cassert>
#include <future>
#include <stdexcept>
#include <string>
#include <thread>
#include "windows.h"
#define _WIN32 1
#include "diagnostics/HostProgress.h"

namespace P = Lemmylevni::Diagnostics::HostProgress;
using D = P::CoreGuideDetail;

int main()
{
    static_assert(sizeof(P::Shared) == 320 && P::Version == 1);
    P::Mapping parent;
    assert(parent.Create(L"hf4", 41, 987));
    parent.SetHost(42);
    assert(P::Attach(L"hf4", 41));
    auto snapshot = [&] {
        P::Snapshot value;
        assert(P::Read(*parent.View(), value));
        return value;
    };
    auto begin = [](unsigned generation, unsigned render, unsigned present) {
        assert(P::BeginFrame(987, generation, 3, render, present, 1, 1200));
    };
    begin(1, 4, 5);
    P::Call(D::Resources, [&] { assert(snapshot().phase == P::Phase::HostFrame && snapshot().detail == 0); });
    std::promise<void> blocked, inspected;
    auto ready = blocked.get_future();
    auto release = inspected.get_future();
    std::thread reader([&] {
        ready.get();
        auto sequence = parent.View()->published.load();
        P::Scope unauthorized(P::Phase::CoreGuides, D::FrameSetup);
        auto active = snapshot();
        assert(active.phase == P::Phase::CoreGuides && active.detail == 0x47000013);
        assert(active.enteredAt == 1050 && active.frame == 3 && active.thread == 43);
        assert(parent.View()->published.load() == sequence);
        inspected.set_value();
    });
    WinBoundary::now = 1010;
    SetLastError(12);
    {
        P::Scope outer(P::Phase::CoreGuides, D::FrameSetup);
        WinBoundary::now = 1050;
        int target = 1;
        int& reference = P::Call(D::QueueExecute, [&]() -> int& {
            assert(GetLastError() == 12);
            blocked.set_value();
            release.get();
            P::MarkFailure(P::Phase::NrException, 73);
            SetLastError(83);
            return target;
        });
        reader.join();
        assert(&reference == &target && GetLastError() == 83);
        auto restored = snapshot();
        assert(restored.detail == static_cast<unsigned>(D::FrameSetup) && restored.enteredAt == 1010);
        assert(restored.failureCode == 73 && restored.failureFrame == 3);
        try {
            P::Call(P::Phase::NrFrameWait, [&] {
                assert(snapshot().detail == 0);
                SetLastError(33);
                throw 7;
            });
            assert(false);
        } catch (int error) { assert(error == 7 && GetLastError() == 33); }
        assert(snapshot().detail == restored.detail);
    }
    assert(snapshot().phase == P::Phase::HostFrame && snapshot().enteredAt == 1000);
    for (unsigned field = 0; field < 3; ++field) {
        begin(1, 4, 5);
        {
            P::Scope old(P::Phase::CoreGuides, D::FrameSetup);
            begin(1 + (field == 0), 4 + (field == 1), 5 + (field == 2));
        }
        assert(snapshot().phase == P::Phase::HostFrame && snapshot().detail == 0);
    }
    begin(1, 4, 5);
    const auto before = parent.View()->published.load();
    WinBoundary::thread = 99;
    P::Call(P::Phase::CoreGuides, D::QueueExecute, [] {});
    WinBoundary::thread = 43;
    assert(parent.View()->published.load() == before);
    {
        P::Scope firstSession(P::Phase::CoreGuides, D::FrameSetup);
        P::Initialize(*parent.View(), 41, 988);
        assert(P::BeginFrame(988, 1, 3, 4, 5, 1, 1200));
    }
    assert(snapshot().phase == P::Phase::HostFrame && snapshot().session == 988);
    {
        P::Mapping other;
        assert(other.Create(L"another-hf4", 41, 988));
        other.SetHost(42);
        other.View()->writerThread.store(43);
        {
            P::Scope firstView(P::Phase::CoreGuides, D::FrameSetup);
            P::writerView = other.View();
            assert(P::BeginFrame(988, 1, 3, 4, 5, 1, 1200));
        }
        P::Snapshot active;
        assert(P::Read(*other.View(), active) && active.phase == P::Phase::HostFrame);
        P::writerView = parent.View();
    }
}
