#pragma once
#include <atomic>
#include <filesystem>
#include <fstream>
#include <string>
#include <string_view>

namespace DlssNr::Person
{
enum class Availability : unsigned char
{
    Unknown, MissingWorker, MissingRuntime, MissingModel, ReadError, Empty, Installed, Loading, Ready, Failed,
    Off, Unsupported, Ineffective, Applied
};

inline const char* ModelName(int model)
{
    return model == 2 ? "yunet.onnx" : model == 1 ? "yolo11n-seg.onnx" : "pphumanseg.onnx";
}
inline std::wstring ModelFileName(int model)
{
    const std::string_view name = ModelName(model);
    return { name.begin(), name.end() };
}

enum class File : unsigned char { Unknown, Missing, Empty, Unreadable, Readable };
struct Inspection
{
    Availability state {};
    File worker {}, runtime {}, model {};
};
static_assert(sizeof(Inspection) == 4);

inline File ProbeFile(const std::filesystem::path& path)
{
    std::error_code ec;
    const auto info = std::filesystem::status(path, ec);
    if (ec == std::errc::no_such_file_or_directory || (!ec && !std::filesystem::exists(info)))
        return File::Missing;
    if (ec || !std::filesystem::is_regular_file(info))
        return File::Unreadable;
    // Metadata alone cannot distinguish a readable file from a file the worker cannot open.
    std::ifstream input(path, std::ios::binary);
    if (!input) return File::Unreadable;
    char byte;
    if (input.get(byte)) return File::Readable;
    return input.eof() && !input.bad() ? File::Empty : File::Unreadable;
}

inline Inspection InspectFiles(const std::filesystem::path& folder, const std::wstring& model)
{
    Inspection report { Availability::Installed, ProbeFile(folder / L"person-worker.exe"),
                        ProbeFile(folder / L"onnxruntime.dll"), ProbeFile(folder / model) };
    const auto require = [&](File item, Availability missing) {
        if (report.state == Availability::Installed && item != File::Readable)
            report.state = item == File::Missing ? missing : item == File::Empty ? Availability::Empty : Availability::ReadError;
    };
    require(report.worker, Availability::MissingWorker);
    require(report.runtime, Availability::MissingRuntime);
    require(report.model, Availability::MissingModel);
    return report;
}

// A fixed DLL folder per process. Publish all three file states as one unit. Never wait on a menu probe.
struct Installation
{
    std::atomic<Inspection> cached[3] {};
    std::atomic<bool> restart { false };

    Inspection Read(int index) const
    {
        return index >= 0 && index < 3 ? cached[index].load() : Inspection { Availability::MissingModel };
    }
    template<class Inspect> Availability Check(int index, bool refresh, Inspect inspect)
    {
        if (index < 0 || index > 2)
            return Availability::MissingModel;
        auto& slot = cached[index];
        auto value = slot.load();
        if (!refresh && value.state != Availability::Unknown)
            return value.state;
        if (value.state == Availability::Loading || !slot.compare_exchange_strong(value, { Availability::Loading }))
            return value.state;
        try { value = inspect(); }
        catch (...) { value = { Availability::ReadError }; }
        if (refresh) restart.store(true);
        slot.store(value);
        return value.state;
    }
};
} // namespace DlssNr::Person
