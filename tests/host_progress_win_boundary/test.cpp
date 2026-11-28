#include <atomic>
#include <cassert>
#include <iostream>
#include <new>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include "windows.h"
// Select the production Windows mapping/accessor code after system C++ headers.
#define _WIN32 1
#include "diagnostics/HostProgress.h"

namespace P = Lemmylevni::Diagnostics::HostProgress;
int main()
{
    P::Mapping parent, collision, invalid;
    assert(parent.Create(L"Local\\test-journal",41,987));
    assert(!collision.Create(L"Local\\test-journal",41,987));
    assert(!collision.View() && WinBoundary::handles == 1);
    assert(!invalid.Open(L"Local\\missing",41,42));
    parent.SetHost(42);
    assert(!invalid.Open(L"Local\\test-journal",99,42));
    assert(!invalid.Open(L"Local\\test-journal",41,99));
    parent.View()->bytes.store(319);
    assert(!invalid.Open(L"Local\\test-journal",41,42));
    parent.View()->bytes.store(sizeof(P::Shared));
    parent.View()->version.store(999);
    assert(!invalid.Open(L"Local\\test-journal",41,42));
    parent.View()->version.store(P::Version);
    const auto creates = WinBoundary::creates;
    assert(P::Attach(L"Local\\test-journal",41));
    assert(WinBoundary::creates == creates); // host opens only; it never creates
    assert(parent.View()->writerThread.load() == 43);
    assert(!P::Attach(L"Local\\test-journal",41));
    P::Snapshot value;
    SetLastError(123);
    assert(P::BeginFrame(987,2,3,4,5,1,1075) && GetLastError() == 123);
    int calls = 0;
    P::Call(P::Phase::SdkPresent,[&] {
        assert(GetLastError() == 123);
        assert(P::Read(*parent.View(),value) && value.phase == P::Phase::SdkPresent);
        ++calls; SetLastError(456);
    });
    assert(calls == 1 && GetLastError() == 456);
    assert(P::Read(*parent.View(),value) && value.phase == P::Phase::HostFrame);
    // Other CPU workers have no bound view, even after attachment. They cannot
    // steal attachment or overwrite the presenting thread's current phase.
    std::thread worker([&] {
        assert(P::writerView == nullptr);
        assert(!P::Attach(L"Local\\test-journal",41));
        P::Call(P::Phase::NrInfo,[&] { ++calls; });
    });
    worker.join();
    assert(calls == 2 && P::Read(*parent.View(),value) && value.phase == P::Phase::HostFrame);
    try {
        P::Call(P::Phase::NrEnqueue,[&]() -> void { SetLastError(777);throw std::runtime_error("expected"); });
    } catch(const std::runtime_error&) {}
    assert(GetLastError() == 777);
    P::MarkFailure(P::Phase::NrException,0x80004005u);
    assert(GetLastError() == 777);
    // Simulated child exit: the parent keeps the mapping and the last full snapshot.
    P::writerMapping.Reset();
    assert(P::writerView == nullptr && P::writerProcess == 0 && P::writerThread == 0);
    P::Call(P::Phase::NrEnqueue, [] {}); // cleanup scopes do not access the unmapped view
    assert(P::Read(*parent.View(),value) && value.frame == 3 && value.failureCode == 0x80004005u);
    assert(WinBoundary::handles == 1);
    parent.Reset();
    assert(WinBoundary::handles == 0 && WinBoundary::views.empty());
    std::cout << "PASS production mapping create/open/collision/owner/version/size/lifetime and real Scope last-error preservation\n";
}
