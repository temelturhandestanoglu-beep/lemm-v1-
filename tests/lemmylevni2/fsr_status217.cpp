// The same observer is used by the DX12 and Vulkan feature implementations.
#include <fsr4/PresetStatus.h>
#include <cassert>
#include <cstdio>
#include <thread>

namespace
{
using namespace FsrProvider;
int driver, sdk, model;
struct Feature
{
    virtual ~Feature() = default;
};
struct Upscale : Feature, PresetSource
{
    PresetStatus status;
    std::optional<uint32_t> ConfirmedPreset() const override { return status.Current(); }
};
struct Wrapped : Feature, PresetSource
{
    const Feature* inner = nullptr;
    std::optional<uint32_t> ConfirmedPreset() const override { return Read(inner); }
};
} // namespace

int main()
{
    using namespace FsrProvider;
    Upscale first, second;
    Wrapped outer;
    Feature nonFsr;
    outer.inner = &first;
    first.status.Reset(&driver);
    second.status.Reset(&sdk);
    auto active = [&] { return PresetSource::Read(static_cast<const Feature*>(&outer)); };
    assert(!active() && !PresetSource::Read(&nonFsr) && !PresetSource::Read(static_cast<Feature*>(nullptr)));

    using Dispatch = PresetStatus::Dispatch;
    Dispatch::Created(&driver, &model, 2, true); // outside a dispatch
    assert(!active());
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 0, true);
        assert(!active()); // successful model creation alone is not a successful frame
        {
            Dispatch nested(second.status);
            Dispatch::Created(&sdk, &model, 5, true);
            assert(nested.Finish(true) == 5);
        }
        assert(!active());
        assert(d.Finish(true) == 0);
    }
    assert(active() == 0 && second.status.Current() == 5);
    // Provider reuses a previously created model. No redundant change logs.
    for (int i = 0; i < 100000; ++i)
    {
        Dispatch d(first.status);
        assert(!d.Finish(true));
        assert(active() == 0);
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 3, false);
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 2, true);
        assert(!d.Finish(false) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&sdk, &model, 2, true);
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, nullptr, 4, true);
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 6, true);
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 1, true);
        Dispatch::Created(&driver, &model, 2, true);
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        std::thread other([] { Dispatch::Created(&driver, &model, 4, true); });
        other.join();
        assert(!d.Finish(true) && !active());
    }
    {
        Dispatch d(first.status);
        Dispatch::Created(&driver, &model, 1, true);
        assert(d.Finish(true) == 1 && active() == 1);
    }
    first.status.Reset(&driver); // a new context, even in the same DLL, must start with no verified preset
    assert(!active() && second.status.Current() == 5);
    first.status.Reset(nullptr);
    {
        Dispatch d(first.status);
        Dispatch::Created(nullptr, &model, 0, true);
        assert(!d.Finish(true) && !active());
    }
    // Distinct contexts may select different presets in the same module on concurrent threads.
    first.status.Reset(&driver);
    second.status.Reset(&driver);
    auto run = [&](PresetStatus& status, unsigned offset) {
        for (unsigned i = 0; i < 100000; ++i)
        {
            Dispatch d(status);
            unsigned preset = offset + (i & 1u);
            Dispatch::Created(&driver, &model, preset, true);
            assert(d.Finish(true) == preset && status.Current() == preset);
        }
    };
    std::thread worker([&] { run(first.status, 1); });
    run(second.status, 3);
    worker.join();
    assert(active() == 2 && second.status.Current() == 4);
    std::puts("PASS FSR4 preset confirmation, 300000 reuse/concurrent dispatches, failures, nesting and reset");
}
