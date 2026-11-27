#include "OptiScaler/dlssnr/backend/MochizukiNativeGate.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeRoute.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeRetention.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeFence.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeProvider.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeDeferred.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeOutput.h"
#include "OptiScaler/dlssnr/backend/MochizukiNativeCommandLifetime.h"
#include "third_party/mochizuki/windows/src/core/nr_frame_reuse_pending.hpp"
#include <atomic>
#include <cassert>
#include <thread>

using namespace mochi::native;
int main() {
    CommandLifetimes<int, int, int> commands;
    commands.allocated(1, 10, 100); commands.allocated(2, 10, 200);
    commands.observed(3, 100); // a list allocated before the resident hooks existed
    int retired = 0;
    commands.reset_pool(300, 10, true, [&](int) { assert(false); });
    assert(commands.size() == 3); // equal non-dispatchable pool handles on different devices are distinct
    commands.end_device(100, [&](int command) { assert(command == 1 || command == 3); ++retired; });
    assert(retired == 2 && commands.size() == 1);
    commands.reset_pool(200, 10, false, [&](int command) { assert(command == 2); ++retired; });
    assert(retired == 3 && commands.size() == 1);
    commands.end_device(100, [&](int) { assert(false); });
    commands.reset_pool(200, 10, true, [&](int command) { assert(command == 2); ++retired; });
    assert(retired == 4 && commands.size() == 0);
    OutputEvidence outputs;
    auto recorded_output = std::make_shared<nr::gpu::Recording>();
    outputs.record(7, recorded_output);
    assert(outputs.submitted(7) == 0); // recorded is not submitted
    recorded_output->seal();
    assert(outputs.submitted(7) == 0); // a discarded recording is not an output
    auto copy_only = std::make_shared<nr::gpu::Recording>();
    copy_only->submitted([] { return true; });
    assert(outputs.submitted(7) == 0); // no NR marker, even with a GPU receipt
    auto real_output = std::make_shared<nr::gpu::Recording>();
    outputs.record(7, real_output);
    real_output->submitted([] { return false; });
    assert(outputs.submitted(7) == 1); // submitted, completion is a separate proof
    outputs.record(7, real_output);
    assert(outputs.submitted(7) == 1); // one marked recording, not callback count
    auto unknown_output = std::make_shared<nr::gpu::Recording>();
    outputs.record(7, unknown_output); unknown_output->submitted({});
    assert(outputs.submitted(7) == 1);
    assert(outputs.submitted(8) == 0); // prior activation cannot light up a new route
    assert(fence_reached(3, 3));
    assert(!fence_reached(2, 3));
    assert(!fence_reached(UINT64_MAX, 3));
    assert(!fence_reached(UINT64_MAX, 0));
    AdmissionGate gate;
    assert(!gate.acquire());
    assert(gate.initialize());
    assert(gate.initialize());
    assert(gate.resume(1));
    auto held = gate.acquire();
    assert(held && gate.snapshot().inflight == 1);
    assert(gate.stop(1));
    // A continuation already accepted into a provider queue may finish while admission
    // is closed. It never admits a new request or a stale activation.
    std::atomic<bool> continuation{false};
    std::thread pending([&] {
        auto lease = gate.continue_work(1);
        continuation = bool(lease);
        assert(!gate.continue_work(2));
    });
    pending.join();
    assert(continuation);
    std::atomic<bool> admitted{true};
    std::thread fresh([&] { admitted = bool(gate.acquire()); });
    fresh.join();
    assert(!admitted);
    // Nested work belongs to the callback admitted before StopAdmission.
    { auto nested = gate.acquire(); assert(nested); }
    assert(!gate.finish_drain(0, 0, 0));
    held = {};
    assert(!gate.finish_drain(1, 0, 0));
    assert(!gate.finish_drain(0, 1, 0));
    assert(!gate.finish_drain(0, 0, 1));
    assert(gate.finish_drain(0, 0, 0));
    assert(!gate.resume(1));
    assert(gate.resume(2));
    assert(!gate.stop(1));
    assert(gate.snapshot().state == State::Active);
    assert(gate.stop(2));
    gate.quarantine(Reason::GpuCompletionUnknown);
    assert(!gate.finish_drain(0, 0, 0));
    assert(!gate.resume(3));
    assert(!gate.continue_work(2));
    assert(gate.snapshot().state == State::Quarantined);

    AdmissionGate published;
    std::atomic<uint64_t> host_epoch{4};
    published.configure([](void* context, uint64_t epoch) {
        return int(static_cast<std::atomic<uint64_t>*>(context)->load() == epoch);
    }, &host_epoch);
    published.initialize(); assert(published.resume(4));
    { auto lease = published.acquire(); assert(lease); }
    host_epoch.store(5); // requested route changed before StopAdmission reached the native module
    assert(!published.acquire());
    assert(published.snapshot().inflight == 0);

    RouteRequest r;
    r.source = Source::CaptureAdapter;
    assert(elect(r).route == Route::Compatibility);
    r.requested = Feature::FrameReuse;
    assert(elect(r).route == Route::Unsupported);
    r.source = Source::NativeGame;
    r.api = GraphicsApi::D3D12;
    r.native_available = true;
    r.placement = Placement::AfterUpscale;
    assert(elect(r).reason == RouteReason::FrameReuseNeedsPresent);
    r.placement = Placement::Present;
    assert(elect(r).reason == RouteReason::MotionVectorsRequired);
    r.real_motion_vectors = true;
    assert(elect(r).route == Route::Native);
    r.requested |= Feature::Interleaved;
    assert(elect(r).reason == RouteReason::FrameReuseInterleavedConflict);
    r.requested = Feature::Layers;
    r.native_available = false;
    assert(elect(r).reason == RouteReason::NativeModuleUnavailable);
    // An unsupported required feature must never silently elect the adapter.
    r.source = Source::CaptureAdapter;
    assert(elect(r).route == Route::Unsupported);

    auto parent = std::make_shared<nr::gpu::Recording>();
    auto tail = std::make_shared<nr::gpu::Recording>();
    parent->allow_fallback = tail->allow_fallback = false;
    parent->children.push_back(tail); tail->parents.push_back(parent);
    bool signaled = false, executed = false;
    parent->submitted([&] { return signaled; });
    parent->seal();
    assert(nr::frame_reuse::discard_unexecuted_tail(executed, tail, [] { return true; }));
    assert(executed && !tail->strict_ready()); // cancelled is not GPU completion
    signaled = true;
    assert(tail->strict_ready());
    assert(!nr::frame_reuse::discard_unexecuted_tail(executed, tail, [] { assert(false); return true; }));

    RetentionLedger ledger;
    bool destroyed = false;
    auto resource = std::shared_ptr<void>(new int(1), [&](void* p) { delete static_cast<int*>(p); destroyed = true; });
    const void* key = resource.get();
    auto use = std::make_shared<nr::gpu::Recording>();
    bool gpu_done = false;
    use->submitted([&] { return gpu_done; });
    ledger.record(key, resource, use);
    resource.reset();
    assert(!ledger.can_write(key));
    assert(ledger.poll().pending == 1 && !destroyed);
    gpu_done = true;
    assert(!ledger.can_write(key)); // an executable recording can still be run again
    use->seal();
    assert(ledger.poll().pending == 0 && destroyed);
    auto unknown = std::make_shared<int>(3);
    ledger.record(unknown.get(), unknown, {});
    assert(!ledger.can_write(unknown.get()));
    assert(ledger.poll().unknown == 1);
    auto failed_signal = std::make_shared<nr::gpu::Recording>();
    auto failed_owner = std::make_shared<int>(4);
    ledger.record(failed_owner.get(), failed_owner, failed_signal);
    failed_signal->submitted({}); failed_signal->seal();
    assert(ledger.poll().unknown == 2);

    ProviderHandoffs handoffs;
    int context = 0, texture = 0;
    const auto handoff = handoffs.prepare(ProviderUse::FfxDispatch, &context, 71, &texture);
    assert(handoff && !handoff->strict_ready());
    auto consumer = std::make_shared<nr::gpu::Recording>();
    std::weak_ptr<nr::gpu::Recording> watched = consumer;
    bool consumed = false;
    consumer->submitted([&] { return consumed; });
    assert(handoffs.dispatch(&context, 70, consumer) == 0);
    assert(handoffs.dispatch(&context, 71, {}) == 0);
    assert(handoffs.dispatch(&context, 71, consumer) == 1);
    consumer->seal(); consumer.reset();
    // The command-list registry can release its old recording at Reset. Its real
    // consumer receipt must still be retained through the provider handoff.
    assert(!watched.expired());
    assert(!handoff->strict_ready());
    consumed = true;
    assert(handoff->strict_ready());
    assert(handoffs.pending() == 0);

    DeferredProvider<int> deferred;
    auto accepted = std::make_shared<nr::gpu::Recording>(); accepted->allow_fallback = false;
    assert(deferred.queue(&context, 91, 0, 7, 1234, accepted));
    assert(deferred.take(&context).empty()); // the selected provider frame is required
    deferred.select(&context, 90);
    assert(deferred.take(&context).empty());
    deferred.select(&context, 91);
    auto batch = deferred.take(&context);
    assert(batch.size() == 1 && batch[0].frame == 91 && batch[0].epoch == 7 && batch[0].payload == 1234);
    assert(!accepted->strict_ready()); // queue removal is not consumption or GPU completion
    bool provider_done = false;
    accepted->submitted([&] { return provider_done; }); accepted->seal();
    assert(!accepted->strict_ready()); provider_done = true; assert(accepted->strict_ready());
    auto cancelled = std::make_shared<nr::gpu::Recording>();
    assert(deferred.queue(&context, 92, 0, 7, 1235, cancelled));
    deferred.cancel_unhanded(&context);
    assert(cancelled->never_submitted() && cancelled->strict_ready());

    AdmissionGate finishing;
    finishing.initialize(); finishing.resume(9); finishing.stop(9);
    std::atomic<bool> trying{false}, finished_callback{false};
    std::thread completion;
    {
        auto drain = finishing.lock_drain(); assert(drain);
        completion = std::thread([&] {
            trying.store(true, std::memory_order_release);
            auto lease = finishing.continue_work(9);
            finished_callback = bool(lease);
        });
        while (!trying.load(std::memory_order_acquire)) std::this_thread::yield();
        assert(!finished_callback);
        assert(!drain.finish(1, 1, 0)); // accepted provider tail still owns its retained image
    }
    completion.join(); assert(finished_callback);
    { auto drain = finishing.lock_drain(); assert(drain && drain.finish(0, 0, 0)); }
    assert(!finishing.continue_work(9));
}
