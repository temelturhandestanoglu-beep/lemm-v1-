#pragma once
#include "dx9_wire.h"
#include <chrono>

namespace dx9wire
{
// A bridge has one permanent instance. Only the worker touches OVERLAPPED I/O;
// losing the gameplay deadline never cancels a partial post or discards ACK bytes.
class Exchange
{
  public:
    enum class Stage { None, Post, Read, Validation };
    enum AckMismatch : uint32_t
    {
        AckMagic = 1u << 0, AckVersion = 1u << 1, AckKind = 1u << 2, AckBytes = 1u << 3,
        AckSession = 1u << 4, AckRender = 1u << 5, AckPresent = 1u << 6, AckKeyGeneration = 1u << 7,
        AckViewport = 1u << 8, AckGeneration = 1u << 9, AckFrame = 1u << 10,
        AckTimeZero = 1u << 11, AckTimeBeforeStart = 1u << 12, AckTimeAfterHard = 1u << 13,
        AckTimeFuture = 1u << 14
    };
    struct RequestDiagnostic
    {
        Kind kind = Kind::Hello;
        uint64_t requestStartedAt = 0, softDeadline = 0, hardDeadline = 0;
        // Derived from a negotiated gameplay budget, not the worker's start or
        // a timestamp supplied by the host. Startup requests leave this unknown.
        bool gameplayBudget = false;
        uint64_t budgetStartedAt = 0;
    };
    struct Diagnostic : RequestDiagnostic
    {
        Stage stage = Stage::None;
        DWORD win32Error = 0;
        uint32_t ackMismatch = 0;
        bool issued = false, sent = false, success = false, notIssued = false, ackRead = false;
        uint64_t workerStartedAt = 0, receivedAt = 0, finishedAt = 0, ackCompletedAt = 0;
        TransferFailure transfer {};
        bool peerObserved = false, peerExitKnown = false;
        DWORD peerWait = 0, peerWaitError = 0, peerExitCode = 0, peerQueryError = 0;
        bool terminateAttempted = false, terminateSucceeded = false;
        DWORD terminateError = 0;
    };

  private:
    Handle pipe, peer, finished, posted;
    std::array<unsigned char, sizeof(LifecycleFrame)> body {};
    uint32_t bytes = 0;
    uint64_t started = 0, hard = 0;
    bool success = false, sent = false;
    uint64_t receivedAt = 0;
    RequestDiagnostic requestDiagnostic {};
    Diagnostic diagnostic {};
    bool hasRequest = false;
    std::atomic_bool writeAttempted {false};
    static_assert(std::atomic_bool::is_always_lock_free);
    using Clock = std::chrono::steady_clock;

    static uint32_t HeaderMismatch(const Header& header, Kind kind, uint32_t bytes)
    {
        uint32_t mismatch = 0;
        if (header.magic != Magic) mismatch |= AckMagic;
        if (header.version != Version) mismatch |= AckVersion;
        if (header.kind != kind) mismatch |= AckKind;
        if (header.bytes != bytes) mismatch |= AckBytes;
        return mismatch;
    }

    static VOID CALLBACK Run(PTP_CALLBACK_INSTANCE, void* context)
    {
        auto& op = *static_cast<Exchange*>(context);
        auto& report = op.diagnostic;
        report.workerStartedAt = GetTickCount64();
        const auto begin = Clock::now();
        op.sent = PostUntil(op.pipe.value, op.peer.value, op.kind, op.body.data(), op.bytes, op.hard,
                            &report.issued, &report.transfer, &op.writeAttempted);
        report.sent = op.sent;
        if (!op.sent)
        {
            report.stage = Stage::Post;
            report.win32Error = report.transfer.error;
            // A control packet may own a duplicated remote handle even before
            // posting. Only an unissued lifecycle frame has no peer ownership.
            report.notIssued = op.kind == Kind::LifecycleFrame && !report.issued &&
                               report.win32Error == ERROR_TIMEOUT;
        }
        op.sendMs = std::chrono::duration<double, std::milli>(Clock::now() - begin).count();
        SetEvent(op.posted.value);
        const auto wait = Clock::now();
        if (op.sent && op.kind == Kind::LifecycleFrame)
        {
            LifecycleFrame request;
            std::memcpy(&request, op.body.data(), sizeof(request));
            LifecycleAck response;
            report.ackRead = TransferUntil(op.pipe.value, op.peer.value, &response, sizeof(response), false,
                                           op.hard, true, nullptr, &report.transfer);
            if (!report.ackRead)
            {
                report.stage = Stage::Read;
                report.win32Error = report.transfer.error;
            }
            else
            {
                report.ackCompletedAt = response.completedAt;
                auto& mismatch = report.ackMismatch;
                mismatch = HeaderMismatch(response.ack.header, op.kind, sizeof(response) - sizeof(Header));
                if (request.key.session != response.key.session) mismatch |= AckSession;
                if (request.key.render != response.key.render) mismatch |= AckRender;
                if (request.key.present != response.key.present) mismatch |= AckPresent;
                if (request.key.generation != response.key.generation) mismatch |= AckKeyGeneration;
                if (request.key.viewport != response.key.viewport) mismatch |= AckViewport;
                if (response.ack.generation != request.key.generation) mismatch |= AckGeneration;
                if (response.ack.frame != request.frame.id) mismatch |= AckFrame;
                if (!response.completedAt) mismatch |= AckTimeZero;
                if (response.completedAt < op.started) mismatch |= AckTimeBeforeStart;
                if (response.completedAt > op.hard) mismatch |= AckTimeAfterHard;
                if (response.completedAt > GetTickCount64()) mismatch |= AckTimeFuture;
                op.success = mismatch == 0;
                if (!op.success) { report.stage = Stage::Validation; report.win32Error = ERROR_INVALID_DATA; }
            }
            if (op.success)
            {
                op.ack = response.ack;
                op.completedAt = response.completedAt;
            }
        }
        else if (op.sent)
        {
            report.ackRead = TransferUntil(op.pipe.value, op.peer.value, &op.ack, sizeof(op.ack), false,
                                           op.hard, false, nullptr, &report.transfer);
            if (!report.ackRead)
            {
                report.stage = Stage::Read;
                report.win32Error = report.transfer.error;
            }
            else
            {
                report.ackMismatch = HeaderMismatch(op.ack.header, op.kind, sizeof(Ack) - sizeof(Header));
                op.success = report.ackMismatch == 0;
                if (!op.success) { report.stage = Stage::Validation; report.win32Error = ERROR_INVALID_DATA; }
            }
            op.completedAt = GetTickCount64();
        }
        op.receivedAt = GetTickCount64();
        report.receivedAt = op.receivedAt;
        report.success = op.success;
        op.waitMs = std::chrono::duration<double, std::milli>(Clock::now() - wait).count();
        // Also enforce hard expiry when the game stops polling (occlusion, resize or pause).
        if (!op.success)
        {
            report.peerObserved = true;
            report.peerWait = WaitForSingleObject(op.peer.value, 0);
            if (report.peerWait == WAIT_FAILED) report.peerWaitError = GetLastError();
            if (report.peerWait == WAIT_OBJECT_0)
            {
                report.peerExitKnown = GetExitCodeProcess(op.peer.value, &report.peerExitCode) != FALSE;
                if (!report.peerExitKnown) report.peerQueryError = GetLastError();
            }
            if (!report.notIssued && report.peerWait != WAIT_OBJECT_0)
            {
                report.terminateAttempted = true;
                report.terminateSucceeded = TerminateProcess(op.peer.value, ERROR_TIMEOUT) != FALSE;
                if (!report.terminateSucceeded) report.terminateError = GetLastError();
            }
        }
        op.pipe.reset();
        op.peer.reset();
        report.finishedAt = GetTickCount64();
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
        requestDiagnostic = {next, firstTick, softLimit, hardLimit,
            hardLimit >= GameplayAnswerTimeoutMs && softLimit <= hardLimit &&
            hardLimit - softLimit == GameplayAnswerTimeoutMs - GameplaySoftMs, 0};
        if (requestDiagnostic.gameplayBudget) requestDiagnostic.budgetStartedAt = hardLimit - GameplayAnswerTimeoutMs;
        diagnostic = {};
        static_cast<RequestDiagnostic&>(diagnostic) = requestDiagnostic;
        hasRequest = true;
        completedAt = 0;
        success = discarded = false;
        writeAttempted.store(false, std::memory_order_relaxed);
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
    // The request fields never change while a worker owns the operation. They
    // remain readable even when a game-side hard poll beats worker completion.
    RequestDiagnostic PendingDiagnostic() const { return requestDiagnostic; }
    bool WriteAttempted() const { return writeAttempted.load(std::memory_order_acquire); }
    bool CompletedDiagnostic(Diagnostic& out) const
    {
        if (!hasRequest || !finished || WaitForSingleObject(finished.value, 0) != WAIT_OBJECT_0) return false;
        out = diagnostic;
        return true;
    }
    bool NotIssuedRequest(LifecycleFrame& out) const
    {
        if (!hasRequest || !finished || WaitForSingleObject(finished.value, 0) != WAIT_OBJECT_0 ||
            !diagnostic.notIssued) return false;
        std::memcpy(&out, body.data(), sizeof(out));
        return true;
    }
    enum class State { Pending, Ready, Fault, NotIssued };
    State Poll(uint64_t callbackLimit)
    {
        const auto until = discarded ? GetTickCount64() : (std::min)(soft, callbackLimit);
        if (WaitForSingleObject(finished.value, Remaining(until)) != WAIT_OBJECT_0)
        {
            discarded = true;
            // A queued/descheduled lifecycle worker may not have touched the
            // pipe yet. Keep ownership local until it retires; it still uses
            // the original hard deadline and cannot renew or retry a post.
            // Any WriteFile attempt, including a zero-byte/pending one, restores
            // the ordinary hard-fault policy. Controls may own remote handles.
            if (kind == Kind::LifecycleFrame && !WriteAttempted()) return State::Pending;
            return Remaining(hard) ? State::Pending : State::Fault;
        }
        active = false;
        discarded |= completedAt > soft || receivedAt > soft;
        return success ? State::Ready : (diagnostic.notIssued ? State::NotIssued : State::Fault);
    }
};
}
