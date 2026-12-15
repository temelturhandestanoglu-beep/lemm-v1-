"""Prepare the original SCSKiller reader only in the temporary build directory."""
from hashlib import sha256
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

COMMIT = "70aa79d9222f8a2c659872a5df1ff519d2ae9674"
URL = f"https://raw.githubusercontent.com/BlueHeisenberg/SCSKiller/{COMMIT}/proxy/proxy.cpp"
DIGEST = "c06549af2006a67f8e1d122033221c159f38b9b2f07b5be4ca0afa29009fa708"
SIZE = 439749
# One-based inclusive. Excludes Writer, build, proxy entry points and interception code.
RANGES = ((91, 91), (94, 94), (107, 107), (516, 516), (627, 812), (833, 848))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def extract(data):
    digest = sha256(data).hexdigest()
    print("SCSKiller proxy/proxy.cpp", len(data), "SHA256", digest)
    if len(data) != SIZE or digest != DIGEST:
        raise ValueError("Unexpected SCSKiller source")
    lines = data.splitlines(keepends=True)
    result = bytearray((
        "// SCSKiller 1.4.10, original reader excerpts\n"
        "// Copyright (C) 2026 The SCSKiller authors\n"
        "// SPDX-License-Identifier: GPL-3.0-or-later\n"
        f"// {URL}\n"
        "// See LICENSE and LICENSE-EXCEPTION.txt at that commit.\n"
    ).encode("ascii"))
    for start, end in RANGES:
        result.extend(f'#line {start} "SCSKiller/proxy/proxy.cpp"\n'.encode("ascii"))
        result.extend(b"".join(lines[start - 1:end]))
    return bytes(result)


if __name__ == "__main__":
    print("GET", URL)
    with build_opener(NoRedirect()).open(URL, timeout=90) as response:
        source = response.read(SIZE + 1)
    generated = extract(source)
    Path("reference.inc").write_bytes(generated)
    print("reference.inc", RANGES, len(generated), "SHA256", sha256(generated).hexdigest())
