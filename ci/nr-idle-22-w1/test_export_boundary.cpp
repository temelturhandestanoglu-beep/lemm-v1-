// The native fixture supplies the real locks, fence and export.
#include <cassert>
#include <chrono>
#include <future>
#include "export_boundary.h"

using namespace std::chrono_literals;

static void PermitOnlyAfterEntry() {
    ExportBoundary boundary;
    assert(!boundary.Permit());
    auto worker=std::async(std::launch::async,[&] { return boundary.AwaitPermission(5s); });
    assert(boundary.WaitForEntry(5s));
    assert(worker.wait_for(0ms)==std::future_status::timeout);
    assert(boundary.Permit());
    assert(worker.get());
}

static void ControllerTimeoutRejectsLateWorker() {
    ExportBoundary boundary;
    assert(!boundary.WaitForEntry(0ms));
    assert(!boundary.AwaitPermission(5s));
    assert(!boundary.Permit());
}

static void ControllerCancellationReleasesWorkerWithoutPermission() {
    ExportBoundary boundary;
    auto worker=std::async(std::launch::async,[&] { return boundary.AwaitPermission(5s); });
    assert(boundary.WaitForEntry(5s));
    boundary.Cancel();
    assert(worker.wait_for(1s)==std::future_status::ready);
    assert(!worker.get());
    assert(!boundary.Permit());
}

static void WorkerTimeoutRejectsLatePermission() {
    ExportBoundary boundary;
    auto worker=std::async(std::launch::async,[&] { return boundary.AwaitPermission(0ms); });
    assert(worker.wait_for(1s)==std::future_status::ready);
    assert(!worker.get());
    assert(!boundary.WaitForEntry(0ms));
    assert(!boundary.Permit());
}

int main() {
    PermitOnlyAfterEntry();
    ControllerTimeoutRejectsLateWorker();
    ControllerCancellationReleasesWorkerWithoutPermission();
    WorkerTimeoutRejectsLatePermission();
}
