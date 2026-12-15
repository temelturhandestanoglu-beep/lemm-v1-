"""Cross-check synthetic v28 bodies in an isolated, source-only CUE4Parse test."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.request import build_opener

from stable_test import NoRedirect

COMMIT = "cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f"
BASE = f"https://raw.githubusercontent.com/FabianFG/CUE4Parse/{COMMIT}/CUE4Parse/UE4/"
FILES = {
    "Shaders/PSOPipelineCache/FPipelineCacheFileFormatPSO.cs": (
        11468, "41258b6d6484160f5b2536c599c40e1f4b3fcfe7c7ac17f5e48d175adcf0665c"),
    "Objects/Core/RHI/RHIDefenitions.cs": (
        6752, "864ce9a4e389689d33edf7060ecbad8a1fea875aaa75b0eff93e17280990245a")
}


def main():
    here = Path(__file__).resolve().parent
    work = Path.cwd()
    print("CUE4Parse contributors, Apache-2.0, unmodified PSO reader and RHI enums")
    with tempfile.TemporaryDirectory(prefix="cue-reader-", dir=work) as tmp:
        root = Path(tmp)
        for path, (size, expected) in FILES.items():
            print("GET", BASE + path)
            with build_opener(NoRedirect()).open(BASE + path, timeout=90) as response:
                source = response.read(size + 1)
            digest = sha256(source).hexdigest()
            print("CUE4Parse", path, len(source), "SHA256", digest)
            if len(source) != size or digest != expected:
                raise ValueError(f"Unexpected CUE4Parse source {path}")
            (root / Path(path).name).write_bytes(source)
        for name in ("CueCheck.cs", "CueCheck.csproj"):
            shutil.copyfile(here / name, root / name)
        (root / "NuGet.Config").write_text(
            "<configuration><packageSources><clear /></packageSources></configuration>",
            encoding="utf-8")
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", NUGET_PACKAGES=str(root / "packages"))

        def run(*args, capture=False):
            print("dotnet", *args)
            return subprocess.run(["dotnet", *args], cwd=root, env=env, text=True, check=True,
                                  stdout=subprocess.PIPE if capture else None).stdout

        versions = re.findall(r"^(10\.0\.\d+) ", run("--list-sdks", capture=True), re.MULTILINE)
        if not versions:
            raise RuntimeError("Preinstalled .NET 10 SDK missing")
        sdk = max(versions, key=lambda v: int(v.split(".")[-1]))
        print("Selected installed SDK", sdk)
        (root / "global.json").write_text(json.dumps(
            {"sdk": {"version": sdk, "rollForward": "disable"}}), encoding="utf-8")
        run("restore", "CueCheck.csproj", "--configfile", "NuGet.Config", "--no-cache")
        run("build", "CueCheck.csproj", "-c", "Release", "--no-restore", "--disable-build-servers")
        run("bin/Release/net10.0/CueCheck.dll", str(work))
    print("CUE4Parse temporary source and build removed")


if __name__ == "__main__":
    main()
