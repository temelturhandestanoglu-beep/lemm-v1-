#include "../OptiScaler/menu/XeFgOverlayText.h"
#include <cassert>
#include <iostream>
int main()
{
    using namespace Lemmylevni;
    Telemetry::Snapshot s;
    s.requested=s.accepted=s.capacity=6;
    auto text=UI::XeFgRateText(s,Telemetry::Route::Native);
    assert(text.find("Ölçülemedi")!=text.npos && text.find("360")==text.npos);
    s.enabled=true;s.gameFps={true,60};
    text=UI::XeFgRateText(s,Telemetry::Route::Native);
    assert(text.find("60.0")!=text.npos && text.find("360")==text.npos && text.find("SDK kuyruğu: Ölçülemedi")!=text.npos);
    s.sdkQueuedFps={true,143.25};
    text=UI::XeFgRateText(s,Telemetry::Route::Native);
    assert(text.find("143.2")!=text.npos && text.find("SDK kuyruğu")!=text.npos);
    s.gameFps={};
    text=UI::XeFgRateText(s,Telemetry::Route::Native);
    assert(text.find("Oyun FPS: Ölçülemedi")!=text.npos && text.find("143.2")!=text.npos);
    s.gameFps={true,0};text=UI::XeFgRateText(s,Telemetry::Route::Native);assert(text.find("0.0")!=text.npos);
    s.gameFps={true,60};
    for(auto route:{Telemetry::Route::Child,Telemetry::Route::VulkanChild,Telemetry::Route::Dx9Host}) {
        text=UI::XeFgRateText(s,route);
        assert(text.find("Oyun FPS")==text.npos && text.find("SDK giriş hızı: 60.0 FPS")!=text.npos);
        assert(text.find("360")==text.npos);
    }
    std::cout<<"XeFG üstbilgi: kabul/kapasiteden FPS türetilmiyor; oyun ve SDK kuyruğu ayrımı geçti\n";
}
