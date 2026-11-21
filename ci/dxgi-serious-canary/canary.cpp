// Lemmylevni 2.0 R5 — isolated DXGI filter positive-control, not product code.
// All ERROR/CORRUPTION messages below are deliberately injected test messages.
// The R4 simulation records zero serious messages, but had no positive witness
// proving that its storage filter would actually retain a serious producer event.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dxgidebug.h>
#include <wrl/client.h>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;
static void Require(bool result, const char* message) {
    if (!result) throw std::runtime_error(message);
}
static void Hr(HRESULT result, const char* message) { Require(SUCCEEDED(result), message); }
static bool Contains(const std::string& actual, const char* marker) {
    return actual.find(marker) != std::string::npos;
}
int main(int argc, char** argv) {
    try {
        Require(argc == 2, "expected scope: all | producer");
        const std::string scope = argv[1];
        Require(scope == "all" || scope == "producer", "invalid scope");
        const DXGI_DEBUG_ID id = DXGI_DEBUG_DXGI;
        const DXGI_DEBUG_ID filterId = scope == "all" ? DXGI_DEBUG_ALL : id;
        ComPtr<IDXGIInfoQueue> queue;
        Hr(DXGIGetDebugInterface1(0, IID_PPV_ARGS(&queue)), "DXGI debug queue unavailable");
        Require(queue != nullptr, "null info queue");
        // R4's exact policy: storage filter, NOT retrieval filter.
        DXGI_INFO_QUEUE_MESSAGE_SEVERITY serious[] = {
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION,
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR
        };
        DXGI_INFO_QUEUE_FILTER filter{};
        filter.AllowList.NumSeverities = 2;
        filter.AllowList.pSeverityList = serious;
        Hr(queue->AddStorageFilterEntries(filterId, &filter), "storage filter install");
        SIZE_T bytes = 0;
        Hr(queue->GetStorageFilter(filterId, nullptr, &bytes), "storage filter size");
        Require(bytes >= sizeof(DXGI_INFO_QUEUE_FILTER) && bytes <= 4096,
                "storage filter data size");
        std::vector<unsigned char> data(bytes);
        auto* read = reinterpret_cast<DXGI_INFO_QUEUE_FILTER*>(data.data());
        Hr(queue->GetStorageFilter(filterId, read, &bytes), "storage filter read");
        bool allowsError = false, allowsCorruption = false;
        Require(read->AllowList.NumSeverities <= 32, "invalid severity-list size");
        for (UINT i=0; i<read->AllowList.NumSeverities; ++i) {
            const auto severity = read->AllowList.pSeverityList[i];
            allowsError |= severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR;
            allowsCorruption |= severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION;
        }

        const UINT64 beforeRead = queue->GetNumStoredMessagesAllowedByRetrievalFilters(id);
        const UINT64 beforeStored = queue->GetNumStoredMessages(id);
        const UINT64 beforeAllowed = queue->GetNumMessagesAllowedByStorageFilter(id);
        const UINT64 beforeDenied = queue->GetNumMessagesDeniedByStorageFilter(id);
        const UINT64 beforeDiscard = queue->GetNumMessagesDiscardedByMessageCountLimit(id);
        // Never clear the queue. This process is dedicated to calibration.
        Hr(queue->AddMessage(id, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_MISCELLANEOUS,
                             DXGI_INFO_QUEUE_MESSAGE_SEVERITY_WARNING, 75101,
                             "LEMMY_R5_WARNING_SHOULD_BE_DENIED"), "inject warning");
        Hr(queue->AddMessage(id, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_MISCELLANEOUS,
                             DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR, 75102,
                             "LEMMY_R5_ERROR_MUST_BE_VISIBLE"), "inject error");
        Hr(queue->AddMessage(id, DXGI_INFO_QUEUE_MESSAGE_CATEGORY_MISCELLANEOUS,
                             DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION, 75103,
                             "LEMMY_R5_CORRUPTION_MUST_BE_VISIBLE"), "inject corruption");

        const UINT64 afterRead = queue->GetNumStoredMessagesAllowedByRetrievalFilters(id);
        const UINT64 afterStored = queue->GetNumStoredMessages(id);
        const UINT64 afterAllowed = queue->GetNumMessagesAllowedByStorageFilter(id);
        const UINT64 afterDenied = queue->GetNumMessagesDeniedByStorageFilter(id);
        const UINT64 afterDiscard = queue->GetNumMessagesDiscardedByMessageCountLimit(id);
        Require(afterRead >= beforeRead && afterStored >= beforeStored &&
                afterAllowed >= beforeAllowed && afterDenied >= beforeDenied &&
                afterDiscard >= beforeDiscard, "DXGI counter underflow");
        unsigned errorSeen=0, corruptionSeen=0, warningSeen=0;
        for (UINT64 index=beforeRead; index<afterRead; ++index) {
            SIZE_T length = 0;
            const HRESULT sized = queue->GetMessage(id, index, nullptr, &length);
            Require(SUCCEEDED(sized) && length >= sizeof(DXGI_INFO_QUEUE_MESSAGE) &&
                    length < 64*1024, "message read length");
            std::vector<unsigned char> buffer(length);
            auto* message = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(buffer.data());
            Hr(queue->GetMessage(id, index, message, &length), "GetMessage body");
            Require(message->pDescription != nullptr, "null description");
            const std::string description(message->pDescription);
            if (Contains(description, "LEMMY_R5_ERROR_MUST_BE_VISIBLE")) {
                Require(message->Severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR,
                        "injected ERROR changed severity");
                ++errorSeen;
            }
            if (Contains(description, "LEMMY_R5_CORRUPTION_MUST_BE_VISIBLE")) {
                Require(message->Severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION,
                        "injected CORRUPTION changed severity");
                ++corruptionSeen;
            }
            warningSeen += Contains(description, "LEMMY_R5_WARNING_SHOULD_BE_DENIED");
        }
        const auto storedDelta = afterStored-beforeStored;
        const auto readableDelta = afterRead-beforeRead;
        const auto allowedDelta = afterAllowed-beforeAllowed;
        const auto deniedDelta = afterDenied-beforeDenied;
        const auto discardedDelta = afterDiscard-beforeDiscard;
        // Serialized before acceptance check so a Windows failure leaves useful
        // raw counters. This is a positive-control process; serious messages
        // here are expected, never counted as product DXGI failures.
        const bool ok = allowsError && allowsCorruption &&
            errorSeen == 1 && corruptionSeen == 1 && warningSeen == 0 &&
            storedDelta == 2 && readableDelta == 2 &&
            allowedDelta >= 2 && deniedDelta >= 1 && discardedDelta == 0;
        std::cout << "{\"schema\":1,\"scope\":\"" << scope
                  << "\",\"producer\":\"DXGI_DEBUG_DXGI\""
                  << ",\"syntheticOnly\":true,\"productRuntime\":false"
                  << ",\"filterError\":" << (allowsError?"true":"false")
                  << ",\"filterCorruption\":" << (allowsCorruption?"true":"false")
                  << ",\"errorSeen\":" << errorSeen
                  << ",\"corruptionSeen\":" << corruptionSeen
                  << ",\"warningSeen\":" << warningSeen
                  << ",\"storedDelta\":" << storedDelta
                  << ",\"readableDelta\":" << readableDelta
                  << ",\"allowedDelta\":" << allowedDelta
                  << ",\"deniedDelta\":" << deniedDelta
                  << ",\"discardedDelta\":" << discardedDelta
                  << ",\"passed\":" << (ok?"true":"false") << "}\n";
        return ok ? 0 : 17;
    } catch (const std::exception& e) {
        std::cerr << "R5 DXGI canary infrastructure failure: " << e.what() << "\n";
        return 18;
    }
}
