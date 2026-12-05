// The exact NeuralHub v0.10.0-pre.1 start contract: identity, HostArgs ABI 1, the three exports, one load.
#include "common.h"
#include "dlssnr/daniel010/Contract.h"
#include <string>
using namespace Daniel010::Contract;
namespace
{
std::uint32_t abiValue = 1;
const char* versionValue = "v0.10.0-pre.1";
int startValue = 1;
const HostArgs* startedWith = nullptr;
int starts = 0;
std::uint32_t Abi() { return abiValue; }
const char* Version() { return versionValue; }
int Start(const HostArgs* a)
{
    ++starts;
    startedWith = a;
    return startValue;
}
HostArgs Good()
{
    HostArgs a;
    a.storeDirectory = L"S\\";
    a.runtimeDirectory = L"R\\";
    a.dataDirectory = L"D\\";
    a.iniPath = L"I";
    a.logPath = L"L";
    a.gameDirectory = L"G\\";
    a.gameId = L"t6sp-dd6580ce";
    return a;
}
} // namespace
int main()
{
    CHECK(AcceptIdentity(15724544, "2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89"));
    CHECK(!AcceptIdentity(15724543, "2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89"));
    CHECK(!AcceptIdentity(12127744, "5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b")); // 0.9.0-pre3: FG only
    CHECK(kVersion == "v0.10.0-pre.1");
    const Exports api { &Abi, &Version, &Start };
    auto args = Good();
    CHECK(Bootstrap({}, args) == StartResult::MissingExports);
    CHECK(Bootstrap({ &Abi, &Version, nullptr }, args) == StartResult::MissingExports);
    abiValue = 2;
    CHECK(Bootstrap(api, args) == StartResult::AbiMismatch);
    abiValue = 1;
    versionValue = "v0.9.0-pre3";
    CHECK(Bootstrap(api, args) == StartResult::VersionMismatch);
    versionValue = nullptr;
    CHECK(Bootstrap(api, args) == StartResult::VersionMismatch);
    versionValue = "v0.10.0-pre.1";
    auto bad = Good();
    bad.gameId = L"";
    CHECK(Bootstrap(api, bad) == StartResult::InvalidPaths);
    bad = Good();
    bad.loaderVersion = "v0.9.0-pre3";
    CHECK(Bootstrap(api, bad) == StartResult::InvalidPaths);
    bad = Good();
    bad.loaderName = "dxgi";
    CHECK(Bootstrap(api, bad) == StartResult::InvalidPaths);
    bad = Good();
    bad.size = 72;
    CHECK(Bootstrap(api, bad) == StartResult::InvalidPaths);
    CHECK(starts == 0); // nothing above reached HostStart
    startValue = 0;
    CHECK(Bootstrap(api, args) == StartResult::Refused);
    startValue = 1;
    CHECK(Bootstrap(api, args) == StartResult::Started);
    CHECK(starts == 2 && startedWith == &args && startedWith->size == 80 && startedWith->abi == 1);
    CHECK(std::string(startedWith->loaderName) == "version" && std::string(startedWith->loaderVersion) == kVersion);
    // The original stub's game identifier (values from Lemmylevni 1.1.x's DanielHostContract.h).
    CHECK(GameId(u"C:\\Games\\Call of Duty Black Ops II\\t6sp.exe") == "t6sp-dd6580ce");
    CHECK(GameId(u"D:/X/Game.EXE") == "game-411fd9d3");
    CHECK(GameId(u"noext") == "noext-330f8f4d");
    // One host load per process: a failed preparation may retry, a committed load may not.
    StartupGate gate;
    CHECK(gate.TryBegin() && !gate.TryBegin());
    gate.PreparationFailed();
    CHECK(gate.TryBegin() && gate.CommitHostLoad() && gate.HostLoadCommitted());
    gate.PreparationFailed();
    CHECK(!gate.TryBegin() && !gate.CommitHostLoad());
    CHECK(kGlobalSettings == "[Overlay]\r\nToggleKey=255\r\n");
    PASS("daniel010_contract");
}
