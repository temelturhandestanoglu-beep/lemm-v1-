#pragma once
#include <cstdint>
namespace DlssNr::LegacyFrame {
enum class Format { Unsupported, Rgba8, Bgra8, Rgb10 };
enum class Transfer { Unknown, CompatibleSdr, Sdr, NonSdr };
enum class Transport { Unknown, Dx12, Dx11, Dx9Host, Dx9, Vulkan, OpenGL };
enum class FrameUse { Automatic, WithoutFG };
}
namespace DlssNr::LegacyFrame {
// Assigned once to the logical swapchain, never to a rotating backbuffer. A
// recreated swapchain has a fresh identity even if COM reuses an old address.
struct SourceStamp {
 std::uint64_t identity=0,generation=0;
 Transfer transfer=Transfer::Unknown;
 bool operator==(const SourceStamp&)const=default;
};
class SourceHistory {
 std::uint64_t resetGeneration_=1,recordedGeneration_=0;
 SourceStamp recorded_{};
public:
 void Invalidate(){++resetGeneration_;}
 // A bypass belongs to the logical source, not the device or rotating buffer.
 // Unknown/foreign swapchains must not discard the active source's pending work.
 bool Invalidate(SourceStamp source){
  if(!source.identity||!source.generation||source!=recorded_)return false;
  Invalidate();return true;
 }
 bool ResetRequired(SourceStamp source)const {
  return !source.identity||!source.generation||source!=recorded_||resetGeneration_!=recordedGeneration_;
 }
 // Only the caller's successful Record commits the pending identity/reset. No
 // skipped, pending-fence, rejected or failed-record attempt consumes it.
 void Recorded(SourceStamp source){recorded_=source;recordedGeneration_=resetGeneration_;}
};
}
