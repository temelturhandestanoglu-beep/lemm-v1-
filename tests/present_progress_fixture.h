#pragma once
#include "../OptiScaler/diagnostics/HostProgress.h"

// PresentExperimental declares these in its namespace. Extracted method bodies
// use the same aliases with the real, unbound CPU journal implementation.
namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;
