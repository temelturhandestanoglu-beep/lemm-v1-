// PresentData API reference: GameTechDev/PresentMon commit
// 4e9d9badcca6d400781b65f82ad3abc0ea1df064. This executable consumes real ETW
// events out of process. It does not inject frame-type or latency evidence.
#include <telemetry/PresentationObserverClient.h>
#include <menu/LemmylevniTranslation.h>
#include "PresentDataAdapter.h"
#include <PresentData/PresentMonTraceConsumer.hpp>
#include <PresentData/PresentMonTraceSession.hpp>

#include <atomic>
#include <iostream>
#include <limits>
#include <memory>
#include <string>
#include <string_view>
#include <thread>
#include <vector>

namespace Observation = Lemmylevni::Telemetry::Presentation;
namespace Transport = Observation::Win32Transport;

#ifndef LEMMYLEVNI_PRESENTMON_REVISION
#error "Derleme sabitlenmiş PresentMon revision tanımını sağlamalıdır."
#endif
static_assert(std::string_view(Observation::PresentMonRevision) == LEMMYLEVNI_PRESENTMON_REVISION,
              "PresentMon build pin and wire backend revision disagree");

static_assert(static_cast<unsigned>(::FrameType::NotSet) == 0 && static_cast<unsigned>(::FrameType::Unspecified) == 1);
static_assert(static_cast<unsigned>(::FrameType::Application) == 2 && static_cast<unsigned>(::FrameType::Repeated) == 3);
static_assert(static_cast<unsigned>(::FrameType::Intel_XEFG) == 50 && static_cast<unsigned>(::FrameType::AMD_AFMF) == 100);
static_assert(static_cast<unsigned>(::PresentResult::Unknown) == 0 && static_cast<unsigned>(::PresentResult::Presented) == 1 &&
              static_cast<unsigned>(::PresentResult::Discarded) == 2);
static_assert(static_cast<unsigned>(::Runtime::DXGI) == 1 && static_cast<unsigned>(::Runtime::D3D9) == 2);

namespace
{
// Console diagnostics use the same central Turkish catalogue as the game UI.
// Technical command-line switches remain unchanged.
std::wstring UserText(const char* key)
{
    const auto* text=Lemmylevni::Locale::Translate(key);
    const auto bytes=static_cast<int>(std::strlen(text));
    const int length=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,text,bytes,nullptr,0);
    if(length<=0)return {};
    std::wstring result(static_cast<std::size_t>(length),L'\0');
    if(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,text,bytes,result.data(),length)!=length)return {};
    return result;
}
struct Arguments
{
    std::wstring mapping;
    std::uint64_t nonceHigh = 0, nonceLow = 0;
};
bool Number(std::wstring_view text, std::uint64_t& result)
{
    if (text.empty() || text.size() > 20) return false;
    result = 0;
    for (auto c : text)
    {
        if (c < L'0' || c > L'9') return false;
        const auto digit = static_cast<std::uint64_t>(c-L'0');
        if (result > (std::numeric_limits<std::uint64_t>::max()-digit)/10) return false;
        result = result*10+digit;
    }
    return true;
}
bool Parse(int argc, wchar_t** argv, Arguments& out)
{
    if (argc != 7) return false;
    bool map = false, high = false, low = false;
    for (int i = 1; i+1 < argc; i += 2)
    {
        const std::wstring_view option(argv[i]);
        if (option == L"--mapping" && !map) { out.mapping = argv[i+1]; map = true; }
        else if (option == L"--nonce-high" && !high) { if (!Number(argv[i+1], out.nonceHigh)) return false; high = true; }
        else if (option == L"--nonce-low" && !low) { if (!Number(argv[i+1], out.nonceLow)) return false; low = true; }
        else return false;
    }
    return map && high && low && Transport::ValidMappingName(out.mapping) && (out.nonceHigh || out.nonceLow);
}

// All potentially blocking session shutdown/join work lives in this helper,
// never on the game's render, menu, loader-lock or configuration thread.
class TraceWorker final
{
    PMTraceSession& session;
    std::thread worker;
    std::atomic<bool> finished {false};
    std::atomic<ULONG> result {ERROR_SUCCESS};
  public:
    explicit TraceWorker(PMTraceSession& s) : session(s) {}
    ~TraceWorker() { Stop(); }
    void Start()
    {
        const auto traceHandle = session.mTraceHandle;
        worker = std::thread([this, traceHandle] {
            auto handle = traceHandle;
            result.store(ProcessTrace(&handle, 1, nullptr, nullptr));
            finished.store(true);
        });
    }
    bool Finished() const { return finished.load(); }
    ULONG Result() const { return result.load(); }
    void Stop()
    {
        session.Stop();
        if (worker.joinable()) worker.join();
    }
};

int Run(const Arguments& args)
{
    Transport::Channel channel;
    Observation::Request request {};
    DWORD error = ERROR_SUCCESS;
    if (!channel.Open(args.mapping, args.nonceHigh, args.nonceLow, request, error))
    { std::wcerr << UserText("Gözlemci bağlantısı açılamadı: ") << error << L'\n'; return 2; }
    const auto pid = GetCurrentProcessId();
    if (!channel.ClaimWriter(pid))
    { std::wcerr << UserText("Bu gözlemci bağlantısına başka bir ölçüm süreci bağlı\n"); return 3; }
    std::uint64_t creation = 0, publication = 0;
    if (!Transport::CreationTime(GetCurrentProcess(), creation)) return 4;
    const auto captureStart = Transport::QpcNow();
    Observation::Snapshot current {};
    current.source = request.source; current.qpcFrequency = request.qpcFrequency;
    current.captureStartQpc = captureStart; current.windowStartQpc = captureStart;
    auto publish = [&](Observation::ObserverState state, DWORD code = ERROR_SUCCESS) {
        const auto now = Transport::QpcNow();
        current.producerProcessId = pid; current.producerCreationTime = creation;
        current.producedAtQpc = now; current.publicationSequence = ++publication;
        // The data window ends when the accumulator sampled it, not when IPC
        // publication finishes. Keep those clocks distinct.
        if (!current.windowEndQpc) current.windowEndQpc = now;
        current.state = state; current.errorCode = code;
        if (state != Observation::ObserverState::Running) Observation::InvalidateValues(current);
        channel.Publish(current);
    };
    publish(Observation::ObserverState::Starting);
    if (Transport::QpcFrequency() != request.qpcFrequency || !captureStart)
    { publish(Observation::ObserverState::ProtocolFailure, ERROR_INVALID_DATA); return 5; }
    Transport::Handle target, client;
    if (!Transport::OpenVerifiedProcess(request.source.processId, request.source.processCreationTime, target, error) ||
        !Transport::WindowBelongsTo(request.source.hwnd, request.source.processId))
    {
        publish(error == ERROR_ACCESS_DENIED ? Observation::ObserverState::PermissionDenied :
                Observation::ObserverState::TargetExited, error ? error : ERROR_INVALID_WINDOW_HANDLE);
        return 6;
    }
    if (!Transport::OpenVerifiedProcess(request.clientProcessId, request.clientCreationTime, client, error))
    { publish(Observation::ObserverState::Stopped, error); return 7; }
    if (WaitForSingleObject(channel.StopEvent(), 0) == WAIT_OBJECT_0)
    { publish(Observation::ObserverState::Stopped); return 0; }

    try
    {
        // Both queues are bounded. Capacity loss is published and invalidates the
        // current measurement window rather than silently inflating a multiplier.
        auto consumer = std::make_unique<PMTraceConsumer>(8192);
        consumer->mFilteredProcessIds = true;
        consumer->AddTrackedProcessForFiltering(request.source.processId);
        consumer->mTrackDisplay = true;
        consumer->mTrackFrameType = true;
        consumer->mTrackAppTiming = true;
        consumer->mTrackInput = true;
        consumer->mTrackGPU = false; // PresentData GPU metrics do not isolate XeFG work.
        consumer->mDeferralTimeLimit = request.qpcFrequency*2; // Same 2-second deferral as upstream console.
        PMTraceSession session;
        session.mPMConsumer = consumer.get();
        TraceWorker worker(session);
        const auto name = L"Lemmylevni.PresentData." + Transport::Hex(request.nonceHigh) + Transport::Hex(request.nonceLow);
        const auto started = session.Start(nullptr, name.c_str(), true);
        if (started != ERROR_SUCCESS)
        {
            publish(started == ERROR_ACCESS_DENIED || started == ERROR_PRIVILEGE_NOT_HELD ?
                    Observation::ObserverState::PermissionDenied : Observation::ObserverState::EtwFailure, started);
            // Never StopNamedTraceSession: an existing session is not ours.
            return 8;
        }
        if (session.mTimestampType != PMTraceSession::TIMESTAMP_TYPE_QPC ||
            session.mTimestampFrequency.QuadPart <= 0 ||
            std::uint64_t(session.mTimestampFrequency.QuadPart) != request.qpcFrequency)
        { publish(Observation::ObserverState::ProtocolFailure, ERROR_INVALID_DATA); return 9; }
        worker.Start();

        auto accumulator = std::make_unique<Observation::Accumulator>();
        Observation::StreamSelector streams(request.source);
        bool bound = false, statusAvailable = false;
        EtwStatus etw {};
        std::uint64_t lastStatusQuery = 0;
        std::vector<std::shared_ptr<PresentEvent>> events;
        std::vector<ProcessEvent> processEvents;
        events.reserve(8192); processEvents.reserve(32);
        const HANDLE wake[] = {channel.StopEvent(), client.Get(), target.Get()};
        Observation::ObserverState finalState = Observation::ObserverState::Stopped;
        DWORD finalCode = ERROR_SUCCESS;
        for (;;)
        {
            const auto wait = WaitForMultipleObjects(3, wake, FALSE, 50);
            if (wait == WAIT_OBJECT_0 || wait == WAIT_OBJECT_0+1) break;
            if (wait == WAIT_OBJECT_0+2) { finalState = Observation::ObserverState::TargetExited; break; }
            if (wait == WAIT_FAILED) { finalState = Observation::ObserverState::InternalFailure; finalCode = GetLastError(); break; }
            if (worker.Finished())
            {
                finalState = Observation::ObserverState::EtwFailure;
                finalCode = worker.Result() == ERROR_SUCCESS ? ERROR_OPERATION_ABORTED : worker.Result(); break;
            }
            const auto now = Transport::QpcNow();
            if (!now) { finalState = Observation::ObserverState::InternalFailure; finalCode = ERROR_INVALID_DATA; break; }
            // Drain process events too; the helper watches already-verified OS
            // handles for liveness and does not retain an unbounded process list.
            processEvents.clear(); consumer->DequeueProcessEvents(processEvents);
            events.clear(); consumer->DequeuePresentEvents(events);
            for (const auto& event : events)
            {
                if (!event) continue;
                if (static_cast<unsigned>(event->Runtime) == 1 && (event->PresentFlags & 1u)) continue;
                if (!streams.Consider(event->ProcessId, event->Hwnd, event->SwapChainAddress)) continue;
                if (!bound)
                {
                    if (!accumulator->Reset(streams.Selected(), request.qpcFrequency, captureStart)) continue;
                    bound = true;
                }
                Observation::Observation observation {};
                if (Observation::Adapter::Convert(*event, streams.Selected(), observation)) accumulator->Observe(observation, now);
            }
            if (!lastStatusQuery || now-lastStatusQuery >= request.qpcFrequency/4)
            {
                statusAvailable = session.QueryEtwStatus(&etw); lastStatusQuery = now;
                if (bound && !statusAvailable) accumulator->MarkStatusUnavailable(now);
            }
            if (bound)
            {
                accumulator->NotifyLoss(etw.mEtwEventsLost, etw.mEtwBuffersLost, consumer->GetNumOverflowedPresents(), now);
                current = accumulator->Read(now); current.streamEpoch = 1;
            }
            else
            {
                current = {}; current.source = request.source; current.qpcFrequency = request.qpcFrequency;
                current.captureStartQpc = captureStart; current.windowStartQpc = captureStart;
                current.etwEventsLost = etw.mEtwEventsLost; current.etwBuffersLost = etw.mEtwBuffersLost;
                current.consumerOverflowedPresents = consumer->GetNumOverflowedPresents();
            }
            if (!statusAvailable)
            { current.flags |= Observation::EtwStatusUnavailable; Observation::InvalidateValues(current); }
            current.candidateStreams = streams.Ambiguous() ? 2u : bound ? 1u : 0u;
            if (streams.Ambiguous()) current.flags |= Observation::StreamAmbiguous;
            publish(streams.Ambiguous() ? Observation::ObserverState::AmbiguousStream :
                    bound ? Observation::ObserverState::Running : Observation::ObserverState::WaitingForStream);
        }
        worker.Stop();
        publish(finalState, finalCode);
        return finalCode == ERROR_SUCCESS ? 0 : 10;
    }
    catch (...)
    {
        publish(Observation::ObserverState::InternalFailure, ERROR_UNHANDLED_EXCEPTION); return 11;
    }
}
} // namespace

int wmain(int argc, wchar_t** argv)
{
    Arguments args;
    if (!Parse(argc, argv, args))
    {
        std::wcerr << UserText("LemmylevniPresentationObserver --mapping <bağlantı> --nonce-high <ondalık> --nonce-low <ondalık>\n"
                      "Bu yerel bağlantıyı oyun menüsünden başlatın. Hedef süreç açıkça seçilir; PID tahmin edilmez.\n");
        return 1;
    }
    return Run(args);
}
