#include "mochi_manifest116_fixture.h"
namespace Manifest116 {
bool PeerVerify(const std::filesystem::path& root, const Assets::ModelSelection& selection)
{
    return Assets::VerifyMochi(root, root, selection, [](const auto& path, auto size, const auto& sha) {
        return HashVerifier{}(path, size, sha);
    });
}
}
