// Real GameTestJson() output from the restored, tracked product headers.
// No physical GPU or frame generation is exercised by this fixture.
#include "../../OptiScaler/diagnostics/GameTestReport.h"
#include <iostream>
#include <string_view>
int main(int argc, char** argv) {
    using namespace Lemmylevni::Telemetry::FrameDrop;
    if (argc != 2) return 2;
    const std::string_view provider(argv[1]);
    if (provider != "xefg" && provider != "daniel") return 2;
    Session s;
    s.state=SessionState::Finished;
    s.id=123;
    s.startedAt=1000;
    s.stoppedAt=62000;
    s.sourceElapsedMs=61000;
    s.recordedFrames=500;
    s.acceptedPresentFrames=500;
    s.staleAtFinish=false;
    s.providerMask=provider=="xefg"?4:8;
    s.fgMask=2;s.f5Mask=2;s.nrMask=2;
    s.fgRequested=500;
    s.f5Requested=500;
    s.guideKnown=500;
    s.guideReasons[12]=500;
    if (provider=="xefg") {
        s.xeMultiple=500;
    } else {
        s.danielRequested=500;
        s.danielEvalSuccess=500;
    }
    std::cout << Lemmylevni::Diagnostics::GameTestJson(s).dump() << '\n';
}
