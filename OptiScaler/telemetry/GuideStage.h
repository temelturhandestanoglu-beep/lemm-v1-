#pragma once
#include "NrContinuity.h"

namespace Lemmylevni::Telemetry
{
enum class GuideStage : unsigned char
{
    NotRequested, MissingQueue, Swapchain, Device, Follow, BackBuffer, FrameSetup,
    QueueBusy, Timeout, Stopped, UnsupportedInput, Resize, Recording, Submission, Signal,
    PostUpscale, NoFlow, StampMismatch, MissingTextures, LowConfidence, SceneCut, Ready, OwnershipHandoff
};

inline GuideStage FrameGuideStage(NrContinuity::Outcome outcome, bool unwinding, bool submissionUnconfirmed,
                                  GuideStage submitStage)
{
    if (unwinding) {
        if (submissionUnconfirmed) return submitStage;
        return GuideStage::Recording;
    }
    using O = NrContinuity::Outcome;
    switch (outcome) {
    case O::QueueBusy: return GuideStage::QueueBusy;
    case O::Timeout: return GuideStage::Timeout;
    case O::Stopped: return GuideStage::Stopped;
    case O::UnsupportedFormat: return GuideStage::UnsupportedInput;
    case O::Resize: return GuideStage::Resize;
    case O::ConsumerFailed:
    case O::Exception: return GuideStage::Recording;
    case O::SubmissionFailed: return GuideStage::Submission;
    default: return GuideStage::NoFlow;
    }
}

inline const char* GuideStageName(GuideStage stage)
{
    switch (stage) {
    case GuideStage::MissingQueue: return "MissingQueue";
    case GuideStage::Swapchain: return "Swapchain";
    case GuideStage::Device: return "Device";
    case GuideStage::Follow: return "Follow";
    case GuideStage::BackBuffer: return "BackBuffer";
    case GuideStage::FrameSetup: return "FrameSetup";
    case GuideStage::QueueBusy: return "QueueBusy";
    case GuideStage::Timeout: return "Timeout";
    case GuideStage::Stopped: return "Stopped";
    case GuideStage::UnsupportedInput: return "UnsupportedInput";
    case GuideStage::Resize: return "Resize";
    case GuideStage::Recording: return "Recording";
    case GuideStage::Submission: return "Submission";
    case GuideStage::Signal: return "Signal";
    case GuideStage::OwnershipHandoff: return "OwnershipHandoff";
    case GuideStage::PostUpscale: return "PostUpscale";
    case GuideStage::NoFlow: return "NoFlow";
    case GuideStage::StampMismatch: return "StampMismatch";
    case GuideStage::MissingTextures: return "MissingTextures";
    case GuideStage::LowConfidence: return "LowConfidence";
    case GuideStage::SceneCut: return "SceneCut";
    case GuideStage::Ready: return "Ready";
    default: return "NotRequested";
    }
}
}
