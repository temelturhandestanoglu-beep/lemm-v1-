#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <type_traits>

// No Windows headers, clocks, ETW, allocation, threads or SDK calls. The observer
// supplies real, completed PresentData observations; none of these calculations
// can turn a requested/queued multiplier into evidence of display or GPU work.
namespace Lemmylevni::Telemetry::Presentation
{
inline constexpr char PresentMonRevision[] = "4e9d9badcca6d400781b65f82ad3abc0ea1df064";
inline constexpr std::uint64_t BackendId = 0x4e9d9badcca6d400ull;
inline constexpr std::uint64_t ProtocolMagic = 0x314e4f4d504d4c4cull;
inline constexpr std::uint32_t ProtocolVersion = 1;
inline constexpr std::uint64_t WindowMs = 2000;
inline constexpr std::size_t MaxDisplayPoints = 16;
inline constexpr std::size_t MaxWindowPresents = 4096;
inline constexpr std::uint64_t MaxWindowPoints = MaxWindowPresents * MaxDisplayPoints;

inline bool Finite(double value)
{
    // std::isfinite may be folded to true by the game's /fp:fast. Inspect IEEE
    // bits without a floating-point comparison, including in the IPC reader.
    static_assert(sizeof(double) == sizeof(std::uint64_t) && std::numeric_limits<double>::is_iec559);
    std::uint64_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    return (bits & 0x7ff0000000000000ull) != 0x7ff0000000000000ull;
}

struct alignas(8) SourceIdentity
{
    std::uint32_t processId = 0, reserved = 0;
    std::uint64_t processCreationTime = 0; // GetProcessTimes FILETIME, not PID alone.
    std::uint64_t hwnd = 0, swapChain = 0, epoch = 0;
};

inline bool SameSource(const SourceIdentity& a, const SourceIdentity& b)
{
    return a.processId == b.processId && a.processCreationTime == b.processCreationTime &&
           a.hwnd == b.hwnd && a.swapChain == b.swapChain && a.epoch == b.epoch;
}
inline bool ValidSource(const SourceIdentity& s, bool requireBoundStream = false)
{
    return s.processId && s.processCreationTime && s.epoch && (s.hwnd || s.swapChain) &&
           (!requireBoundStream || s.swapChain);
}
inline bool MatchesRequestedSource(const SourceIdentity& requested, const SourceIdentity& actual,
                                   bool requireBoundStream = true)
{
    return ValidSource(requested) && ValidSource(actual, requireBoundStream) &&
           requested.processId == actual.processId && requested.processCreationTime == actual.processCreationTime &&
           requested.epoch == actual.epoch && (!requested.hwnd || requested.hwnd == actual.hwnd) &&
           (!requested.swapChain || requested.swapChain == actual.swapChain);
}
inline bool ValidFrequency(std::uint64_t hz) { return hz && hz <= 1000000000000ull; }
inline std::uint64_t WindowTicks(std::uint64_t hz) { return hz * WindowMs / 1000; }

// Wire enums always have an explicit width. These are our protocol values, not a
// cast of either Intel provider wire values or PresentData's enum values.
enum class FrameKind : std::uint32_t { Unknown, Original, XeFG, OtherGenerated, Repeated };
enum class FinalState : std::uint32_t { Unknown, Presented, Discarded };
enum class ObserverState : std::uint32_t
{
    Unavailable, Starting, WaitingForStream, Running, AmbiguousStream,
    TargetExited, Stopped, PermissionDenied, EtwFailure, ProtocolFailure, InternalFailure
};
enum class ClientStatus : std::uint32_t
{
    Disabled, Prepared, Starting, WaitingForStream, Running, AmbiguousStream, Stopped, TargetExited,
    PermissionDenied, EtwFailure, MissingExecutable, InvalidSource, ProtocolMismatch, ProducerMismatch,
    InvalidClock, Stale, Busy, LaunchFailed, ObserverExited, InternalFailure
};
inline const char* ClientStatusText(ClientStatus status)
{
    switch (status)
    {
    case ClientStatus::Disabled: return "Bağımsız sunum gözlemcisi kapalı";
    case ClientStatus::Prepared: return "Gözlemci bağlantısı hazır; yardımcı süreç bekleniyor";
    case ClientStatus::Starting: return "Bağımsız sunum gözlemcisi başlatılıyor";
    case ClientStatus::WaitingForStream: return "Hedef pencerenin sunum kayıtları bekleniyor";
    case ClientStatus::Running: return "Bağımsız işletim sistemi sunum kayıtları alınıyor";
    case ClientStatus::AmbiguousStream: return "Aynı pencereye ait birden fazla sunum akışı var; hedef belirsiz";
    case ClientStatus::Stopped: return "Bağımsız sunum gözlemcisi durduruldu";
    case ClientStatus::TargetExited: return "İzlenen oyun veya sunum süreci kapandı";
    case ClientStatus::PermissionDenied: return "Sunum olaylarını okuma izni verilmedi";
    case ClientStatus::EtwFailure: return "İşletim sistemi sunum olayları okunamadı";
    case ClientStatus::MissingExecutable: return "LemmylevniPresentationObserver.exe bulunamadı";
    case ClientStatus::InvalidSource: return "Güvenilir oyun süreci ve pencere hedefi bulunamadı";
    case ClientStatus::ProtocolMismatch: return "Gözlemci sürümü veya veri biçimi eşleşmiyor";
    case ClientStatus::ProducerMismatch: return "Ölçümü gönderen süreç doğrulanamadı";
    case ClientStatus::InvalidClock: return "Gözlemcinin zaman damgaları geçerli değil";
    case ClientStatus::Stale: return "Güncel bağımsız sunum ölçümü bekleniyor";
    case ClientStatus::Busy: return "Gözlemcinin tutarlı ölçümü bekleniyor";
    case ClientStatus::LaunchFailed: return "Sunum gözlemcisi başlatılamadı";
    case ClientStatus::ObserverExited: return "Bağımsız sunum gözlemcisi kapandı";
    default: return "Sunum gözlemcisinde iç hata oluştu";
    }
}
enum Flags : std::uint64_t
{
    HasUnknownFrameType = 1ull << 0,
    HasRepeatedFrames = 1ull << 1,
    HasDroppedPresents = 1ull << 2,
    WindowEventLoss = 1ull << 3,
    WindowOverflow = 1ull << 4,
    WindowInvalidRecord = 1ull << 5,
    Stale = 1ull << 6,
    ClockInvalid = 1ull << 7,
    StreamAmbiguous = 1ull << 8,
    EtwStatusUnavailable = 1ull << 9
};
inline constexpr std::uint64_t DefinedFlags = HasUnknownFrameType | HasRepeatedFrames | HasDroppedPresents |
    WindowEventLoss | WindowOverflow | WindowInvalidRecord | Stale | ClockInvalid | StreamAmbiguous | EtwStatusUnavailable;

struct alignas(8) Value
{
    double value = 0;
    std::uint64_t samples = 0;
    std::uint32_t known = 0, reserved = 0;
};
struct alignas(8) Counts
{
    std::uint64_t observedPresents = 0;
    std::uint64_t displayedOriginal = 0, displayedXeFG = 0, displayedOtherGenerated = 0;
    std::uint64_t displayedRepeated = 0, displayedUnknown = 0;
    // Raw type tags can also exist on a discarded Present (display QPC is zero).
    // They are not proof that the GPU generated a frame or that it was displayed.
    std::uint64_t taggedOriginal = 0, taggedXeFG = 0;
    std::uint64_t droppedPresents = 0, failedPresents = 0, lostPresents = 0, unresolvedPresents = 0;
};
struct alignas(8) Snapshot
{
    SourceIdentity source {};
    std::uint64_t streamEpoch = 0;
    std::uint64_t producerCreationTime = 0, publicationSequence = 0;
    std::uint64_t producedAtQpc = 0, qpcFrequency = 0, captureStartQpc = 0;
    std::uint64_t windowStartQpc = 0, windowEndQpc = 0, lastEventQpc = 0, lastDisplayQpc = 0;
    std::uint32_t producerProcessId = 0;
    ObserverState state = ObserverState::Unavailable;
    std::uint32_t errorCode = 0, candidateStreams = 0;
    std::uint64_t flags = 0;
    std::uint64_t etwEventsLost = 0, etwBuffersLost = 0, consumerOverflowedPresents = 0;
    std::uint64_t localOverflowedRecords = 0, rejectedRecords = 0;
    Counts counts {};
    // Rates share the same half-open QPC window. Explicit repeated flips are
    // excluded from displayedFps, but remain visible in displayedRepeated.
    Value displayedFps {}, originalFps {}, xeFGFps {};
    Value observedMultiplier {}; // (displayed Original + XeFG) / displayed Original.
    Value inputToDisplayMs {}, frameStartToDisplayMs {};
    // PresentData has no complete-group end marker and the public XeFG API has
    // no isolated GPU interval. This producer always leaves these unknown.
    Value exactGroupMultiplier {}, fgGpuMs {};
    std::array<std::uint64_t, 4> reserved {};
};
struct alignas(8) Request
{
    SourceIdentity source {};
    std::uint32_t clientProcessId = 0, reserved = 0;
    std::uint64_t clientCreationTime = 0;
    std::uint64_t nonceHigh = 0, nonceLow = 0, qpcFrequency = 0;
};
struct alignas(8) SharedBlock
{
    std::uint64_t magic = 0;
    std::uint32_t version = 0, byteSize = 0;
    std::uint64_t backendId = 0;
    Request request {};
    // Access only with Windows Interlocked functions in the transport. Odd is
    // a writer in progress. No std::atomic ABI or pointer crosses processes.
    alignas(8) std::int64_t sequence = 0;
    std::uint32_t writerProcessId = 0, reserved = 0; // Claimed once with InterlockedCompareExchange.
    Snapshot snapshot {};
};
static_assert(sizeof(SourceIdentity) == 40 && sizeof(Value) == 24 && sizeof(Request) == 80);
static_assert(sizeof(Snapshot) == 504 && sizeof(SharedBlock) == 624, "Changing the wire layout requires a protocol version change");
static_assert(offsetof(SharedBlock, sequence) % 8 == 0 && offsetof(SharedBlock, snapshot) % 8 == 0);
static_assert(std::is_trivially_copyable_v<SharedBlock> && std::is_standard_layout_v<SharedBlock>);
static_assert(sizeof(SharedBlock) <= 4096, "Keep the cross-process snapshot bounded");

inline void InitializeSharedBlock(SharedBlock& block, const Request& request)
{
    block = {};
    block.magic = ProtocolMagic; block.version = ProtocolVersion;
    block.byteSize = static_cast<std::uint32_t>(sizeof(SharedBlock));
    block.backendId = BackendId; block.request = request;
}
inline bool HeaderMatches(const SharedBlock& block, const Request& request)
{
    return block.magic == ProtocolMagic && block.version == ProtocolVersion &&
           block.byteSize == sizeof(SharedBlock) && block.backendId == BackendId &&
           SameSource(block.request.source, request.source) &&
           block.request.clientProcessId == request.clientProcessId &&
           block.request.clientCreationTime == request.clientCreationTime &&
           block.request.nonceHigh == request.nonceHigh && block.request.nonceLow == request.nonceLow &&
           block.request.qpcFrequency == request.qpcFrequency;
}
inline bool IsStableSequence(std::uint64_t before, std::uint64_t after)
{
    return before != 0 && !(before & 1) && before == after;
}
inline void InvalidateValues(Snapshot& s)
{
    s.displayedFps = {}; s.originalFps = {}; s.xeFGFps = {}; s.observedMultiplier = {};
    s.inputToDisplayMs = {}; s.frameStartToDisplayMs = {};
    s.exactGroupMultiplier = {}; s.fgGpuMs = {};
}
inline void ApplyFreshness(Snapshot& s, std::uint64_t now)
{
    if (!ValidFrequency(s.qpcFrequency) || now < s.producedAtQpc || now < s.lastEventQpc)
    {
        s.flags |= ClockInvalid; InvalidateValues(s); return;
    }
    const auto limit = WindowTicks(s.qpcFrequency);
    if (!s.producedAtQpc || !s.lastEventQpc || now-s.producedAtQpc > limit || now-s.lastEventQpc > limit)
    {
        s.flags |= Stale; InvalidateValues(s);
    }
}
enum class ReadValidation : std::uint32_t
{
    Valid, SourceMismatch, ProducerMismatch, Replayed, InvalidClock, InvalidValue, Stale
};
inline ReadValidation ValidateSnapshot(const Snapshot& s, const Request& request,
                                       std::uint32_t producerPid, std::uint64_t producerCreation,
                                       std::uint64_t lastSequence, std::uint64_t now)
{
    if (static_cast<std::uint32_t>(s.state) > static_cast<std::uint32_t>(ObserverState::InternalFailure) ||
        (s.flags & ~DefinedFlags) || s.candidateStreams > 2) return ReadValidation::InvalidValue;
    if (!MatchesRequestedSource(request.source, s.source, s.state == ObserverState::Running) ||
        (s.state == ObserverState::Running && !s.streamEpoch)) return ReadValidation::SourceMismatch;
    if (!s.producerProcessId || !s.producerCreationTime || s.producerProcessId != producerPid ||
        s.producerCreationTime != producerCreation) return ReadValidation::ProducerMismatch;
    if (!s.publicationSequence || s.publicationSequence < lastSequence) return ReadValidation::Replayed;
    if (!ValidFrequency(s.qpcFrequency) || s.qpcFrequency != request.qpcFrequency ||
        s.producedAtQpc > now || s.lastEventQpc > s.producedAtQpc || s.windowStartQpc > s.windowEndQpc ||
        s.windowEndQpc > s.producedAtQpc) return ReadValidation::InvalidClock;
    const auto& c = s.counts;
    const std::uint64_t counts[] = {c.displayedOriginal, c.displayedXeFG, c.displayedOtherGenerated,
        c.displayedRepeated, c.displayedUnknown, c.taggedOriginal, c.taggedXeFG};
    for (auto n : counts) if (n > MaxWindowPoints) return ReadValidation::InvalidValue;
    const std::uint64_t presents[] = {c.observedPresents, c.droppedPresents, c.failedPresents, c.lostPresents, c.unresolvedPresents};
    for (auto n : presents) if (n > MaxWindowPresents) return ReadValidation::InvalidValue;
    if (c.displayedOriginal+c.displayedXeFG+c.displayedOtherGenerated+c.displayedRepeated+c.displayedUnknown > MaxWindowPoints ||
        c.taggedOriginal+c.taggedXeFG > MaxWindowPoints || c.displayedOriginal > c.taggedOriginal ||
        c.displayedXeFG > c.taggedXeFG ||
        c.droppedPresents+c.failedPresents+c.lostPresents+c.unresolvedPresents > c.observedPresents)
        return ReadValidation::InvalidValue;
    const Value* values[] = { &s.displayedFps, &s.originalFps, &s.xeFGFps, &s.observedMultiplier,
        &s.inputToDisplayMs, &s.frameStartToDisplayMs, &s.exactGroupMultiplier, &s.fgGpuMs };
    for (const auto* v : values)
    {
        if (v->known > 1 || !Finite(v->value) || v->value < 0 || v->samples > MaxWindowPoints ||
            (v->known && !v->samples) || (!v->known && (v->value != 0 || v->samples)))
            return ReadValidation::InvalidValue;
        if (v->known && (s.state != ObserverState::Running ||
            (s.flags & (WindowEventLoss | WindowOverflow | WindowInvalidRecord | Stale | ClockInvalid |
                        StreamAmbiguous | EtwStatusUnavailable)))) return ReadValidation::InvalidValue;
    }
    const double rateLimit = double(MaxWindowPoints)*10.0; // Producer's minimum rate window is 100 ms.
    if (s.displayedFps.value > rateLimit || s.originalFps.value > rateLimit || s.xeFGFps.value > rateLimit ||
        s.observedMultiplier.value > double(MaxWindowPoints)) return ReadValidation::InvalidValue;
    const auto displayed = c.displayedOriginal+c.displayedXeFG+c.displayedOtherGenerated+c.displayedUnknown;
    if ((s.displayedFps.known && s.displayedFps.samples != displayed) ||
        (s.originalFps.known && s.originalFps.samples != c.displayedOriginal) ||
        (s.xeFGFps.known && s.xeFGFps.samples != c.displayedXeFG) ||
        (s.observedMultiplier.known && (s.observedMultiplier.samples != c.displayedOriginal ||
         !c.displayedOriginal || c.displayedUnknown || c.displayedOtherGenerated || s.observedMultiplier.value < 1)) ||
        s.inputToDisplayMs.samples > c.displayedOriginal || s.frameStartToDisplayMs.samples > c.displayedOriginal)
        return ReadValidation::InvalidValue;
    const double clockAgeMs = 1000.0 * double(s.producedAtQpc) / double(s.qpcFrequency);
    if (s.inputToDisplayMs.value > clockAgeMs || s.frameStartToDisplayMs.value > clockAgeMs)
        return ReadValidation::InvalidValue;
    // A producer for this protocol cannot assert evidence which its backend lacks.
    if (s.exactGroupMultiplier.known || s.fgGpuMs.known) return ReadValidation::InvalidValue;
    if (!s.producedAtQpc || now-s.producedAtQpc > WindowTicks(s.qpcFrequency)) return ReadValidation::Stale;
    return ReadValidation::Valid;
}

// Autoselection needs a caller-owned window and one unambiguous native ETW
// stream. We never select the busiest stream, guess a proxy address, or cross PID.
class StreamSelector final
{
    SourceIdentity requested {}, selected {};
    bool bound = false, ambiguous = false;
  public:
    explicit StreamSelector(SourceIdentity source) : requested(source), selected(source) {}
    bool Consider(std::uint32_t pid, std::uint64_t hwnd, std::uint64_t swapChain)
    {
        if (ambiguous || !ValidSource(requested) || pid != requested.processId || !swapChain) return false;
        if (requested.swapChain)
        {
            if (swapChain != requested.swapChain || (requested.hwnd && hwnd && hwnd != requested.hwnd)) return false;
            selected.swapChain = swapChain; if (!selected.hwnd) selected.hwnd = hwnd;
            bound = true; return true;
        }
        if (bound && swapChain == selected.swapChain && (!hwnd || hwnd == requested.hwnd)) return true;
        if (!requested.hwnd || hwnd != requested.hwnd) return false;
        if (bound && swapChain != selected.swapChain) { ambiguous = true; return false; }
        selected.swapChain = swapChain; bound = true; return true;
    }
    bool Bound() const { return bound; }
    bool Ambiguous() const { return ambiguous; }
    const SourceIdentity& Selected() const { return selected; }
};

struct alignas(8) DisplayPoint
{
    std::uint64_t qpc = 0;
    FrameKind kind = FrameKind::Unknown;
    std::uint32_t reserved = 0;
};
struct Observation
{
    SourceIdentity source {};
    std::uint64_t presentStartQpc = 0;
    std::uint32_t threadId = 0, frameId = 0, hasFrameId = 0;
    FinalState finalState = FinalState::Unknown;
    std::uint32_t failed = 0, lost = 0, truncated = 0, displayCount = 0;
    std::uint64_t inputSampleQpc = 0, instrumentedStartQpc = 0;
    std::array<DisplayPoint, MaxDisplayPoints> displays {};
};

class Accumulator final
{
  public:
    static constexpr std::size_t Capacity = MaxWindowPresents;
  private:
    SourceIdentity source {};
    std::uint64_t frequency = 0, started = 0, lastEvent = 0, lastDisplay = 0, lastReceipt = 0;
    std::uint64_t lossAt = 0, overflowAt = 0, invalidAt = 0;
    std::uint64_t eventsLost = 0, buffersLost = 0, consumerOverflow = 0, localOverflow = 0, rejected = 0;
    std::array<Observation, Capacity> records {};
    std::size_t head = 0, count = 0;
    struct Key { std::uint64_t at = 0; std::uint32_t thread = 0; };
    std::array<Key, 64> recent {};
    std::size_t keyCursor = 0;

    static std::uint64_t ReferenceTime(const Observation& p)
    {
        auto at = p.presentStartQpc;
        for (std::uint32_t i = 0; i < p.displayCount; ++i) at = std::max(at, p.displays[i].qpc);
        return at;
    }
    static Value Known(double value, std::uint64_t samples)
    {
        return Finite(value) && value >= 0 && samples ? Value {value, samples, 1, 0} : Value {};
    }
  public:
    bool Reset(SourceIdentity identity, std::uint64_t hz, std::uint64_t startQpc)
    {
        source = {}; frequency = started = lastEvent = lastDisplay = lastReceipt = 0;
        head = count = keyCursor = 0; recent = {};
        lossAt = overflowAt = invalidAt = eventsLost = buffersLost = consumerOverflow = localOverflow = rejected = 0;
        if (!ValidSource(identity, true) || !ValidFrequency(hz) || !startQpc) return false;
        source = identity; frequency = hz; started = startQpc; return true;
    }
    void NotifyLoss(std::uint64_t lostEvents, std::uint64_t lostBuffers, std::uint64_t overflowedPresents,
                    std::uint64_t at)
    {
        if (lostEvents != eventsLost || lostBuffers != buffersLost || overflowedPresents != consumerOverflow)
            lossAt = at;
        eventsLost = lostEvents; buffersLost = lostBuffers; consumerOverflow = overflowedPresents;
    }
    void MarkStatusUnavailable(std::uint64_t at) { lossAt = at; }

    bool Observe(const Observation& p, std::uint64_t receivedAt)
    {
        if (!frequency || !SameSource(source, p.source)) return false;
        if (!p.presentStartQpc || receivedAt < started || p.displayCount > MaxDisplayPoints)
        { invalidAt = receivedAt; ++rejected; return false; }
        const auto ref = ReferenceTime(p);
        if (ref > receivedAt)
        { invalidAt = receivedAt; ++rejected; return false; }
        for (const auto& key : recent)
            if (key.at == p.presentStartQpc && key.thread == p.threadId) return false;
        recent[keyCursor++ % recent.size()] = {p.presentStartQpc, p.threadId};
        if (p.truncated) { ++localOverflow; overflowAt = receivedAt; }
        if (p.lost) lossAt = receivedAt;
        if (!p.failed && !p.lost)
        {
            if (p.finalState == FinalState::Unknown || (p.finalState == FinalState::Presented && !p.displayCount))
                invalidAt = receivedAt;
            for (std::uint32_t i = 0; i < p.displayCount; ++i)
            {
                const auto& point = p.displays[i];
                if ((p.finalState == FinalState::Discarded && point.qpc) ||
                    (p.finalState == FinalState::Presented && !point.qpc)) invalidAt = receivedAt;
                if (p.finalState == FinalState::Presented) lastDisplay = std::max(lastDisplay, point.qpc);
                for (std::uint32_t j = 0; j < i; ++j)
                    if (point.qpc && point.qpc == p.displays[j].qpc && point.kind == p.displays[j].kind)
                        invalidAt = receivedAt;
            }
        }
        lastEvent = std::max(lastEvent, ref); lastReceipt = std::max(lastReceipt, receivedAt);
        if (count == Capacity)
        {
            const auto old = ReferenceTime(records[head]);
            if (receivedAt >= old && receivedAt-old < WindowTicks(frequency))
            { ++localOverflow; overflowAt = receivedAt; }
            head = (head+1) % Capacity; --count;
        }
        records[(head+count) % Capacity] = p; ++count; return true;
    }
    Snapshot Read(std::uint64_t now) const
    {
        Snapshot s {};
        s.source = source; s.qpcFrequency = frequency; s.captureStartQpc = started;
        s.producedAtQpc = now; s.windowEndQpc = now; s.lastEventQpc = lastEvent; s.lastDisplayQpc = lastDisplay;
        s.state = frequency ? ObserverState::Running : ObserverState::Unavailable;
        s.etwEventsLost = eventsLost; s.etwBuffersLost = buffersLost;
        s.consumerOverflowedPresents = consumerOverflow; s.localOverflowedRecords = localOverflow;
        s.rejectedRecords = rejected;
        if (!frequency || now < started || now < lastReceipt || now < lastEvent)
        { s.flags |= ClockInvalid; return s; }
        const auto window = WindowTicks(frequency);
        s.windowStartQpc = std::max(started, now > window ? now-window : 0);
        const auto inWindow = [&](std::uint64_t at) { return at > s.windowStartQpc && at <= now; };
        const auto recentFault = [&](std::uint64_t at) { return at && now >= at && now-at <= window; };
        if (recentFault(lossAt)) s.flags |= WindowEventLoss;
        if (recentFault(overflowAt)) s.flags |= WindowOverflow;
        if (recentFault(invalidAt)) s.flags |= WindowInvalidRecord;
        double inputTotal = 0, frameTotal = 0;
        std::uint64_t inputSamples = 0, frameSamples = 0;
        for (std::size_t n = 0; n < count; ++n)
        {
            const auto& p = records[(head+n) % Capacity];
            if (inWindow(ReferenceTime(p)))
            {
                ++s.counts.observedPresents;
                if (p.lost) ++s.counts.lostPresents;
                else if (p.failed) ++s.counts.failedPresents;
                else if (p.finalState == FinalState::Discarded) ++s.counts.droppedPresents;
                else if (p.finalState == FinalState::Unknown || !p.displayCount) ++s.counts.unresolvedPresents;
            }
            if (p.lost || p.failed) continue;
            for (std::uint32_t i = 0; i < p.displayCount; ++i)
            {
                const auto& point = p.displays[i];
                const auto tagAt = point.qpc ? point.qpc : p.presentStartQpc;
                if (inWindow(tagAt))
                {
                    if (point.kind == FrameKind::Original) ++s.counts.taggedOriginal;
                    if (point.kind == FrameKind::XeFG) ++s.counts.taggedXeFG;
                }
                if (p.finalState != FinalState::Presented || !point.qpc || !inWindow(point.qpc)) continue;
                switch (point.kind)
                {
                case FrameKind::Original: ++s.counts.displayedOriginal; break;
                case FrameKind::XeFG: ++s.counts.displayedXeFG; break;
                case FrameKind::OtherGenerated: ++s.counts.displayedOtherGenerated; break;
                case FrameKind::Repeated: ++s.counts.displayedRepeated; break;
                default: ++s.counts.displayedUnknown; break;
                }
                // Only timestamps actually attached to this displayed original.
                // No CPU-present proxy, generated-frame copy, or guessed input carry.
                if (point.kind == FrameKind::Original)
                {
                    if (p.inputSampleQpc && p.inputSampleQpc <= point.qpc)
                    { inputTotal += 1000.0 * double(point.qpc-p.inputSampleQpc) / double(frequency); ++inputSamples; }
                    if (p.instrumentedStartQpc && p.instrumentedStartQpc <= point.qpc)
                    { frameTotal += 1000.0 * double(point.qpc-p.instrumentedStartQpc) / double(frequency); ++frameSamples; }
                }
            }
        }
        if (s.counts.displayedUnknown) s.flags |= HasUnknownFrameType;
        if (s.counts.displayedRepeated) s.flags |= HasRepeatedFrames;
        if (s.counts.droppedPresents) s.flags |= HasDroppedPresents;
        const bool completeWindow = !(s.flags & (WindowEventLoss | WindowOverflow | WindowInvalidRecord));
        const auto displayed = s.counts.displayedOriginal+s.counts.displayedXeFG+
                               s.counts.displayedOtherGenerated+s.counts.displayedUnknown;
        const auto span = now-s.windowStartQpc;
        if (completeWindow && displayed && span >= std::max<std::uint64_t>(1, frequency/10))
        {
            const double rate = double(frequency)/double(span);
            s.displayedFps = Known(double(displayed)*rate, displayed);
            if (s.counts.displayedOriginal) s.originalFps = Known(double(s.counts.displayedOriginal)*rate, s.counts.displayedOriginal);
            if (s.counts.displayedXeFG) s.xeFGFps = Known(double(s.counts.displayedXeFG)*rate, s.counts.displayedXeFG);
        }
        if (completeWindow && s.counts.displayedOriginal && !s.counts.displayedUnknown &&
            !s.counts.displayedOtherGenerated && !s.counts.failedPresents && !s.counts.lostPresents && !s.counts.unresolvedPresents)
            s.observedMultiplier = Known(double(s.counts.displayedOriginal+s.counts.displayedXeFG)/
                                         double(s.counts.displayedOriginal), s.counts.displayedOriginal);
        if (completeWindow && inputSamples) s.inputToDisplayMs = Known(inputTotal/double(inputSamples), inputSamples);
        if (completeWindow && frameSamples) s.frameStartToDisplayMs = Known(frameTotal/double(frameSamples), frameSamples);
        ApplyFreshness(s, now);
        return s;
    }
};
} // namespace Lemmylevni::Telemetry::Presentation
