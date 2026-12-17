// Lemmylevni 2.1.14: AmdBridge skips DlssNr::Person::Prepare while person protection is off and its worker is
// already stopped (Provider::Off). This checks that Off() is true exactly where another Configure(false, ...) could
// only store paths: as constructed, after a full stop, not while a worker failed or is starting, and that the
// AmdBridge expression gives the same result and the same provider state as calling Prepare every frame. It then
// times the call AmdBridge made on every frame before 2.1.14 against the check it makes now (Windows CPU time,
// release build; the per-frame cost, not a frame-rate measurement).
//   person_off214.exe
#define NOMINMAX
#include "../OptiScaler/dlssnr/person/PersonPartition.h"
#include <chrono>
#include <cstdio>

namespace Person = DlssNr::Person;
namespace
{
int failures = 0;
void Expect(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
    failures += !ok;
}
// AmdBridge's Directory(): Util::DllPath() returns a copy of a static path, then its folder.
std::filesystem::path Directory()
{
    static const std::filesystem::path dll = [] {
        wchar_t path[MAX_PATH] {};
        GetModuleFileNameW(nullptr, path, MAX_PATH);
        return std::filesystem::path(path);
    }();
    std::filesystem::path copy = dll;
    return copy.parent_path();
}
// The 2.1.14 expression in AmdBridge::Run.
bool Ready214(bool wanted, int model, unsigned face)
{
    return (wanted || !Person::Worker().Off()) && Person::Prepare(wanted, Directory(), model, face);
}
} // namespace

int main()
{
    auto& worker = Person::Worker();
    Expect(worker.Off() && worker.Status() == "off", "a new provider is off");
    Expect(!Ready214(false, 0, 320) && worker.Off(), "off stays off without touching the provider");
    Expect(!Person::Prepare(false, Directory(), 0, 320) && worker.Off() && worker.Status() == "off",
           "a full Configure(false) leaves it off");
    // Enable with a folder that has no person-worker.exe: the start fails and latches, the provider is not off.
    wchar_t temp[MAX_PATH] {};
    GetTempPathW(MAX_PATH, temp);
    const auto empty = std::filesystem::path(temp) / L"lemmylevni-person-off214";
    std::error_code ec;
    std::filesystem::create_directories(empty / L"person-model", ec);
    Expect(!Person::Prepare(true, empty, 1, 320), "enabling without the worker fails");
    Expect(!worker.Off(), "a failed start is not off");
    const std::string failed = worker.Status();
    Expect(failed.find("person-worker.exe") != std::string::npos, "the failure is reported");
    // Disabling now must still run the full Configure(false): Off() is false, so Ready214 calls Prepare.
    Expect(!Ready214(false, 0, 320), "disabling a failed provider returns false");
    Expect(worker.Off() && worker.Status() == "off", "disabling a failed provider stops it as before 2.1.14");
    // A second failed enable and the same frames under both expressions.
    Person::Prepare(true, empty, 2, 256);
    Expect(!worker.Off(), "a second failed start is not off");
    for (int i = 0; i < 3; ++i)
        Expect(!Ready214(false, 0, 320), "every disabled frame returns false");
    Expect(worker.Off() && worker.Status() == "off", "after the first disabled frame the provider is off again");
    std::filesystem::remove_all(empty, ec);

    using Clock = std::chrono::steady_clock;
    constexpr int frames = 200000;
    volatile bool sink = false;
    auto t0 = Clock::now();
    for (int i = 0; i < frames; ++i)
        sink = sink ^ Person::Prepare(false, Directory(), 0, 320);
    auto t1 = Clock::now();
    for (int i = 0; i < frames; ++i)
        sink = sink ^ Ready214(false, 0, 320);
    auto t2 = Clock::now();
    const double before = std::chrono::duration<double, std::nano>(t1 - t0).count() / frames;
    const double after = std::chrono::duration<double, std::nano>(t2 - t1).count() / frames;
    std::printf("Windows CPU per disabled frame: 2.1.13 Prepare %.0f ns, 2.1.14 check %.0f ns (%d frames each)\n",
                before, after, frames);
    Expect(worker.Off(), "still off after the timing loops");
    Expect(after < before, "the 2.1.14 check costs less than the 2.1.13 call");
    if (failures)
        std::printf("FAIL person_off214: %d\n", failures);
    else
        std::printf("PASS person_off214\n");
    return failures ? 1 : 0;
}
