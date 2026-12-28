#pragma once
#include <atomic>
#include <filesystem>
#include <string>

namespace DlssNr::Person
{
enum class Availability : unsigned { Unknown, MissingWorker, MissingRuntime, MissingModel, ReadError, Installed, Loading, Ready, Failed };

inline Availability InspectFiles(const std::filesystem::path& folder, const std::wstring& model)
{
    std::error_code ec;
    const auto probe = [&](const auto& name, Availability missing) {
        const auto file = folder / name;
        const auto info = std::filesystem::status(file, ec);
        if (ec && ec != std::errc::no_such_file_or_directory)
            return Availability::ReadError;
        if (!std::filesystem::is_regular_file(info))
            return missing;
        const auto size = std::filesystem::file_size(file, ec);
        return ec ? Availability::ReadError : size ? Availability::Installed : missing;
    };
    auto state = probe(L"person-worker.exe", Availability::MissingWorker);
    if (state == Availability::Installed)
        state = probe(L"onnxruntime.dll", Availability::MissingRuntime);
    if (state == Availability::Installed)
        state = probe(model, Availability::MissingModel);
    return state;
}

// A fixed DLL folder per process. Invalidate a probe explicitly after repairing the optional files.
// In particular the frame path never waits for a menu probe.
struct Installation
{
    std::atomic<Availability> cached[3] {};
    std::atomic<bool> restart { false };
    template<class Inspect> Availability Check(int index, bool refresh, Inspect inspect)
    {
        if (index < 0 || index > 2)
            return Availability::MissingModel;
        auto& slot = cached[index];
        auto state = slot.load();
        if (!refresh && state != Availability::Unknown)
            return state;
        if (state == Availability::Loading || !slot.compare_exchange_strong(state, Availability::Loading))
            return state;
        try { state = inspect(); }
        catch (...) { state = Availability::ReadError; }
        slot.store(state);
        if (refresh) restart.store(true);
        return state;
    }
};
} // namespace DlssNr::Person
