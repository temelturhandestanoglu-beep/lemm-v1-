#include "dx9_exchange.h"
#include <iostream>
#include <string>
using namespace dx9wire;
using namespace Fixture;

template<class T> bool Check(T& exchange, const std::string& name, typename T::State outcome)
{
    if constexpr (requires { typename T::Diagnostic; typename T::RequestDiagnostic; })
    {
        typename T::Diagnostic report;
        if (!exchange.CompletedDiagnostic(report)) return false;
        const bool noWire = name == "no-wire" || name == "no-wire-cleanup" || name == "queued-no-wire" ||
                            name == "prewrite-no-wire";
        const bool good = name == "pending-snapshot";
        if (report.success != good || report.notIssued != noWire || report.requestStartedAt != 1000 ||
            report.softDeadline != 1075 || report.hardDeadline != 1200 || !report.gameplayBudget ||
            report.budgetStartedAt != 1000 || report.finishedAt < report.workerStartedAt) return false;
        LifecycleFrame original;
        const bool copied = exchange.NotIssuedRequest(original);
        if (copied != noWire || (outcome == T::State::NotIssued) != noWire) return false;
        if (noWire)
        {
            return !report.issued && !report.sent && !report.terminateAttempted &&
                   report.stage == T::Stage::Post && report.win32Error == ERROR_TIMEOUT &&
                   report.workerStartedAt == (name == "prewrite-no-wire" ? 1000u : 1200u) &&
                   !killCount && !cancelCount && !ioCalls &&
                   original.frame.textCount == 2 && original.frame.text[0] == L'a' && original.frame.text[1] == L'b' &&
                   original.frame.id == 47 && original.key.session == 824;
        }
        if (good) return outcome == T::State::Ready && !report.terminateAttempted && !killCount;
        if (outcome != T::State::Fault) return false;
        if (name == "death")
            return report.stage == T::Stage::Read && report.win32Error == ERROR_BROKEN_PIPE &&
                   report.peerObserved && report.peerWait == WAIT_OBJECT_0 && report.peerExitKnown &&
                   report.peerExitCode == 7 && !report.terminateAttempted && !killCount;
        if (!report.peerObserved || report.peerWait != WAIT_TIMEOUT || report.peerExitKnown ||
            !report.terminateAttempted || killCount != 1) return false;
        if (name == "terminate-fails")
            return !report.terminateSucceeded && report.terminateError == 5;
        if (!report.terminateSucceeded || report.terminateError) return false;
        if (name == "control-no-wire")
            return !report.issued && !report.sent && report.kind == Kind::Build &&
                   report.stage == T::Stage::Post && report.win32Error == ERROR_TIMEOUT && !ioCalls;
        if (!report.issued) return false;
        if (name == "partial-write-timeout")
            return !report.sent && report.stage == T::Stage::Post && report.win32Error == ERROR_TIMEOUT &&
                   output.size() == 32 && cancelCount == 1;
        if (name == "attempted-zero-byte")
            return !report.sent && report.stage == T::Stage::Post && report.win32Error == ERROR_TIMEOUT &&
                   output.empty() && ioCalls == 1 && cancelCount == 1;
        if (name == "post-error") return report.stage == T::Stage::Post && report.win32Error == 5 && output.empty();
        if (name == "read-error") return report.stage == T::Stage::Read && report.win32Error == 6 && report.sent;
        if (name == "wait-error") return report.stage == T::Stage::Post && report.win32Error == 6 && cancelCount == 1;
        if (name == "result-error") return report.stage == T::Stage::Post && report.win32Error == 6;
        if (name == "zero-count") return report.stage == T::Stage::Post && report.win32Error == ERROR_INVALID_DATA;
        const struct { const char* name; uint32_t mask; } cases[] {
            {"magic", T::AckMagic}, {"version", T::AckVersion}, {"kind", T::AckKind}, {"bytes", T::AckBytes},
            {"session", T::AckSession}, {"render", T::AckRender}, {"present", T::AckPresent},
            {"key-generation", T::AckKeyGeneration}, {"viewport", T::AckViewport},
            {"generation", T::AckGeneration}, {"frame", T::AckFrame},
            {"zero-time", T::AckTimeZero | T::AckTimeBeforeStart}, {"early-time", T::AckTimeBeforeStart},
            {"future-time", T::AckTimeFuture}, {"late-time", T::AckTimeAfterHard | T::AckTimeFuture}
        };
        for (const auto& item : cases)
            if (name == item.name)
                return report.stage == T::Stage::Validation && report.win32Error == ERROR_INVALID_DATA &&
                       report.ackMismatch == item.mask && report.ackRead;
        return false;
    }
    else
    {
        std::cerr << "completion diagnostic API missing\n";
        return false;
    }
}

template<class T> bool CheckPending(T& exchange)
{
    if constexpr (requires { typename T::Diagnostic; typename T::RequestDiagnostic; })
    {
        typename T::Diagnostic report;
        report.win32Error = 1234;
        LifecycleFrame original;
        const auto request = exchange.PendingDiagnostic();
        return !exchange.CompletedDiagnostic(report) && report.win32Error == 1234 &&
               !exchange.NotIssuedRequest(original) && request.kind == Kind::LifecycleFrame &&
               request.requestStartedAt == 1000 && request.softDeadline == 1075 && request.hardDeadline == 1200;
    }
    return false;
}

int main(int argc, char** argv)
{
    const std::string name = argv[1];
    Exchange exchange;
    LifecycleFrame request{{4, 47}, {824, 181, 205, 4, 1}, 1075};
    request.frame.textCount = 2; request.frame.text[0] = L'a'; request.frame.text[1] = L'b';
    LifecycleAck reply;
    reply.key = request.key;
    reply.ack.result = Result::Presented;
    reply.ack.frame = 47;
    reply.ack.generation = 4;
    reply.ack.header.kind = Kind::LifecycleFrame;
    reply.ack.header.bytes = sizeof(reply) - sizeof(Header);
    reply.completedAt = 1000;
    if (name == "magic") ++reply.ack.header.magic;
    if (name == "version") ++reply.ack.header.version;
    if (name == "kind") reply.ack.header.kind = Kind::Frame;
    if (name == "bytes") --reply.ack.header.bytes;
    if (name == "session") ++reply.key.session;
    if (name == "render") ++reply.key.render;
    if (name == "present") ++reply.key.present;
    if (name == "key-generation") ++reply.key.generation;
    if (name == "viewport") ++reply.key.viewport;
    if (name == "generation") ++reply.ack.generation;
    if (name == "frame") ++reply.ack.frame;
    if (name == "zero-time") reply.completedAt = 0;
    if (name == "early-time") reply.completedAt = 999;
    if (name == "future-time") reply.completedAt = 1001;
    // The hard identity timestamp boundary is final retirement, not a recoverable late answer.
    if (name == "late-time") reply.completedAt = 6201;
    if (name == "no-wire" || name == "no-wire-cleanup" || name == "control-no-wire") workerStartTick = 1200;
    if (name == "no-wire-cleanup") cleanupError = 123;
    if (name == "post-error" || name == "terminate-fails") writeError = 5;
    if (name == "terminate-fails") terminateFails = true;
    if (name == "read-error") readError = 6;
    if (name == "wait-error") { waitError = 6; cleanupError = 123; }
    if (name == "result-error") { resultError = 6; cleanupError = 123; }
    if (name == "zero-count") zeroCount = true;
    const bool pauseTransfer = name == "partial-write-timeout" || name == "death" || name == "pending-snapshot";
    if (pauseTransfer) { perPart = 7; pauseAt = name == "partial-write-timeout" ? 3 : 10; reply.completedAt = 1090; }
    pauseBeforeRun = name == "queued-no-wire";
    pauseBeforeTransfer = name == "prewrite-no-wire";
    pauseAtFirstWrite = name == "attempted-zero-byte";
    const bool pollWhilePaused = pauseBeforeRun || pauseBeforeTransfer || pauseAtFirstWrite;
    if (pollWhilePaused) resumeTick = name == "attempted-zero-byte" ? 6200 : 1200;
    if (pauseAtFirstWrite) perPart = 1;
    const bool pause = pauseTransfer || pollWhilePaused;
    hang = name == "partial-write-timeout";
    death = name == "death";
    input.resize(sizeof(reply));
    std::memcpy(input.data(), &reply, sizeof(reply));
    Build build;
    const bool control = name == "control-no-wire";
    if (!exchange.Begin(&Fixture::pipe, &Fixture::peer, control ? Kind::Build : Kind::LifecycleFrame,
                        control ? static_cast<const void*>(&build) : &request,
                        control ? sizeof(build) : sizeof(request), 1000, 1075, 1200)) return 1;
    request.frame.text[0] = L'z'; // The worker must own an immutable copy, including undelivered input.
    if (pause)
    {
        WaitPark();
        bool pendingOk = !pollWhilePaused && name != "pending-snapshot" ? true : CheckPending(exchange);
        if (pollWhilePaused)
        {
            now = 1200;
            const auto observed = exchange.Poll(1200);
            const auto expected = name == "attempted-zero-byte" ? Exchange::State::Late : Exchange::State::Pending;
            if (observed != expected)
                std::cerr << "hard poll state=" << int(observed) << " expected=" << int(expected)
                          << " ioCalls=" << ioCalls << "\n";
            pendingOk &= observed == expected && now == 1200 && exchange.active && !killCount && !cancelCount &&
                !exchange.Begin(&Fixture::pipe, &Fixture::peer, Kind::LifecycleFrame, &request, sizeof(request), 1200, 1275, 1400);
            if (name == "attempted-zero-byte")
            {
                now = 6200;
                pendingOk &= exchange.Poll(6200) == Exchange::State::Fault && exchange.active && !killCount && !cancelCount;
            }
        }
        if (name == "pending-snapshot") now = 1250;
        Wake();
        if (!pendingOk) { std::cerr << "FAIL pending ownership/completion contract\n"; return 2; }
    }
    else worker.join();
    const auto outcome = exchange.Poll(1250);
    if (!Check(exchange, name, outcome)) { std::cerr << "FAIL " << name << "\n"; return 3; }
    std::cout << "PASS " << name << "\n";
}
