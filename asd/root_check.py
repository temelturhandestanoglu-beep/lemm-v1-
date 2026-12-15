"""Exercise pinned stock root-signature rules with lab-owned binding counts only."""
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

COMMIT = "70aa79d9222f8a2c659872a5df1ff519d2ae9674"
BASE = f"https://raw.githubusercontent.com/BlueHeisenberg/SCSKiller/{COMMIT}/src/SCSKiller.Core/Planning/"
FILES = {
    "RootSig.cs": (35317, "5594c45a5af23c4ea901d87551efa2a523ad3dd965eaf31e1a26ba84dcb8eb38"),
    "RootSig.Windows.cs": (1139, "358fba3a24800815297fc00f78028bc6403b7a71082ab27b53ba81458120d741"),
    "plan-rules.json": (34301, "ebae319d037c4ccb10dcb3063aa5ac6c7741d7daf6004118c2b72a2299943937"),
}
NOTICE = f"""// SCSKiller 1.4.10, Copyright (C) 2026 The SCSKiller authors
// SPDX-License-Identifier: GPL-3.0-or-later
// https://github.com/BlueHeisenberg/SCSKiller/tree/{COMMIT}
// LICENSE and LICENSE-EXCEPTION.txt at the above revision.
// Isolated stock test. Original method bodies with lab-provided dependencies.
"""
# Exact lines (one-based, inclusive) from the digest-checked file.
# Namespace, class, UeSamplers, Append, Vis, DenyBit, Desc, Selects,
# BuildStock, Quantize, SerializeException, Serialize and native declaration.
SPANS = ((1, 1), (5, 5), (17, 18), (38, 45), (48, 48), (50, 50), (52, 52),
         (61, 64), (82, 82), (175, 209), (258, 265), (377, 421), (488, 489))


def extract(root, name, data):
    if name == "plan-rules.json":
        rule, = (r for r in json.loads(data)["rules"] if r["id"] == "ue-5.5")
        if (rule["match"] != {"family": "Unreal", "from": "5.5", "to": "5.7"}
                or rule["requires"] != ["rs.stock.v1"]):
            raise ValueError("Unexpected stock rule")
        (root / "selected.json").write_text(json.dumps(rule), encoding="utf-8")
        return
    source = data.decode("utf-8-sig")
    if name == "RootSig.cs":
        lines = source.splitlines()
        source = "\n".join("\n".join(lines[a-1:b]) for a, b in SPANS) + "\n"
        name = "RootSig.Slice.cs"
    (root / name).write_text(NOTICE + source, encoding="utf-8")


def main():
    work = Path.cwd()
    here = Path(__file__).resolve().parent
    print("SCSKiller 1.4.10 Copyright (C) 2026 The SCSKiller authors GPL-3.0-or-later")
    with tempfile.TemporaryDirectory(prefix="root-reader-", dir=work) as tmp:
        root = Path(tmp)
        for name, (size, expected) in FILES.items():
            print("GET", BASE + name)
            with build_opener(NoRedirect()).open(BASE + name, timeout=90) as response:
                source = response.read(size + 1)
            digest = sha256(source).hexdigest()
            print("SCSKiller", name, len(source), "SHA256", digest)
            if len(source) != size or digest != expected:
                raise ValueError(f"Unexpected SCSKiller source {name}")
            extract(root, name, source)
        for name in ("RootCheck.cs", "RootCheck.csproj"):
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
        run("restore", "RootCheck.csproj", "--configfile", "NuGet.Config", "--no-cache")
        run("build", "RootCheck.csproj", "-c", "Release", "--no-restore", "--disable-build-servers")
        run("bin/Release/net10.0/RootCheck.dll", str(work))
    print("SCSKiller temporary stock source, rule and build removed")


if __name__ == "__main__":
    main()
