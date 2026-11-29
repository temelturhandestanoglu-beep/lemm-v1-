"""Independent HF6 wire ID expectations. Append new IDs and keep these meanings."""
import hashlib
import json
from pathlib import Path
source = Path(__file__).resolve().parents[2]
schema = json.loads((source/"tools/fault-evidence-schema-v1.json").read_text())
expected = """
BridgeBinding HostProgressScope HostFailure OriginalPresent F5Worker F5Adopt F5FlowInit F5TrustInit
F5CompileShader F5SerializeRoot F5CreateRoot F5CreatePipeline F5CreateHeap F5CreateResource
FlowSerializeRoot FlowCreateRoot FlowCreatePipeline FlowCreateHeap FlowBytecode
TrustSerializeRoot TrustCreateRoot TrustCreatePipeline TrustCreateHeap TrustCreateResource TrustBytecode
SnapshotWait PostWait FrameWait SnapshotFence PostFence FrameFence FenceArm QueueSignal MochiCompletion
MochiModelWorker MochiGameSubmitted MochiExecute MochiCreate MochiPrepareSession MochiPrepareModel
MochiPrepareFrame MochiInputs MochiOutputs MochiEnqueue MochiGetInfo MochiRetire MochiCancel
DanielWorker DanielSignal DanielSubmitted DanielCompleted DanielReceipt DanielDestroy DanielCreate DanielContextObserve
DanielBind DanielDispatch DanielObserve DanielRetain DanielAssetHost DanielAssetModel DanielAssetCarrier
DanielSettingsFile DanielDemand DanielDemandDelivery DanielModelRequest DanielFileWrite DanielFileFlush DanielFileReplace
DanielAssetIndex NrProfileRejected NrSelection NrModelChange MenuKey OverlayApplied NrShortcutApplied DeviceReason11
DeviceReason12 FirstChance DumpCreate DumpWrite GuideProofDecision GuideExportDecision DanielPresentExecute MochiFrameProof
NrTypedDecision DanielBridgeExecute FgLock F5StartError F5Init F5SafetyInit F5SceneCut MochiPrepareReceipt XePresentStatus MochiDestroyFailedSession MochiIdleRetireRequest MochiIdleRelease DanielAssetProbe
MochiDirectEnqueue DanielFileCreate DanielPresentReceipt DanielPreSrReceipt PreSrSubmitDecision DecisionSamples NrAssetWorker MochiSetControls MochiProducerSignal
""".split()
for number,name in enumerate(expected,1):
    assert schema["sites"][str(number)][0] == name, (number,name)
assert schema["sites"]["1"][2:] == ["OptiScaler/diagnostics/FaultEvidence.h","authenticated host binding"]
assert schema["domain"][:11] == ["None","HResult","Win32","Win32Wait","Ffx","XeFG","Ngx","ExceptionCode","Boolean","Vulkan","Lmxxf"]
# Freeze the full reviewed tuples too, including path, component and operation.
rows=[schema["sites"][str(i)] for i in range(1,99)]
encoded=json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode("utf-8")
assert hashlib.sha256(encoded).hexdigest()=="a1a855d6fbef2d2122b3e95bf6cbac315593f62abcb1c67ec937d7b613b3312a"
tail=[
    ["MochiDirectEnqueue","backend","OptiScaler/dlssnr/backend/LmxxfEvaluateCut.h","direct-list runtime EnqueueHip"],
    ["DanielFileCreate","nvngx","OptiScaler/framegen/nvngx/DanielRuntime.cpp","terminal CREATE_NEW settings failure"],
    ["DanielPresentReceipt","amd","OptiScaler/dlssnr/amd/PresentExperimental.h","final Present public output receipt eligibility"],
    ["DanielPreSrReceipt","amd","OptiScaler/dlssnr/amd/AmdBridge.cpp","pre-SR public output receipt eligibility"],
    ["PreSrSubmitDecision","amd","OptiScaler/dlssnr/amd/AmdBridge.cpp","pre-SR submission callback eligibility"],
    ["DecisionSamples","diagnostics","OptiScaler/diagnostics/FaultEvidenceOperations.h","suppressed producer decision repeats"],
    ["NrAssetWorker","backend","OptiScaler/dlssnr/backend/NrAssetCheck.h","local NR asset verification or metadata worker"],
    ["MochiSetControls","backend","OptiScaler/dlssnr/backend/LmxxfBackend.cpp","runtime SetControls"],
    ["MochiProducerSignal","backend","OptiScaler/dlssnr/backend/LmxxfBackend.cpp","producer queue fence signal"],
]
assert len(schema["sites"])>=len(expected)
for i, row in enumerate(tail,99):assert schema["sites"][str(i)]==row
for site, number, count in (("MochiProducerSignal",107,1),("QueueSignal",33,3)):
    body=(source/schema["sites"][str(number)][2]).read_text()
    assert body.count("LmvEvidence::Signal(LmvEvidence::Site::"+site+",")==count
print("PASS", len(expected), "historical sites and 11 domains")
