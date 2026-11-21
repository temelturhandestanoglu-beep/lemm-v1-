// Lemmylevni 2.0 - isolated DXGI severity positive/negative control.
// Runs only in Windows native CI; not a product, driver, or vendor/model probe.
// Changes no production files. All messages are *injected test fixtures*.
#include <windows.h>
#include <dxgi1_6.h>
#include <dxgidebug.h>
#include <wrl/client.h>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "dxguid.lib")

using Microsoft::WRL::ComPtr;
namespace {
void Must(HRESULT hr, const char* name) {
    if (FAILED(hr)) {
        std::fprintf(stderr, "CALL_FAILED %s 0x%08lx\n", name, static_cast<unsigned long>(hr));
        throw std::runtime_error(name);
    }
}
bool HasMessage(IDXGIInfoQueue* queue, DXGI_DEBUG_ID producer,
                DXGI_INFO_QUEUE_MESSAGE_SEVERITY severity, const char* marker) {
    const UINT64 count = queue->GetNumStoredMessagesAllowedByRetrievalFilters(producer);
    for (UINT64 i = 0; i < count; ++i) {
        SIZE_T bytes = 0;
        const HRESULT sizeHr = queue->GetMessage(producer, i, nullptr, &bytes);
        if (FAILED(sizeHr) || bytes < sizeof(DXGI_INFO_QUEUE_MESSAGE) || bytes > 65536)
            throw std::runtime_error("GetMessage size invalid");
        std::vector<BYTE> buffer(bytes);
        auto* msg = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(buffer.data());
        Must(queue->GetMessage(producer, i, msg, &bytes), "GetMessage");
        if (msg->Severity == severity && msg->pDescription &&
            std::strstr(msg->pDescription, marker)) return true;
    }
    return false;
}
bool FilterHas(IDXGIInfoQueue* queue, DXGI_INFO_QUEUE_MESSAGE_SEVERITY value) {
    SIZE_T length = 0;
    const HRESULT sizeHr = queue->GetStorageFilter(DXGI_DEBUG_ALL, nullptr, &length);
    if (FAILED(sizeHr) || length < sizeof(DXGI_INFO_QUEUE_FILTER) || length > 65536)
        throw std::runtime_error("GetStorageFilter sizing");
    std::vector<BYTE> bytes(length);
    auto* filter = reinterpret_cast<DXGI_INFO_QUEUE_FILTER*>(bytes.data());
    Must(queue->GetStorageFilter(DXGI_DEBUG_ALL, filter, &length), "GetStorageFilter");
    if (filter->AllowList.NumSeverities > 10)
        throw std::runtime_error("unexpected severity count");
    for (UINT i = 0; i < filter->AllowList.NumSeverities; ++i)
        if (filter->AllowList.pSeverityList[i] == value) return true;
    return false;
}
}
int main(int argc, char** argv) {
    try {
        if (argc != 2) return 2;
        const std::string mode = argv[1];
        if (mode != "pass" && mode != "deny-serious" && mode != "overflow") return 2;
        ComPtr<IDXGIInfoQueue> queue;
        Must(DXGIGetDebugInterface1(0, IID_PPV_ARGS(&queue)), "DXGIGetDebugInterface1");
        if (!queue) return 91;
        // This is an isolated child process. Clear only before injections,
        // never erase a message to achieve a passing result.
        queue->ClearStoredMessages(DXGI_DEBUG_ALL);
        Must(queue->SetMessageCountLimit(DXGI_DEBUG_DXGI, mode == "overflow" ? 1 : 1024),
             "SetMessageCountLimit");
        DXGI_INFO_QUEUE_MESSAGE_SEVERITY serious[] = {
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION,
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR
        };
        DXGI_INFO_QUEUE_MESSAGE_SEVERITY warning[] = {DXGI_INFO_QUEUE_MESSAGE_SEVERITY_WARNING};
        DXGI_INFO_QUEUE_FILTER filter{};
        filter.AllowList.NumSeverities = mode == "deny-serious" ? 1u : 2u;
        filter.AllowList.pSeverityList = mode == "deny-serious" ? warning : serious;
        Must(queue->AddStorageFilterEntries(DXGI_DEBUG_ALL, &filter), "AddStorageFilterEntries");
        const bool allowedError = FilterHas(queue.Get(), DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR);
        const bool allowedCorruption = FilterHas(queue.Get(), DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION);
        const UINT64 startAllowed = queue->GetNumMessagesAllowedByStorageFilter(DXGI_DEBUG_DXGI);
        const UINT64 startDenied = queue->GetNumMessagesDeniedByStorageFilter(DXGI_DEBUG_DXGI);
        const UINT64 startDiscarded = queue->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_DXGI);

        // Feed the same DXGI producer and INFO_QUEUE interface used by the
        // R4 filter; no dummy queue and no edited trace/post-filter removal.
        Must(queue->AddMessage(DXGI_DEBUG_DXGI, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_EXECUTION,
                               DXGI_INFO_QUEUE_MESSAGE_SEVERITY_WARNING, 0, "LL20_CANARY_WARNING"),
             "AddMessage warning");
        Must(queue->AddMessage(DXGI_DEBUG_DXGI, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_EXECUTION,
                               DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR, 0, "LL20_CANARY_ERROR"),
             "AddMessage error");
        Must(queue->AddMessage(DXGI_DEBUG_DXGI, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_EXECUTION,
                               DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION, 0, "LL20_CANARY_CORRUPTION"),
             "AddMessage corruption");

        const UINT64 stored = queue->GetNumStoredMessages(DXGI_DEBUG_DXGI);
        const UINT64 retrieval = queue->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_DXGI);
        const UINT64 allowed = queue->GetNumMessagesAllowedByStorageFilter(DXGI_DEBUG_DXGI) - startAllowed;
        const UINT64 denied = queue->GetNumMessagesDeniedByStorageFilter(DXGI_DEBUG_DXGI) - startDenied;
        const UINT64 discarded = queue->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_DXGI) - startDiscarded;
        const bool sawWarning = HasMessage(queue.Get(), DXGI_DEBUG_DXGI,
                                           DXGI_INFO_QUEUE_MESSAGE_SEVERITY_WARNING, "LL20_CANARY_WARNING");
        const bool sawError = HasMessage(queue.Get(), DXGI_DEBUG_DXGI,
                                         DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR, "LL20_CANARY_ERROR");
        const bool sawCorruption = HasMessage(queue.Get(), DXGI_DEBUG_DXGI,
                                              DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION, "LL20_CANARY_CORRUPTION");
        const bool good = allowedError && allowedCorruption && !sawWarning &&
                          sawError && sawCorruption && denied >= 1 && allowed >= 2 &&
                          discarded == 0 && stored >= 2 && retrieval >= 2;
        std::printf(
            "{\"schema\":\"Lemmylevni.DxgiCanary.1\",\"mode\":\"%s\","
            "\"filterError\":%s,\"filterCorruption\":%s,"
            "\"sawWarning\":%s,\"sawError\":%s,\"sawCorruption\":%s,"
            "\"stored\":%llu,\"retrieval\":%llu,\"allowedDelta\":%llu,"
            "\"deniedDelta\":%llu,\"discardedDelta\":%llu,"
            "\"pass\":%s}\n",
            mode.c_str(), allowedError?"true":"false", allowedCorruption?"true":"false",
            sawWarning?"true":"false", sawError?"true":"false", sawCorruption?"true":"false",
            static_cast<unsigned long long>(stored), static_cast<unsigned long long>(retrieval),
            static_cast<unsigned long long>(allowed), static_cast<unsigned long long>(denied),
            static_cast<unsigned long long>(discarded), good?"true":"false");
        return good ? 0 : 17;
    } catch (const std::exception& ex) {
        std::fprintf(stderr, "EXCEPTION %s\n", ex.what());
        return 91;
    }
}
