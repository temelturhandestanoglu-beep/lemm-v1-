"""Reproduce x86 bridge interval-table retention with synthetic identities, no Windows calls."""
import csv
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
REVISIONS = ("63312fbb6eed0e4ce8f803119dc171c88f5ac9be", "9532cdcd5d791e10b106ff6b1c886a3a044bd35a")

CPP = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <optional>
#include <utility>
#include <vector>
using UINT = unsigned;
struct Device {};
struct Bridge {
@INTERVALS@
@METHODS@
};

int main()
{
    // Only one simulated identity is alive at a time. Keep the storage to
    // control address reuse independently of the allocator's free list.
    std::array<std::optional<Device>,4096> objects;
    for (size_t span : {1,2,32,4096}) {
        Bridge bridge;
        for (size_t i=0; i<objects.size(); ++i) {
            auto& slot=objects[i % span];
            Device* device=&slot.emplace();
            UINT interval=(i & 3);
            bridge.SetInterval(device,interval);
            assert(bridge.Interval(device)==interval);
            slot.reset();
            if ((i & (i+1))==0)
                std::printf("%zu,%zu,%zu,%zu,%zu,%zu\n",span,i+1,bridge.intervals.size(),
                            bridge.intervals.capacity(),sizeof(bridge.intervals.front()),sizeof(Device*)*8);
        }
    }
}
"""


def probe(revision, writer):
    text = subprocess.check_output(["git", "show", revision + ":tools/dx9-x86/bridge.h"], cwd=ROOT,
                                   text=True, timeout=30)
    members = [s for s in text.splitlines() if ">> intervals;" in s]
    start = text.index("    void SetInterval(")
    methods = text[start:text.index("    void Drop()", start)]
    if len(members) != 1 or text.count("intervals") != 1 + methods.count("intervals"):
        raise RuntimeError("Recheck table ownership and release paths")
    fragment = members[0] + methods
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "intervals"
        source = CPP.replace("@INTERVALS@", members[0]).replace("@METHODS@", methods)
        subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-x", "c++", "-", "-o", exe],
                       input=source, text=True, timeout=60, check=True)
        for trial in range(1, 4):
            observations = subprocess.check_output([exe], text=True, timeout=30)
            records = list(csv.reader(io.StringIO(observations)))
            if len(records) != 52:
                raise RuntimeError("Missing observations")
            writer.writerows([[revision, hashlib.sha256(fragment.encode()).hexdigest(), trial, *r] for r in records])


if __name__ == "__main__":
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["revision", "fragment_sha256", "process", "address_pool", "cycles", "entries",
                     "capacity", "entry_bytes", "test_pointer_bits"])
    for ref in REVISIONS:
        probe(ref, output)
