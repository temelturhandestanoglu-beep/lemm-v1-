#include "mochi_manifest116_fixture.h"
#include <iostream>
#include <thread>
using namespace Manifest116;

int main(int argc, char** argv)
{
    try {
        if (argc < 3) throw std::runtime_error("mode and fixture root required");
        const std::string mode = argv[1];
        Fixture fixture(std::filesystem::absolute(argv[2]));
        nlohmann::json result = {{"case",mode},{"passed",true}};
        if (mode == "manifest") {
            if (argc != 4) throw std::runtime_error("manifest version required");
            fixture.manifest["product_version"] = argv[3]; fixture.Save();
            const bool actual = fixture.Verify();
            result["version"] = argv[3]; result["actual"] = actual; result["passed"] = actual;
        }
#if A1_HAS_ACCEPTOR
        else if (mode == "versions") {
            const std::pair<const char*,bool> cases[] = {{"1.1",true},{"1.1.2",true},{"1.1.5",true},
                {"1.1.6",true},{"1.1.10",true},{"",false},{"1.6.4",false},{"1.10",false},
                {"1.1.",false},{"1.1.x",false},{"1.1.5a",false},{"1.1.123456",false},
                {"1.1.7.1",true},{"1.1.7.10",true},{"1.1.7.",false},{"1.1..1",false},{"1.1.7.1.2",false},
                {"1.1.7.x",false},{"1.1.7.12345",false}};
            result["checks"] = nlohmann::json::array();
            for (const auto& [value, expected] : cases) {
                const bool actual = Assets::ProductVersionAccepted(value);
                result["checks"].push_back({{"value",value},{"expected",expected},{"actual",actual}});
                if (actual != expected) result["passed"] = false;
            }
        }
        else if (mode == "diagnostics") {
            const auto good = fixture.manifest;
            auto reject = [&] {
                fixture.Save();
                if (fixture.Verify() || PeerVerify(fixture.root, fixture.selection) ||
                    Assets::VerifyMochi(fixture.root, fixture.selection, [](const auto& p, auto n, const auto& h) {
                        return HashVerifier{}(p,n,h);
                    })) result["passed"] = false;
            };
            fixture.manifest["schema"] = 2; reject();
            fixture.manifest = good; fixture.manifest["release"] = "wrong"; reject();
            fixture.manifest = good; fixture.manifest["product_version"] = "1.1.x"; reject();
            std::vector<std::thread> threads;
            for (int i = 0; i != 12; ++i) threads.emplace_back([&] { PeerVerify(fixture.root, fixture.selection); });
            for (auto& thread : threads) thread.join();
            fixture.manifest = good; fixture.manifest["runtime_files"][0]["sha256"] = std::string(64, '0'); reject();
            fixture.manifest = good; fixture.manifest["model_files"][0]["sha256"] = std::string(64, '0'); reject();
            fixture.manifest = good; fixture.selection.shaderMask = Assets::kMochiCommon; reject();
            fixture.selection.shaderMask = 0; fixture.manifest = good; fixture.Save();
            if (!fixture.Verify()) result["passed"] = false;
            const char* expected[] = {"schema","release","product_version","runtime_dll","model_digest","shader_mask"};
            for (const auto* name : expected) if (logs[name] != 1) result["passed"] = false;
            if (logs.size() != 6 || !formatCorrect) result["passed"] = false;
            result["warning_counts"] = logs; result["two_translation_units"] = true;
            result["concurrent_rejections"] = 12;
        }
#endif
        else throw std::runtime_error("unsupported case");
        std::cout << result.dump() << '\n';
        return result["passed"].get<bool>() ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n'; return 2;
    }
}
