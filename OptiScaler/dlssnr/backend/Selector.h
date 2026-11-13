#pragma once
#include "Kind.h"
namespace DlssNr::Backend
{
Kind RequestedKind();
Kind ActiveKindFromConfig();
bool SubmissionHooksWanted();
bool PresentRuntimeSupported();
}
