"""Exercise SL2 guide collection and same-object DLSSG format transitions at mocked SDK boundaries."""
import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path


def body(source, signature):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().repo.resolve()
    provider = root / "OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp"
    collector = root / "OptiScaler/inputs/FG/Streamline_Inputs.cpp"
    cpp = provider.read_text()
    sl = collector.read_text()
    common = provider.with_name("DLSSG_Common.cpp").read_text()
    generic = provider.parents[1].joinpath("IFGFeature.cpp").read_text()
    header = collector.with_suffix(".h").read_text()
    report = header[header.index("bool reportResource("):].split(";", 1)[0] + ";"
    fixture = Path(__file__).with_name("fg_guide_identity_22.cpp.in").read_text()
    mutex = (root / "OptiScaler/OwnedMutex.h").read_text()
    fixture = fixture.replace("OWNED_MUTEX", mutex[mutex.index("class OwnedMutex"):])
    fixture = fixture.replace("REPORT_DECL", report)
    fixture = fixture.replace("RESOURCE_TOKEN", "id" if "optional" in report else "id.value_or(0)")
    members = header[header.index("    std::mutex _frameBoundaryMutex"):header.index("\n  public:")]
    fixture = fixture.replace("COLLECTOR_MEMBERS", members)
    dx_header = provider.with_suffix(".h").read_text()
    publication = ""
    if "enum class GuidePresentState" in dx_header:
        publication = dx_header[dx_header.index("    enum class GuidePresentState"):dx_header.index("    uint32_t _guideHoldSince")]
    fixture = fixture.replace("GUIDE_PUBLICATION", publication)
    fields = dx_header.split("std::optional<bool> _haveHudless = std::nullopt;",1)[1].split("ID3D12Fence",1)[0]
    fixture = fixture.replace("FORMAT_MEMBERS", fields)
    fixture = fixture.replace("CHANGE_REQUESTED", "(c.fg._pendingDisable.load() & 2)" if "_guideFormat.Request" in cpp else "State::Instance().fgChanged")
    parts = []
    if "void DLSSG_Dx12::DeactivateUnderLock(" in cpp:
        parts.append(body(cpp, "void DLSSG_Dx12::DeactivateUnderLock("))
    if "Sl_Inputs::FrameOwner Sl_Inputs::OwnerOf(" in sl:
        parts.append(body(sl, "Sl_Inputs::FrameOwner Sl_Inputs::OwnerOf("))
        parts.append(body(sl, "void Sl_Inputs::SelectOwner("))
    if "struct Sl_Inputs::FrameWrite" in sl:
        parts.append(sl[sl.index("struct Sl_Inputs::FrameWrite"):sl.index("void Sl_Inputs::CheckForFrame")])
    if "void Sl_Inputs::ApplyPresent(" in sl:
        parts.append(body(sl, "void Sl_Inputs::ApplyPresent("))
    for source, signatures in [
        (generic, ["UINT64 IFGFeature::StartNewFrame(", "int IFGFeature::GetDispatchIndex("]),
        (common, ["void DLSSG_Common::Activate(", "void DLSSG_Common::Deactivate("]),
        (sl, ["void Sl_Inputs::CheckForFrame(", "int Sl_Inputs::IndexForFrameId(", "bool Sl_Inputs::setConstants(", "bool Sl_Inputs::evaluateState(",
              "static std::optional<FG_ResourceType> GetResourceType(", "bool Sl_Inputs::reportResource(", "void Sl_Inputs::markPresent("]),
        (cpp, ["void DLSSG_Dx12::Deactivate(", "bool DLSSG_Dx12::TryReleaseObjects(", "void DLSSG_Dx12::EvaluateStateUnderLock(",
               "bool DLSSG_Dx12::SetResource(", "bool DLSSG_Dx12::Dispatch("]),
    ]:
        parts.extend(body(source, signature) for signature in signatures)
    parts.append(body(generic, "void IFGFeature::UpdateTarget(").replace("IFGFeature::", "DLSSG_Common::"))
    for part in parts:
        print(hashlib.sha256(part.encode()).hexdigest(), part.splitlines()[0], flush=True)
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / "identity.cpp"
        source.write_text(fixture.replace("PRODUCTION_BODIES", "\n\n".join(parts)))
        binary = source.with_suffix("")
        subprocess.run(["g++", "-std=c++20", "-O1", "-pthread", "-fsanitize=undefined", "-include", "chrono", "-include",
                        str(root / "OptiScaler/framegen/FgWarningLimiter.h"),
                        "-fno-sanitize-recover=all", "-I", str(root), "-I", str(Path(__file__).resolve().parents[1]), str(source), "-o", str(binary)], check=True)
        return subprocess.run([str(binary)], timeout=20).returncode


if __name__ == "__main__":
    raise SystemExit(main())
