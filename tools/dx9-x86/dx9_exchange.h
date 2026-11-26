#pragma once
#include "dx9_wire.h"
#include <chrono>

namespace dx9wire
{
// A bridge has one permanent instance. Only the worker touches OVERLAPPED I/O;
// losing the gameplay deadline never cancels a partial post or discards ACK bytes.
class Exchange
{
    Handle pipe, peer, finished, posted;
    std::array<unsigned char, sizeof(LifecycleFrame)> body {};
    uint32_t bytes = 0;
    uint64_t started = 0, hard = 0;
    bool success = false, sent = false;
    uint64_t receivedAt = 0;
    using Clock = std::chrono::steady_clock;

    static VOID CALLBACK Run(PTP_CALLBACK_INSTANCE, void* context)
    {
        auto& op = *static_cast<Exchange*>(context);
        const auto begin = Clock::now();
        op.sent = PostUntil(op.pipe.value, op.peer.value, op.kind, op.body.data(), op.bytes, op.hard);
        op.sendMs = std::chrono::duration<double, std::milli>(Clock::now() - begin).count();
        SetEvent(op.posted.value);
        const auto wait = Clock::now();
        if (op.sent && op.kind == Kind::LifecycleFrame)
        {
            LifecycleFrame request;
            std::memcpy(&request, op.body.data(), sizeof(request));
            LifecycleAck response;
            op.success = TransferUntil(op.pipe.value, op.peer.value, &response, sizeof(response), false, op.hard, true) &&
                response.ack.header.magic == Magic && response.ack.header.version == Version &&
                response.ack.header.kind == op.kind && response.ack.header.bytes == sizeof(response) - sizeof(Header) &&
                request.key == response.key && response.ack.generation == request.key.generation &&
                response.ack.frame == request.frame.id && response.completedAt >= op.started && response.completedAt &&
                response.completedAt <= op.hard && response.completedAt <= GetTickCount64();
            if (op.success)
            {
                op.ack = response.ack;
                op.completedAt = response.completedAt;
            }
        }
        else if (op.sent)
        {
            op.success = CollectUntil(op.pipe.value, op.peer.value, op.kind, op.ack, op.hard);
            op.completedAt = GetTickCount64();
        }
        op.receivedAt = GetTickCount64();
        op.waitMs = std::chrono::duration<double, std::milli>(Clock::now() - wait).count();
        // Also enforce hard expiry when the game stops polling (occlusion, resize or pause).
        if (!op.success && WaitForSingleObject(op.peer.value, 0) != WAIT_OBJECT_0)
            TerminateProcess(op.peer.value, ERROR_TIMEOUT);
        op.pipe.reset();
        op.peer.reset();
        SetEvent(op.finished.value); // final access; game may immediately dispatch the next request
    }

  public:
    Kind kind = Kind::Hello;
    Ack ack {};
    uint64_t completedAt = 0;
    double sendMs = 0, waitMs = 0;
    bool active = false, discarded = false;
    uint64_t soft = 0;

    bool Begin(HANDLE sourcePipe, HANDLE sourcePeer, Kind next, const void* input, uint32_t size,
               uint64_t firstTick, uint64_t softLimit, uint64_t hardLimit)
    {
        if (active || !Remaining(softLimit) || size > body.size() || size != BodyBytes(next)) return false;
        if (!finished) finished.reset(CreateEventW(nullptr, TRUE, FALSE, nullptr));
        if (!posted) posted.reset(CreateEventW(nullptr, TRUE, FALSE, nullptr));
        if (!finished || !posted) return false;
        const auto process = GetCurrentProcess();
        if (!DuplicateHandle(process, sourcePipe, process, &pipe.value, 0, FALSE, DUPLICATE_SAME_ACCESS) ||
            !DuplicateHandle(process, sourcePeer, process, &peer.value, 0, FALSE, DUPLICATE_SAME_ACCESS))
        {
            pipe.reset();
            peer.reset();
            return false;
        }
        if (size) std::memcpy(body.data(), input, size);
        bytes = size;
        kind = next;
        started = firstTick;
        soft = softLimit;
        hard = hardLimit;
        completedAt = 0;
        success = discarded = false;
        ResetEvent(finished.value);
        ResetEvent(posted.value);
        active = TrySubmitThreadpoolCallback(Run, this, nullptr) != FALSE;
        if (!active) { pipe.reset(); peer.reset(); }
        return active;
    }
    bool Posted() const
    {
        return WaitForSingleObject(posted.value, Remaining(soft)) == WAIT_OBJECT_0 && sent;
    }
    enum class State { Pending, Ready, Fault };
    State Poll(uint64_t callbackLimit)
    {
        const auto until = discarded ? GetTickCount64() : (std::min)(soft, callbackLimit);
        if (WaitForSingleObject(finished.value, Remaining(until)) != WAIT_OBJECT_0)
        {
            discarded = true;
            return Remaining(hard) ? State::Pending : State::Fault;
        }
        active = false;
        discarded |= completedAt > soft || receivedAt > soft;
        return success ? State::Ready : State::Fault;
    }
};
}
