#pragma once
#include "Kind.h"
#include "NrLiveSwitch.h"
namespace DlssNr::Backend
{
Kind RequestedKind();
Kind ActiveKindFromConfig();
bool SubmissionHooksWanted();
bool PresentRuntimeSupported();
Live::Request RequestedSelection();
bool RequestSelection(Kind);
void ModelChanged(Kind);
void ObserveSelection(Kind);
void ObserveSelection(std::uintptr_t owner,Kind,bool pending=false,bool finalImage=false);
Kind ObservedSelection();
// Keep entry seams reachable while a target prepares or an old owner drains.
bool WorkRequested();
bool PresentWorkRequested();
}
