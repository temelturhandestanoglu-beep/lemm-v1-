#define main original_fixture_main
#include PRODUCTION_FIXTURE
#undef main
int main(int argc, char** argv) {
    Require(argc == 2, "one case required");
    const std::string_view scenario(argv[1]);
    if (scenario == "fsr3-then-empty-fsr3") {
        fsr3.hook(&fsr3.module);
        Require(fsr3.create == Fsr3Create, "initial create target absent");
        fsr3.hook(&emptyModule);
        Require(commitCalls == 2 && lastTargetCount == 0 && installedTargets == std::vector<Function>{Fsr3Create}, "bad fixture state");
        std::printf("flag=%d installed=%zu create-pointer-present=%d\n", State::Instance().fsrHooks, installedTargets.size(), fsr3.create != nullptr);
        Require(fsr3.create != nullptr, "second FSR3 probe cleared the existing create trampoline");
    } else if (scenario == "vulkan-then-empty-dx12" || scenario == "failed-vulkan-then-empty-dx12") {
        const bool expected = scenario == "vulkan-then-empty-dx12";
        failCommit = !expected;
        exeModule = &vkCreateModule;
        HookFSR2VkExeInputs();
        RequireDetection(expected, "after Vulkan attempt");
        failCommit = false;
        fsr3.hook(&emptyModule);
        Require(commitCalls == 2 && lastTargetCount == 0, "not an empty DX12 probe");
        RequireDetection(expected, "after later empty DX12 probe");
    } else return 2;
    return 0;
}
