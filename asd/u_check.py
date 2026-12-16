"""Cross-check the U and X synthetic v2 fixtures with two isolated upstream sources."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.request import build_opener

from cue_check import BASE
from stable_test import NoRedirect

FILES = {
    "Shaders/FSerializedShaderArchive.cs": (
        2742, "ec7b5d0962eb7d803a12237e4cb585207e0a8552c6153b2482f12bb87455a40f"),
    "Shaders/FShaderCodeArchive.cs": (
        2801, "c6fb638f43a13eae1708c93b9db94f57899aea2c317af556fb73190e8fb7f163"),
}


def run(expected_digest: str, count: int):
    """Digest covers the concatenation of opaque ID, frequency byte and SHA256(payload) per row."""
    _run(expected_digest, count, None)


def run_maps(expected_digest: str, n: int, m: int, r: int):
    """Hash maps in file order, including each ordered shader reference."""
    if (type(n) is not int or type(m) is not int or type(r) is not int or
            not 1 <= m <= 256 or not max(n, m) <= r <= min(n*m, 4096)):
        raise ValueError("X CUE invalid table sizes")
    _run(expected_digest, n, (m, r))


def _run(expected_digest, count, shape):
    label = "U CUE" if shape is None else "X CUE"
    here = Path(__file__).resolve().parent
    work = Path.cwd()
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            os.environ.get("GITHUB_REF") != "refs/heads/arastirma/asd" or
            work != Path(os.environ["RUNNER_TEMP"]) / "asd"):
        raise RuntimeError(f"{label} research job only")
    if type(count) is not int or not 1 <= count <= 256 or not re.fullmatch("[0-9a-f]{64}", expected_digest):
        raise ValueError(f"{label} count or digest")
    fixture = work / ("u-fixture.bin" if shape is None else "x-fixture.bin")
    header = 28 + (93 * count if shape is None else 36*shape[0] + 37*count + 20*shape[1])
    if (not fixture.is_file() or fixture.is_symlink() or
            not header < fixture.stat().st_size <= 16 * 1024 * 1024):
        raise ValueError(f"{label} missing or invalid synthetic fixture")
    print(f"{label} CUE4Parse contributors, Apache-2.0, temporary unmodified source")
    with tempfile.TemporaryDirectory(prefix="u-reader-", dir=work) as tmp:
        root = Path(tmp)
        for path, (size, expected) in FILES.items():
            print(f"{label} GET", BASE + path)
            with build_opener(NoRedirect()).open(BASE + path, timeout=90) as response:
                source = response.read(size + 1)
            digest = sha256(source).hexdigest()
            print(f"{label} file", path, len(source), "SHA256", digest)
            if len(source) != size or digest != expected:
                raise ValueError(f"{label} unexpected source {path}")
            (root / Path(path).name).write_bytes(source)
        for name in ("UCheck.cs", "UCheck.csproj"):
            shutil.copyfile(here / name, root / name)
        (root / "NuGet.Config").write_text(
            "<configuration><packageSources><clear /></packageSources></configuration>",
            encoding="utf-8")
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", NUGET_PACKAGES=str(root / "packages"))

        def dotnet(*args, capture=False):
            print(f"{label} dotnet", *args)
            return subprocess.run(["dotnet", *args], cwd=root, env=env, text=True, check=True,
                                  stdout=subprocess.PIPE if capture else None).stdout

        versions = re.findall(r"^(10\.0\.\d+) ", dotnet("--list-sdks", capture=True), re.MULTILINE)
        if not versions:
            raise RuntimeError(f"{label} preinstalled .NET 10 SDK missing")
        sdk = max(versions, key=lambda v: int(v.split(".")[-1]))
        print(f"{label} SDK", sdk)
        (root / "global.json").write_text(json.dumps(
            {"sdk": {"version": sdk, "rollForward": "disable"}}), encoding="utf-8")
        dotnet("restore", "UCheck.csproj", "--configfile", "NuGet.Config", "--no-cache")
        dotnet("build", "UCheck.csproj", "-c", "Release", "--no-restore", "--disable-build-servers")
        tail = () if shape is None else ("maps", str(shape[0]), str(shape[1]))
        report = dotnet("bin/Release/net10.0/UCheck.dll", str(count), expected_digest, *tail, capture=True)
        print(report.rstrip())
        passed = (f"U CUE PASS count={count} digest={expected_digest} negative=3" if shape is None else
                  f"X CUE PASS shaders={count} maps={shape[0]} refs={shape[1]} digest={expected_digest} negative=5")
        if report.strip() != passed:
            raise RuntimeError(f"{label} missing confirmation")
    print(f"{label} temporary source and build removed")
