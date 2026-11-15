#pragma once
#include "LegacyGuideSafety.h"
#include <mutex>
#include <cstring>
#include <cmath>
#include <cstddef>

namespace AmdPresentExperimental::LegacyGuideSafety {
// asuint of the FP32 values returned by texture loads; FP16 payloads are not preserved.
enum GuideMode : std::uint32_t { SurfaceApplied=1,UncoverApplied=2,HasDepth=4,ReversedInput=8,InputsVerified=16 };
enum CaptureWord : std::uint32_t {
    State,Schema,ReasonMask,ModeFlags,PixelX,PixelY,OriginalX,OriginalY,OriginalZ,OriginalW,
    FullDepthBits,ConvertedHereBits,ExpectedFullW,ExpectedFullH,ExpectedFlowW,ExpectedFlowH,
    ObservedSourceW,ObservedSourceH,ObservedInputW,ObservedInputH,ObservedRawW,ObservedRawH,
    ObservedDepthW,ObservedDepthH,ObservedProxyW,ObservedProxyH,MappedMaskBits,MappedRawMotionXBits,MappedRawMotionYBits,
    CandidateXBits,CandidateYBits,RepairFlags
};
enum TargetReason : std::uint32_t { XNaN=1,YNaN=2,XInf=4,YInf=8,XRange=16,YRange=32 };
enum RepairFlag : std::uint32_t {
    RepairSuccess=1,UnverifiedSource=2,InvalidDonor=4,InvalidDepth=8,InvalidCandidate=16,InvalidMappedEvidence=32
};
struct CaptureDonor {
    std::uint32_t x=0,y=0,guideInputBits[4]{},rawFlowBits[4]{},proxyDepthBits=0,bilinearWeightBits=0,maskBits=0;
};
struct CapturePacket { std::uint32_t header[32]{}; CaptureDonor donors[4]{}; };
struct StatisticsBuffer { Counters original{}; RecoveryCounters recovery{}; CapturePacket capture{}; };
static_assert(sizeof(CaptureDonor)==52 && sizeof(CapturePacket)==336 && sizeof(StatisticsBuffer)==384);
static_assert(offsetof(StatisticsBuffer,recovery)==40 && offsetof(StatisticsBuffer,capture)==48);
struct FirstInvalidCapture {
    FrameStamp frame{};
    Counters originalCounters{};
    RecoveryCounters recovery{};
    CapturePacket gpu{};
    std::uintptr_t producerMotion=0,guideInput=0,rawMotion=0,fullDepth=0,proxyDepth=0,trustMask=0,fence=0;
    std::uint64_t submittedValue=0,completedValue=0,capturedTick=0,sessionEpoch=0;
    bool available=false;
};
inline float CaptureFloat(std::uint32_t bits){float value;std::memcpy(&value,&bits,4);return value;}
inline bool CaptureFinite(std::uint32_t bits){return (bits&0x7f800000u)!=0x7f800000u;}
inline bool CaptureNaN(std::uint32_t bits){return (bits&0x7fffffffu)>0x7f800000u;}
inline bool CaptureInf(std::uint32_t bits){return (bits&0x7fffffffu)==0x7f800000u;}
inline bool ValidCapture(const FirstInvalidCapture& c) {
    const auto& h=c.gpu.header;
    const auto& n=c.originalCounters;
    if(!c.available || !c.sessionEpoch || !Valid(c.frame) || !c.fence ||
       !c.producerMotion || !c.guideInput || !c.rawMotion || !c.trustMask ||
       c.submittedValue!=c.frame.serial || c.completedValue<c.submittedValue ||
       c.completedValue==UINT64_MAX || h[State]!=2 || h[Schema]!=1 || !h[ReasonMask] ||
       (h[ReasonMask]&~63u) || (h[ModeFlags]&~31u) || !h[RepairFlags] || (h[RepairFlags]&~63u) ||
       h[ExpectedFullW]!=c.frame.width || h[ExpectedFullH]!=c.frame.height ||
       !h[ExpectedFlowW] || !h[ExpectedFlowH] || h[PixelX]>=c.frame.width || h[PixelY]>=c.frame.height ||
       n.pixels!=std::uint64_t(c.frame.width)*c.frame.height || !n.invalidTargetMotion ||
       n.invalid>n.pixels || n.invalidTargetMotion>n.invalid ||
       c.recovery.repairedOnly>n.invalid || c.recovery.failedRepair>n.invalidTargetMotion ||
       std::uint64_t(c.recovery.repairedOnly)+c.recovery.failedRepair>n.invalidTargetMotion)return false;
    const float x=CaptureFloat(h[OriginalX]),y=CaptureFloat(h[OriginalY]);
    const std::uint32_t reasons=(CaptureNaN(h[OriginalX])?XNaN:0u)|(CaptureNaN(h[OriginalY])?YNaN:0u)|
        (CaptureInf(h[OriginalX])?XInf:0u)|(CaptureInf(h[OriginalY])?YInf:0u)|
        (CaptureFinite(h[OriginalX])&&std::abs(x)>c.frame.width?XRange:0u)|
        (CaptureFinite(h[OriginalY])&&std::abs(y)>c.frame.height?YRange:0u);
    if(reasons!=h[ReasonMask])return false;
    if(h[RepairFlags]&RepairSuccess){
        if(h[RepairFlags]!=RepairSuccess || !(h[ModeFlags]&InputsVerified) || !c.recovery.repairedOnly ||
           h[ObservedSourceW]!=h[ExpectedFullW] || h[ObservedSourceH]!=h[ExpectedFullH] ||
           h[ObservedInputW]!=h[ExpectedFlowW] || h[ObservedInputH]!=h[ExpectedFlowH] ||
           h[ObservedRawW]!=h[ExpectedFlowW] || h[ObservedRawH]!=h[ExpectedFlowH])return false;
        const float cx=CaptureFloat(h[CandidateXBits]),cy=CaptureFloat(h[CandidateYBits]);
        if(!CaptureFinite(h[CandidateXBits])||!CaptureFinite(h[CandidateYBits])||std::abs(cx)>c.frame.width||std::abs(cy)>c.frame.height ||
           !CaptureFinite(h[MappedMaskBits]) || CaptureFloat(h[MappedMaskBits])<0 || CaptureFloat(h[MappedMaskBits])>1 ||
           !CaptureFinite(h[MappedRawMotionXBits]) || !CaptureFinite(h[MappedRawMotionYBits]) ||
           std::abs(CaptureFloat(h[MappedRawMotionXBits]))>c.frame.width || std::abs(CaptureFloat(h[MappedRawMotionYBits]))>c.frame.height)return false;
        if((h[ModeFlags]&SurfaceApplied) && !(h[ModeFlags]&HasDepth))return false;
        if(h[ModeFlags]&HasDepth){
            if(!c.fullDepth||!c.proxyDepth || h[ObservedDepthW]!=h[ExpectedFullW] || h[ObservedDepthH]!=h[ExpectedFullH] ||
               h[ObservedProxyW]!=h[ExpectedFlowW] || h[ObservedProxyH]!=h[ExpectedFlowH] ||
               !CaptureFinite(h[FullDepthBits]) || CaptureFloat(h[FullDepthBits])<0 || CaptureFloat(h[FullDepthBits])>1 ||
               !CaptureFinite(h[ConvertedHereBits]) || CaptureFloat(h[ConvertedHereBits])<1 || CaptureFloat(h[ConvertedHereBits])>1e6)return false;
        }
        for(const auto& d:c.gpu.donors){
            if(d.x>=h[ExpectedFlowW]||d.y>=h[ExpectedFlowH] ||
               !CaptureFinite(d.bilinearWeightBits)||CaptureFloat(d.bilinearWeightBits)<0||CaptureFloat(d.bilinearWeightBits)>1 ||
               !CaptureFinite(d.maskBits)||CaptureFloat(d.maskBits)<0||CaptureFloat(d.maskBits)>1)return false;
            for(const auto* v:{d.guideInputBits,d.rawFlowBits}){
                for(int i=0;i<4;++i)if(!CaptureFinite(v[i]))return false;
                if(std::abs(CaptureFloat(v[0]))>c.frame.width||std::abs(CaptureFloat(v[1]))>c.frame.height ||
                   CaptureFloat(v[2])<0||CaptureFloat(v[2])>1||CaptureFloat(v[3])<0||CaptureFloat(v[3])>1)return false;
            }
            if((h[ModeFlags]&HasDepth) && (!CaptureFinite(d.proxyDepthBits)||CaptureFloat(d.proxyDepthBits)<1||CaptureFloat(d.proxyDepthBits)>1e6))return false;
        }
    }
    return true;
}
class FirstInvalidStore {
    mutable std::mutex mutex_;
    std::uint64_t epoch_=1;
    FirstInvalidCapture first_{};
public:
    std::uint64_t BeginSession(){std::lock_guard lock(mutex_);if(++epoch_==0)++epoch_;first_={};return epoch_;}
    std::uint64_t Epoch() const {std::lock_guard lock(mutex_);return epoch_;}
    bool NeedsCapture(std::uint64_t epoch) const {std::lock_guard lock(mutex_);return epoch==epoch_&&!first_.available;}
    bool Publish(const FirstInvalidCapture& capture,std::uint64_t epoch){
        if(capture.sessionEpoch!=epoch || !ValidCapture(capture))return false;
        std::lock_guard lock(mutex_);if(epoch!=epoch_||first_.available)return false;first_=capture;return true;
    }
    FirstInvalidCapture Read() const {std::lock_guard lock(mutex_);return first_;}
};
inline FirstInvalidStore FirstInvalid;
}
