// R7 test driver: production bodies and the R4 renderer remain byte-identical.
// Only the deterministic NGX test backend runs. No private host/model is loaded.
#define main LemmylevniR4Main
#include "../game-simulation/driver.cpp"
#undef main

static void VerifyDxgiFilter(IDXGIInfoQueue* info)
{
    SIZE_T size = 0;
    Hr(info->GetStorageFilter(DXGI_DEBUG_ALL, nullptr, &size), "R7 DXGI filter size");
    Require(size >= sizeof(DXGI_INFO_QUEUE_FILTER) && size <= 65536, "R7 DXGI filter size bounds");
    std::vector<BYTE> bytes(size);
    auto* f = reinterpret_cast<DXGI_INFO_QUEUE_FILTER*>(bytes.data());
    Hr(info->GetStorageFilter(DXGI_DEBUG_ALL, f, &size), "R7 DXGI filter readback");
    Require(f->AllowList.NumSeverities == 2 && !f->AllowList.NumCategories && !f->AllowList.NumIDs &&
            !f->DenyList.NumSeverities && !f->DenyList.NumCategories && !f->DenyList.NumIDs,
            "R7 DXGI exact serious storage filter");
    const auto a = f->AllowList.pSeverityList[0], b = f->AllowList.pSeverityList[1];
    Require((a == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR && b == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION) ||
            (b == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR && a == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION),
            "R7 DXGI severity pair");
}

static void VerifyD3DFilter(ID3D12InfoQueue* info)
{
    SIZE_T size = 0;
    Hr(info->GetStorageFilter(nullptr, &size), "R7 D3D12 filter size");
    Require(size >= sizeof(D3D12_INFO_QUEUE_FILTER) && size <= 65536, "R7 D3D12 filter size bounds");
    std::vector<BYTE> bytes(size);
    auto* f = reinterpret_cast<D3D12_INFO_QUEUE_FILTER*>(bytes.data());
    Hr(info->GetStorageFilter(f, &size), "R7 D3D12 filter readback");
    Require(f->AllowList.NumSeverities == 2 && !f->AllowList.NumCategories && !f->AllowList.NumIDs &&
            !f->DenyList.NumSeverities && !f->DenyList.NumCategories && !f->DenyList.NumIDs,
            "R7 D3D12 exact serious storage filter");
    const auto a = f->AllowList.pSeverityList[0], b = f->AllowList.pSeverityList[1];
    Require((a == D3D12_MESSAGE_SEVERITY_ERROR && b == D3D12_MESSAGE_SEVERITY_CORRUPTION) ||
            (b == D3D12_MESSAGE_SEVERITY_ERROR && a == D3D12_MESSAGE_SEVERITY_CORRUPTION),
            "R7 D3D12 severity pair");
}

static void ArmDiagnostics(Device& d)
{
    ComPtr<ID3D12Debug> debug;
    Hr(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "R7 mandatory D3D12 debug layer");
    Require(d.info && d.callbacks && d.registered, "R7 mandatory D3D12 info queue and live callback");
    D3D12_MESSAGE_SEVERITY dseverities[] = {D3D12_MESSAGE_SEVERITY_CORRUPTION, D3D12_MESSAGE_SEVERITY_ERROR};
    D3D12_INFO_QUEUE_FILTER df{};
    df.AllowList.NumSeverities = 2; df.AllowList.pSeverityList = dseverities;
    Hr(d.info->PushStorageFilter(&df), "R7 D3D12 owned serious filter");
    VerifyD3DFilter(d.info.Get());
    DXGI_INFO_QUEUE_MESSAGE_SEVERITY xseverities[] = {
        DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION, DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR};
    DXGI_INFO_QUEUE_FILTER xf{};
    xf.AllowList.NumSeverities = 2; xf.AllowList.pSeverityList = xseverities;
    Hr(d.dxgi->PushStorageFilter(DXGI_DEBUG_ALL, &xf), "R7 DXGI owned serious filter");
    VerifyDxgiFilter(d.dxgi.Get());
    // Make the live observer independent of storage/retrieval filtering.
    Hr(d.callbacks->UnregisterMessageCallback(d.cookie), "R7 replace callback");
    d.registered = false;
    Hr(d.callbacks->RegisterMessageCallback(LiveD3DMessage, D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS,
                                           nullptr, &d.cookie), "R7 unfiltered D3D12 callback");
    d.registered = true;
    Require(d.info->GetNumMessagesDiscardedByMessageCountLimit() == 0 &&
            d.dxgi->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_ALL) == 0,
            "R7 diagnostic loss before first chain");
    Event("diagnostic_setup", ",\"d3d12Debug\":true,\"d3d12Info\":true,\"d3d12Callback\":true,\"d3d12FilterApplied\":true");
}

static void AuditD3D(Device& d)
{
    VerifyD3DFilter(d.info.Get());
    VerifyDxgiFilter(d.dxgi.Get());
    const auto stored = d.info->GetNumStoredMessages();
    const auto retrieved = d.info->GetNumStoredMessagesAllowedByRetrievalFilter();
    const auto allowed = d.info->GetNumMessagesAllowedByStorageFilter();
    const auto denied = d.info->GetNumMessagesDeniedByStorageFilter();
    const auto lost = d.info->GetNumMessagesDiscardedByMessageCountLimit();
    Event("d3d12_audit", std::format(
        ",\"filterApplied\":true,\"callback\":{},\"stored\":{},\"retrieved\":{},\"allowed\":{},\"denied\":{},\"discarded\":{},\"liveSerious\":{}",
        d.registered, stored, retrieved, allowed, denied, lost, callbackErrors.load()));
    Require(d.registered && stored == 0 && retrieved == 0 && allowed >= stored && lost == 0 &&
            callbackErrors.load() == 0, "R7 D3D12 errors, lost messages or unavailable observer");
}

static void AuditAfterDevice(IDXGIInfoQueue* observer)
{
    // This is a snapshot of messages still visible after device destruction.
    // DXGI_DEBUG_ALL counters can decrease across that lifetime boundary; an
    // external observer does not prove that destroyed producers' history survives.
    // The lossless chain-lifetime assertion was taken while Device was alive.
    VerifyDxgiFilter(observer);
    const auto stored = observer->GetNumStoredMessages(DXGI_DEBUG_ALL);
    const auto retrieved = observer->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_ALL);
    const auto allowed = observer->GetNumMessagesAllowedByStorageFilter(DXGI_DEBUG_ALL);
    const auto denied = observer->GetNumMessagesDeniedByStorageFilter(DXGI_DEBUG_ALL);
    const auto lost = observer->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_ALL);
    unsigned errors = 0;
    for (UINT64 i = 0; i < retrieved; ++i) {
        SIZE_T size = 0;
        Hr(observer->GetMessage(DXGI_DEBUG_ALL, i, nullptr, &size), "R7 final DXGI message size");
        Require(size >= sizeof(DXGI_INFO_QUEUE_MESSAGE) && size <= 65536, "R7 final DXGI message bounds");
        std::vector<BYTE> bytes(size);
        auto* message = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(bytes.data());
        Hr(observer->GetMessage(DXGI_DEBUG_ALL, i, message, &size), "R7 final DXGI message");
        if (message->Severity <= DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR) ++errors;
        std::fprintf(stderr, "R7 FINAL DXGI severity=%u id=%u %s\n", unsigned(message->Severity),
                     unsigned(message->ID), message->pDescription);
    }
    Event("post_destroy_dxgi", std::format(
        ",\"stored\":{},\"retrieved\":{},\"allowed\":{},\"denied\":{},\"discarded\":{},\"errors\":{}",
        stored, retrieved, allowed, denied, lost, errors));
    Require(stored == 0 && retrieved == 0 && allowed >= stored && lost == 0 && errors == 0,
            "R7 DXGI post-device destruction error or lost message");
}

struct R7Counts {
    unsigned cycles = 0, epochsA = 1, groupsA = 0, groupsB = 0;
    long long groupWorkUs = 0;
};

static R7Counts RunRenderedChurn(Device& d, bool smoke)
{
    R7Counts counts;
    Event("r7_begin", std::format(",\"schema\":1,\"mode\":\"{}\",\"privateHost\":false,\"physicalGpu\":false", smoke ? "smoke" : "soak"));
    auto open = [&](char label, unsigned epoch, unsigned lastFrame) {
        Event("incarnation", std::format(",\"chain\":\"{}\",\"epoch\":{},\"lastFrame\":{}", label, epoch, lastFrame));
        auto result = std::make_unique<Chain>(d, label);
        result->frame = lastFrame;
        result->Probes();
        return result;
    };
    auto a = open('A', 1, 0), b = open('B', 1, 0);
    const auto bQueue = Identity(b->queue.Get()), bList = Identity(b->list.Get());
    const auto bFeature = b->feature;
    auto group = [&](Chain& chain, unsigned mult, bool capture = false) {
        // The R4 fixture group loop, with its exact work interval also accumulated.
        // Image and every pinned production provider/interop/Present body are unchanged.
        const auto begin = Micros();
        ++chain.frame;
        Stage("source Image", [&] { chain.Image(-1, mult, capture); });
        for (unsigned i = 0; i < mult - 1; ++i)
            Stage("generated Image", [&] { chain.Image(i, mult, capture && i == 0); });
        const auto end = Micros();
        Event("group", chain.Prefix() + std::format(",\"frame\":{},\"mult\":{},\"beginUs\":{},\"endUs\":{},\"workUs\":{}",
              chain.frame, mult, begin, end, end - begin), end / 1000);
        trace.flush();
        counts.groupWorkUs += end - begin;
        if (chain.id == 'A') ++counts.groupsA; else ++counts.groupsB;
    };
    auto destroy = [&](std::unique_ptr<Chain>& chain, unsigned epoch) {
        const char label = chain->id;
        const unsigned lastFrame = chain->frame;
        chain->Retire();
        chain.reset(); // All source/readback/list/allocator/fence/queue owners die here.
        Event("destroyed", std::format(",\"chain\":\"{}\",\"epoch\":{},\"lastFrame\":{}", label, epoch, lastFrame));
        transitionTrace = smoke;
        return lastFrame;
    };
    long long firstCompleted = -1;
    long long firstCycleGroupWork = 0;
    for (;;) {
        const unsigned cycle = ++counts.cycles;
        transitionTrace = smoke;
        const auto begin = Micros();
        Event("cycle_begin", std::format(",\"cycle\":{}", cycle));
        group(*a, 2 + (cycle - 1) % 5, smoke && cycle == 1);
        group(*b, 2 + (cycle + 1) % 5, smoke && cycle == 1);
        if (cycle % 2 == 0) {
            a->Resize(cycle % 4 == 2 ? 640 : 320, cycle % 4 == 2 ? 360 : 180);
            group(*a, 2 + (cycle + 1) % 5, smoke && cycle == 2);
        }
        if (cycle % 3 == 0) {
            b->Resize(cycle % 6 == 3 ? 384 : 320, cycle % 6 == 3 ? 216 : 180);
            group(*b, 2 + (cycle + 1) % 5, smoke && cycle == 3);
        }
        if (cycle % 4 == 0) {
            const auto lastA = destroy(a, counts.epochsA);
            Require(Identity(b->queue.Get()) == bQueue && Identity(b->list.Get()) == bList &&
                    b->feature == bFeature, "R7 B identity changed after full A destruction");
            group(*b, 4);
            Event("survivor", std::format(",\"chain\":\"B\",\"epoch\":1,\"queue\":{},\"frame\":{}", bQueue, b->frame));
            a = open('A', ++counts.epochsA, lastA);
            group(*a, 3, smoke && cycle == 4);
        }
        const auto end = Micros();
        Event("cycle_end", std::format(",\"cycle\":{},\"beginUs\":{},\"endUs\":{},\"workUs\":{}",
              cycle, begin, end, end - begin), end / 1000);
        trace.flush();
        if (firstCompleted < 0) {
            firstCompleted = end;
            firstCycleGroupWork = counts.groupWorkUs;
        }
        if (smoke ? cycle == 12 : cycle >= 12 && end - firstCompleted >= 300'000'000 &&
                                    counts.groupWorkUs - firstCycleGroupWork >= 300'000'000) break;
    }
    destroy(a, counts.epochsA);
    destroy(b, 1);
    return counts;
}

int main(int argc, char** argv)
{
    try {
        std::string mode;
        fs::path out;
        Require(argc == 5, "R7 expects --mode smoke|soak --out new.jsonl");
        for (int i = 1; i < argc; i += 2) {
            const std::string key = argv[i];
            if (key == "--mode") mode = argv[i + 1];
            else if (key == "--out") out = argv[i + 1];
            else throw std::runtime_error("R7 unknown argument");
        }
        Require((mode == "smoke" || mode == "soak") && !out.empty() && !fs::exists(out), "R7 mode/new output");
        smokeTrace = mode == "smoke";
        directory = out.parent_path();
        trace.open(out, std::ios::binary);
        Event("start", std::format(",\"case\":\"r7-{}\",\"pid\":{},\"displayObserved\":false", mode, GetCurrentProcessId()));
        // Deliberately outlives all Device members and every Chain reference.
        // This preserves access, not a guarantee of destroyed producers' history.
        ComPtr<IDXGIInfoQueue> externalObserver;
        Hr(DXGIGetDebugInterface1(0, IID_PPV_ARGS(&externalObserver)), "R7 external DXGI observer");
        R7Counts counts;
        {
            Device device;
            ArmDiagnostics(device);
            counts = RunRenderedChurn(device, smokeTrace);
            AuditD3D(device); // All chains are destroyed; device remains for D3D12 inspection.
            device.CheckDebug();
        }
        AuditAfterDevice(externalObserver.Get());
        Require(callbackErrors.load() == 0, "R7 late D3D12 serious callback");
        Event("r7_end", std::format(",\"cycles\":{},\"epochsA\":{},\"groupsA\":{},\"groupsB\":{},\"groupWorkUs\":{},\"privateHost\":false,\"physicalGpu\":false",
              counts.cycles, counts.epochsA, counts.groupsA, counts.groupsB, counts.groupWorkUs));
        Event("end");
        trace.close();
        Require(!trace.fail(), "R7 final trace close");
        return 0;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "R7_FAIL %s\n", error.what());
        if (trace.is_open()) {
            try { Event("failed"); trace.flush(); } catch (...) {}
        }
        return 17;
    }
}
