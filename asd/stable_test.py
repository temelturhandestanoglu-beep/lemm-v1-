"""Compile the pinned read-only cache reader in an isolated, temporary CI folder."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.request import HTTPRedirectHandler, build_opener

COMMIT = "70aa79d9222f8a2c659872a5df1ff519d2ae9674"
URL = (f"https://raw.githubusercontent.com/BlueHeisenberg/SCSKiller/{COMMIT}/"
       "src/SCSKiller.Core/Unreal/StablePipelineCache.cs")
DIGEST = "cce91dda3e19e3a09346ce96b4d1be0acca32c6ca0c7a142bb231acf8d4a87a5"
SIZE = 7551


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main(d=False):
    print("GET", URL)
    with build_opener(NoRedirect()).open(URL, timeout=90) as response:
        source = response.read(SIZE + 1)
    digest = sha256(source).hexdigest()
    print("SCSKiller StablePipelineCache.cs", len(source), "SHA256", digest)
    if len(source) != SIZE or digest != DIGEST:
        raise ValueError("Unexpected SCSKiller reader source")
    print("SCSKiller 1.4.10 Copyright (C) 2026 The SCSKiller authors GPL-3.0-or-later")
    here = Path(__file__).resolve().parent
    shaders = Path("shaders").resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="stable-reader-", dir=Path.cwd()) as tmp:
        root = Path(tmp)
        for name in ("StableTest.cs", "StableTest.csproj"):
            shutil.copyfile(here / name, root / name)
        (root / "StablePipelineCache.cs").write_bytes(source)
        (root / "NuGet.Config").write_text(
            "<configuration><packageSources><clear /></packageSources></configuration>",
            encoding="utf-8")
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", NUGET_PACKAGES=str(root / "packages"))

        def run(*args, capture=False):
            print("dotnet", *args)
            out = subprocess.run(["dotnet", *args], cwd=root, env=env, text=True,
                                 check=True, stdout=subprocess.PIPE if capture else None)
            return out.stdout

        installed = run("--list-sdks", capture=True)
        versions = re.findall(r"^(10\.0\.\d+) ", installed, re.MULTILINE)
        if not versions:
            raise RuntimeError("Preinstalled .NET 10 SDK missing")
        version = max(versions, key=lambda v: int(v.split(".")[-1]))
        print("Selected installed SDK", version)
        (root / "global.json").write_text(json.dumps(
            {"sdk": {"version": version, "rollForward": "disable"}}), encoding="utf-8")
        run("restore", "StableTest.csproj", "--configfile", "NuGet.Config", "--no-cache")
        run("build", "StableTest.csproj", "-c", "Release", "--no-restore", "--disable-build-servers")
        run("bin/Release/net10.0/StableTest.dll", *([str(shaders.parent), "d"] if d else [str(shaders)]))
    print("Stable cache reader temporary source and build removed")


if __name__ == "__main__":
    main()
