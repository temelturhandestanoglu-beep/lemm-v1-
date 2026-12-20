# AMD MFG · Lemmylevni 2.2

- [versodv v1.5.5.1](https://github.com/versodv/noexcuse-fg/tree/795c5c85e5bbc1c87328dd7a438d011c8e6ba51e) is built from the historical MIT source. The original licence is in AMD-MFG-MIT.txt. Later source-available versions are not imported.
- Only the native RDNA 4 path is used. Windows 11, DX12, a compatible RX 9000 adapter and the game’s upscaler inputs are required. Hardware and OS checks remain in place. No additional model download is needed.
- The private SDK provider is an unmodified copy of the AMD FidelityFX SDK 2.4 signed frame generation binary. See the SDK licences supplied with Lemmylevni. AMD has no affiliation with this modification.
- Source changes and regression tests are in tools/amd-mfg and tests/lemmylevni2. The provider accepts only the reviewed private core, independent of other modules in the game. Neither the game DLLs nor the normal FSR provider are replaced.
