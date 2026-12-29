#include <menu/GameAdviceProfile.h>
#include <cassert>
#include <iostream>
#include <chrono>
using namespace GameAdvice;
int main()
{
    namespace fs = std::filesystem;
    const auto dir = fs::temp_directory_path() / ("advice-" + std::to_string(
        std::chrono::steady_clock::now().time_since_epoch().count()));
    auto id = [](std::string_view path, unsigned api=1) { return GameKey(path, "v1", api, 1); };
    assert(!id("game.exe") && !id("C:/bin/OPTISCALERDX9HOST.exe") && !id("C:/bin/test.exe",0));
    assert(BridgeApi(LR"(\\.\pipe\opti-dx9-x86-431-249)",L"431",431)==Bridge::DX9);
    assert(BridgeApi(LR"(\\.\pipe\opti-gl-x86-431-249)",L"431",431)==Bridge::GL);
    assert(BridgeApi(LR"(\\.\pipe\opti-dxgi-x86-431-249)",L"431",431)==Bridge::DXGI);
    for (auto p : {LR"(\\.\pipe\opti-dx9-x86-431-)", LR"(\\.\pipe\opti-dx9-x86-43-9)",L"fake"})
        assert(BridgeApi(p,L"431",431)==Bridge::Unknown);
    assert(BridgeApi(LR"(\\.\pipe\opti-dx9-x86-431-249)",L"431",432)==Bridge::Unknown);
    auto a=id("C:/A/game.exe"), b=id("C:/B/game.exe");
    assert(a && b && a!=b && id("C:/A/game.exe",2)!=a && id("C:/A/copy.exe")!=a);
    assert(GameKey("C:/A/game.exe","v2",1,1)!=a && GameKey("C:/A/game.exe","v1",1,2)!=a);
    Preference p {1, 1, 3.f, .5f, Bit(Field::Power)};
    auto run = [&](uint64_t game, Command cmd, uint64_t revision=0) {return Store(dir,game,cmd,revision,p);};
    assert(run(0,Command::Save).status==ResultCode::Unavailable);
    assert(run(a,Command::Load).status==ResultCode::Missing && !fs::exists(dir));
    auto saved=run(a,Command::Save);
    assert(saved.status==ResultCode::Saved && saved.version);
    assert(run(b,Command::Load).status==ResultCode::Missing);
    auto loaded=run(a,Command::Load);
    assert(loaded.status==ResultCode::Loaded && loaded.value==p);
    p.power=2;
    assert(run(b,Command::Save).status==ResultCode::Saved);
    assert(run(a,Command::Save).status==ResultCode::Conflict);
    auto newer=run(a,Command::Save,loaded.version);
    assert(newer.status==ResultCode::Saved && newer.version!=loaded.version);
    assert(run(a,Command::Forget,loaded.version).status==ResultCode::Conflict);
    assert(run(a,Command::Forget,newer.version).status==ResultCode::Forgotten);
    assert(run(b,Command::Load).value==p);
    const auto file = ProfilePath(dir,b);
    {std::ofstream corrupt(file); corrupt<<"1 1 bad";}
    assert(run(b,Command::Load).status==ResultCode::Corrupt);
    assert(run(b,Command::Save).status==ResultCode::Corrupt);
    assert(run(b,Command::Forget).status==ResultCode::Corrupt);
    assert(!Decode(Encode(a,1,p),b).version);
    p.power=4;
    assert(run(a,Command::Save).status==ResultCode::Unavailable);
    fs::remove_all(dir);
    std::cout<<"PASS identity, host checks, isolation, version conflicts, corruption and forget\n";
}
