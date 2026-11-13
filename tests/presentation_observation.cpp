#include <telemetry/PresentationObservation.h>
#include "../tools/presentation-observer/PresentDataAdapter.h"

#include <cmath>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

using namespace Lemmylevni::Telemetry::Presentation;

#define CHECK(x) do { if (!(x)) { std::cerr << __func__ << ':' << __LINE__ << ": " #x "\n"; std::exit(1); } } while (0)

constexpr std::uint64_t Hz = 1000000, Start = 1000000;
const SourceIdentity Source { 317, 0, 999000111, 0x1234, 0x123456789abcdef0ull, 9 };

static bool Near(double a, double b) { return std::abs(a-b) < 0.000001; }
static std::unique_ptr<Accumulator> NewAccumulator()
{
    auto a = std::make_unique<Accumulator>();
    CHECK(a->Reset(Source, Hz, Start));
    return a;
}
static Observation One(std::uint64_t at, FrameKind kind = FrameKind::Original)
{
    Observation p {};
    p.source = Source; p.presentStartQpc = at - 10; p.threadId = 7;
    p.frameId = static_cast<std::uint32_t>(at); p.hasFrameId = 1;
    p.finalState = FinalState::Presented; p.displayCount = 1;
    p.displays[0] = { at, kind, 0 };
    return p;
}

static void EmptyAndSixTimes()
{
    auto a = NewAccumulator();
    auto s = a->Read(Start + Hz/10);
    CHECK(!s.displayedFps.known && !s.observedMultiplier.known);
    CHECK(!s.exactGroupMultiplier.known && !s.fgGpuMs.known);
    for (unsigned group = 0; group != 2; ++group)
    {
        auto p = One(Start + 100000 + group*100000);
        p.frameId = group; // Zero is a legitimate instrumented frame id.
        p.displayCount = 6;
        for (unsigned i = 0; i != 6; ++i)
            p.displays[i] = { Start + 100000 + group*100000 + i*1000,
                             i == 5 ? FrameKind::Original : FrameKind::XeFG, 0 };
        p.inputSampleQpc = p.displays[5].qpc - 10000;
        p.instrumentedStartQpc = p.displays[5].qpc - 20000;
        CHECK(a->Observe(p, Start + 250000));
    }
    s = a->Read(Start + 300000);
    CHECK(s.counts.displayedOriginal == 2 && s.counts.displayedXeFG == 10);
    CHECK(s.counts.taggedXeFG == 10 && s.counts.displayedUnknown == 0);
    CHECK(s.displayedFps.known && Near(s.displayedFps.value, 40));
    CHECK(s.observedMultiplier.known && Near(s.observedMultiplier.value, 6));
    CHECK(s.inputToDisplayMs.known && s.inputToDisplayMs.samples == 2);
    CHECK(Near(s.inputToDisplayMs.value, 10));
    CHECK(s.frameStartToDisplayMs.known && Near(s.frameStartToDisplayMs.value, 20));
    // Raw tags and adjacent frame IDs do not supply a group-end proof or FG GPU timing.
    CHECK(!s.exactGroupMultiplier.known && !s.fgGpuMs.known);
}

static void UnknownRepeatedDropped()
{
    auto a = NewAccumulator();
    CHECK(a->Observe(One(Start + 100000), Start + 400000));
    CHECK(a->Observe(One(Start + 200000, FrameKind::Unknown), Start + 400000));
    CHECK(a->Observe(One(Start + 250000, FrameKind::Repeated), Start + 400000));
    auto dropped = One(Start + 300000, FrameKind::XeFG);
    dropped.finalState = FinalState::Discarded; dropped.displays[0].qpc = 0;
    CHECK(a->Observe(dropped, Start + 400000));
    auto s = a->Read(Start + 500000);
    CHECK(s.counts.displayedOriginal == 1 && s.counts.displayedUnknown == 1);
    CHECK(s.counts.displayedRepeated == 1 && s.counts.displayedXeFG == 0);
    CHECK(s.counts.taggedXeFG == 1 && s.counts.droppedPresents == 1);
    CHECK(s.displayedFps.known && Near(s.displayedFps.value, 4)); // Explicit repeats excluded.
    CHECK(!s.observedMultiplier.known);
    CHECK((s.flags & HasUnknownFrameType) && (s.flags & HasRepeatedFrames));
    CHECK((s.flags & HasDroppedPresents) && !s.exactGroupMultiplier.known);
}

static void SourceAndReplay()
{
    auto a = NewAccumulator();
    const auto good = One(Start + 100000);
    for (unsigned i = 0; i != 5; ++i)
    {
        auto wrong = good;
        if (i == 0) ++wrong.source.processId;
        if (i == 1) ++wrong.source.processCreationTime;
        if (i == 2) ++wrong.source.hwnd;
        if (i == 3) ++wrong.source.swapChain;
        if (i == 4) ++wrong.source.epoch;
        CHECK(!a->Observe(wrong, Start + 200000));
    }
    CHECK(a->Observe(good, Start + 200000));
    CHECK(!a->Observe(good, Start + 200000));
    CHECK(a->Read(Start + 300000).counts.observedPresents == 1);
    auto other = Source; ++other.epoch;
    CHECK(a->Reset(other, Hz, Start + 300000));
    CHECK(!a->Observe(good, Start + 400000));
    CHECK(a->Read(Start + 400000).counts.observedPresents == 0);
}

static void StaleLossAndRecovery()
{
    auto a = NewAccumulator();
    CHECK(a->Observe(One(Start + 100000), Start + 200000));
    CHECK(a->Read(Start + 200000).displayedFps.known);
    a->NotifyLoss(1, 2, 3, Start + 200000);
    auto s = a->Read(Start + 300000);
    CHECK(!s.displayedFps.known && (s.flags & WindowEventLoss));
    CHECK(s.etwEventsLost == 1 && s.etwBuffersLost == 2 && s.consumerOverflowedPresents == 3);
    // Cumulative counters must not poison every future window if there is no new loss.
    a->NotifyLoss(1, 2, 3, Start + 2500000);
    CHECK(a->Observe(One(Start + 2500000), Start + 2600000));
    s = a->Read(Start + 2700000);
    CHECK(!(s.flags & WindowEventLoss) && s.displayedFps.known);
    s = a->Read(Start + 5000001);
    CHECK((s.flags & Stale) && !s.displayedFps.known && !s.observedMultiplier.known);
    s = a->Read(Start - 1);
    CHECK((s.flags & ClockInvalid) && !s.displayedFps.known);
}

static void InvalidTimingAndOutcomes()
{
    auto a = NewAccumulator();
    auto p = One(Start + 100000);
    p.inputSampleQpc = p.displays[0].qpc + 1;
    p.instrumentedStartQpc = 0;
    CHECK(a->Observe(p, Start + 200000));
    auto s = a->Read(Start + 200000);
    CHECK(s.displayedFps.known && !s.inputToDisplayMs.known && !s.frameStartToDisplayMs.known);
    auto generated = One(Start + 250000, FrameKind::XeFG);
    generated.inputSampleQpc = Start + 200000;
    CHECK(a->Observe(generated, Start + 300000));
    CHECK(!a->Read(Start + 300000).inputToDisplayMs.known);
    auto failed = One(Start + 350000); failed.failed = 1;
    auto lost = One(Start + 400000); lost.lost = 1;
    CHECK(a->Observe(failed, Start + 500000));
    CHECK(a->Observe(lost, Start + 500000));
    s = a->Read(Start + 600000);
    CHECK(s.counts.failedPresents == 1 && s.counts.lostPresents == 1);
    CHECK(s.counts.displayedOriginal == 1 && s.counts.displayedXeFG == 1);
    CHECK(!s.displayedFps.known && !s.observedMultiplier.known);
    auto future = One(Start + 1000000);
    CHECK(!a->Observe(future, Start + 900000));
    CHECK(a->Read(Start + 900000).flags & WindowInvalidRecord);
}

static void CapacityIsNotSilent()
{
    auto a = NewAccumulator();
    for (std::size_t i = 0; i != Accumulator::Capacity + 1; ++i)
        CHECK(a->Observe(One(Start + 100 + i), Start + 100000));
    auto s = a->Read(Start + 200000);
    CHECK(s.localOverflowedRecords == 1 && (s.flags & WindowOverflow));
    CHECK(!s.displayedFps.known && !s.observedMultiplier.known);
}

static Request MakeRequest()
{
    Request r {};
    r.source = Source; r.clientProcessId = 12; r.clientCreationTime = 456;
    r.nonceHigh = 123; r.nonceLow = 987; r.qpcFrequency = Hz;
    return r;
}
static void WireIdentityAndFreshness()
{
    static_assert(std::is_standard_layout_v<SharedBlock> && std::is_trivially_copyable_v<SharedBlock>);
    static_assert(sizeof(SourceIdentity) == 40 && alignof(SharedBlock) >= 8);
    CHECK(IsStableSequence(2, 2) && !IsStableSequence(1, 1) && !IsStableSequence(2, 4));
    auto request = MakeRequest();
    SharedBlock block {};
    InitializeSharedBlock(block, request);
    CHECK(HeaderMatches(block, request));
    ++block.version; CHECK(!HeaderMatches(block, request)); --block.version;
    ++block.request.nonceLow; CHECK(!HeaderMatches(block, request)); --block.request.nonceLow;
    auto a = NewAccumulator(); CHECK(a->Observe(One(Start + 100000), Start + 200000));
    auto s = a->Read(Start + 200000);
    s.producerProcessId = 77; s.producerCreationTime = 888; s.publicationSequence = 2;
    s.streamEpoch = 1; s.state = ObserverState::Running;
    CHECK(ValidateSnapshot(s, request, 77, 888, 1, Start + 250000) == ReadValidation::Valid);
    CHECK(ValidateSnapshot(s, request, 78, 888, 1, Start + 250000) == ReadValidation::ProducerMismatch);
    CHECK(ValidateSnapshot(s, request, 77, 889, 1, Start + 250000) == ReadValidation::ProducerMismatch);
    CHECK(ValidateSnapshot(s, request, 77, 888, 3, Start + 250000) == ReadValidation::Replayed);
    CHECK(ValidateSnapshot(s, request, 77, 888, 1, Start + 3000000) == ReadValidation::Stale);
    auto wrong = request; ++wrong.source.processCreationTime;
    CHECK(ValidateSnapshot(s, wrong, 77, 888, 1, Start + 250000) == ReadValidation::SourceMismatch);
    wrong = request; ++wrong.source.epoch;
    CHECK(ValidateSnapshot(s, wrong, 77, 888, 1, Start + 250000) == ReadValidation::SourceMismatch);
    wrong = request; ++wrong.qpcFrequency;
    CHECK(ValidateSnapshot(s, wrong, 77, 888, 1, Start + 250000) == ReadValidation::InvalidClock);
    ApplyFreshness(s, Start + 3000000);
    CHECK(!s.displayedFps.known && (s.flags & Stale));
}

static void ForgedWireValues()
{
    auto a = NewAccumulator(); CHECK(a->Observe(One(Start + 100000), Start + 200000));
    auto good = a->Read(Start + 200000);
    good.producerProcessId = 77; good.producerCreationTime = 888; good.publicationSequence = 2;
    good.streamEpoch = 1; good.state = ObserverState::Running;
    const auto request = MakeRequest();
    const auto rejected = [&](const Snapshot& s) {
        CHECK(ValidateSnapshot(s, request, 77, 888, 1, Start + 250000) == ReadValidation::InvalidValue);
    };
    // Bit representations avoid trusting isnan/isfinite under the game's /fp:fast.
    for (std::uint64_t bits : {0x7ff8000000000042ull, 0x7ff0000000000000ull, 0xfff0000000000000ull})
    {
        auto bad = good; std::memcpy(&bad.displayedFps.value, &bits, sizeof(bits)); rejected(bad);
    }
    auto bad = good; bad.counts.displayedXeFG = ~std::uint64_t(0); rejected(bad);
    bad = good; bad.state = static_cast<ObserverState>(0xffffffffu); rejected(bad);
    bad = good; bad.flags |= 1ull << 63; rejected(bad);
    bad = good; bad.displayedFps.samples = ~std::uint64_t(0); rejected(bad);
    bad = good; bad.displayedFps.value = 1e300; rejected(bad);
    bad = good; bad.exactGroupMultiplier = {6, 1, 1, 0}; rejected(bad);
    bad = good; bad.fgGpuMs = {1, 1, 1, 0}; rejected(bad);
}

static void StreamSelection()
{
    auto request = Source; request.swapChain = 0;
    StreamSelector select(request);
    CHECK(!select.Consider(Source.processId + 1, Source.hwnd, 11));
    CHECK(!select.Consider(Source.processId, 0, 11));
    CHECK(select.Consider(Source.processId, Source.hwnd, 11));
    CHECK(select.Selected().swapChain == 11);
    CHECK(select.Consider(Source.processId, 0, 11)); // Already bound, ETW HWND can be absent.
    CHECK(!select.Consider(Source.processId, Source.hwnd, 12));
    CHECK(select.Ambiguous());
    CHECK(!select.Consider(Source.processId, Source.hwnd, 11));
    StreamSelector explicitStream(Source);
    CHECK(!explicitStream.Consider(Source.processId, Source.hwnd, 12));
    CHECK(!explicitStream.Ambiguous());
    CHECK(explicitStream.Consider(Source.processId, Source.hwnd, Source.swapChain));
}

// This is only a CPU fixture of the fields the production template reads.
// The Windows target additionally static_asserts the real upstream enum values.
struct RawPresent
{
    std::uint64_t PresentStartTime = Start + 100000, SwapChainAddress = Source.swapChain, Hwnd = Source.hwnd;
    std::uint32_t ProcessId = Source.processId, ThreadId = 7, FrameId = 0, AppFrameId = 0;
    std::uint32_t Runtime = 1, PresentFlags = 0, FinalState = 1;
    bool IsLost = false, PresentFailed = false, DisplayedViaFlipFrameType = false;
    std::uint64_t AppSleepEndTime = 0, AppSimStartTime = 0;
    std::pair<std::uint64_t, unsigned> AppInputSample {0, 0};
    std::vector<std::pair<unsigned, std::uint64_t>> Displayed;
};
static void RawAdapterPreservesEvidence()
{
    RawPresent raw;
    raw.Displayed = { {0, Start + 110000}, {1, Start + 120000}, {2, Start + 130000},
                      {3, Start + 140000}, {50, Start + 150000}, {100, Start + 160000} };
    raw.AppInputSample.first = Start + 125000;
    raw.AppSleepEndTime = Start + 115000; raw.AppSimStartTime = Start + 100000;
    Observation p {};
    CHECK(Adapter::Convert(raw, Source, p));
    CHECK(p.displayCount == 6 && p.displays[0].kind == FrameKind::Unknown);
    CHECK(p.displays[1].kind == FrameKind::Unknown && p.displays[2].kind == FrameKind::Original);
    CHECK(p.displays[3].kind == FrameKind::Repeated && p.displays[4].kind == FrameKind::XeFG);
    CHECK(p.displays[5].kind == FrameKind::OtherGenerated);
    CHECK(p.inputSampleQpc == raw.AppInputSample.first && p.instrumentedStartQpc == raw.AppSleepEndTime);
    auto a = NewAccumulator(); CHECK(a->Observe(p, Start + 200000));
    const auto s = a->Read(Start + 200000);
    CHECK(s.inputToDisplayMs.known && Near(s.inputToDisplayMs.value, 5));
    CHECK(!s.observedMultiplier.known && s.counts.displayedUnknown == 2);
    raw.PresentFlags = 1; CHECK(!Adapter::Convert(raw, Source, p)); // DXGI_PRESENT_TEST.
    raw.Runtime = 2; CHECK(Adapter::Convert(raw, Source, p)); // D3D9 bit 1 is not DXGI_PRESENT_TEST.
    raw.ProcessId++; CHECK(!Adapter::Convert(raw, Source, p)); raw.ProcessId--;
    raw.Displayed.resize(MaxDisplayPoints + 1, {50, Start + 170000});
    CHECK(Adapter::Convert(raw, Source, p) && p.truncated && p.displayCount == MaxDisplayPoints);
}

int main(int argc, char** argv)
{
    const std::string_view name = argc > 1 ? argv[1] : "";
    if (name == "six-times") EmptyAndSixTimes();
    else if (name == "outcomes") UnknownRepeatedDropped();
    else if (name == "source") SourceAndReplay();
    else if (name == "loss") StaleLossAndRecovery();
    else if (name == "invalid") InvalidTimingAndOutcomes();
    else if (name == "capacity") CapacityIsNotSilent();
    else if (name == "wire") WireIdentityAndFreshness();
    else if (name == "wire-invalid") ForgedWireValues();
    else if (name == "streams") StreamSelection();
    else if (name == "adapter") RawAdapterPreservesEvidence();
    else return 2;
    std::cout << "PASS " << name << " (CPU evidence model; no Windows/GPU run)\n";
}
