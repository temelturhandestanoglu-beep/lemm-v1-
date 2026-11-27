#pragma once

namespace DlssNr::LemmylevniControls
{
struct HostModelFlags { bool original, int4; };
inline constexpr HostModelFlags ModelFlags(int model)
{
    return { model == 2 || model == 3, false };
}
inline constexpr int SelectedModel(int storedModel, bool original, bool int4)
{
    // Old profile/ABI input is normalized; neither retired choice is published again.
    return int4 || original || storedModel == 2 || storedModel == 3 ? 2 : 0;
}
} // namespace DlssNr::LemmylevniControls
