#pragma once
#include "Nvngx_DllProxy.h"

#include <filesystem>
#include <string>
#include <vector>

// nvngx_dlssg replacement from <OptiScaler folder>/custom/<name>/dlssg, the layout OptiScaler's main
// repository uses for third party frame generation (Apex Neural Rendering FG installs itself there).
// The dll is never shipped with Lemmylevni; the player installs it.
namespace CustomFg
{
std::filesystem::path Root();
// The dll in custom/<name>/dlssg: nvngx_dlssg.dll when present, else the first dll. Empty when none.
std::filesystem::path DllPath(const std::string& name);
// Folder names that have a dlssg dll. Scanned once.
const std::vector<std::string>& Names();
bool Has(const std::string& name);
} // namespace CustomFg

class Nvngx_Custom : public Nvngx_DllProxy
{
    std::string _name;

  protected:
    void LoadLibraries() override final;

  public:
    explicit Nvngx_Custom(std::string name) : _name(std::move(name)) { LoadLibraries(); }

    int getMaxFakeFramesCount() override { return reportedMaxFakeFrames > 0 ? reportedMaxFakeFrames : 1; }
    FGNvngxReplacement getType() override { return FGNvngxReplacement::Custom; }
};
