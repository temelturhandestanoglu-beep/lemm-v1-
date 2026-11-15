"""Reproduce the 1080p vendor-reference atlas comparison with ANR FG-V.B16 (Linux).

Usage: python tests/anr_atlas_replay159.py --kit /path/to/kit --old /path/to/1.5.8 \
    --new /path/to/1.5.9 --out /path/to/fresh-directory
The kit's bin/check must support the configured Vulkan device. Color is packed RGB10.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import anr_thin_scene159 as thin
from test_anr_tag_extent159 import compile_emitter

WIDTH, HEIGHT = 1920, 1080
ORIGIN = (96, 48)

def selected_region(repo, work):
    # Exercise SL1/DX12, SL2/DX12 and SL2/Vulkan using each revision's collector and final tag fields.
    body = """
int main() {
    sl::Resource resource{};
    resource.width = 2016;
    resource.height = 1128;
    sl::Extent viewport{48, 96, 1920, 1080};
    sl::ResourceTag tag{&resource, sl::kBufferTypeMotionVectors, sl::eValidUntilPresent, &viewport};
    for (int route : {0, 1, 2}) {
        const bool vulkan = route == 2;
        Stored stored{};
        bool accepted = route == 0 ? legacy({true, {48,96,1920,1080}}, {2016,1128}, stored)
                                   : modern(tag, vulkan, {2016,1128}, stored);
        if (!accepted) return 2;
        const auto out = send(stored, vulkan);
        std::printf("%u %u %u %u\\n", out.left, out.top, out.width, out.height);
    }
}
"""
    binary = compile_emitter(repo, work, body)
    rectangles = [tuple(map(int, row.split())) for row in subprocess.check_output([binary], text=True).splitlines()]
    if len(rectangles) != 3 or len(set(rectangles)) != 1 or rectangles[0][2:] != (WIDTH, HEIGHT):
        raise RuntimeError(f"Unexpected source rectangles: {rectangles}")
    return rectangles[0]


def prepare(src, dest, selected):
    left, top, width, height = selected
    dest.mkdir()
    for source in src.glob("*.bin"):
        target = dest / source.name
        if source.name in ("motion0.bin", "motion10.bin"):
            # Each uint32 preserves the original two binary16 channels exactly.
            content = np.fromfile(source, "<u4").reshape(HEIGHT, WIDTH)
            texture = np.zeros((HEIGHT + ORIGIN[1], WIDTH + ORIGIN[0]), dtype="<u4")
            texture[ORIGIN[1]:, ORIGIN[0]:] = content
            texture[top:top+height, left:left+width].copy().tofile(target)
        else:
            target.symlink_to(source)


def compare(kit, inputs, output, multiplier, scene):
    phase = (multiplier - 1) / multiplier
    reference = kit / "references" / f"timing-1080p-t{phase}.bin"
    command = ["bin/check", "--program", "programs/portable-1080p",
               "--program-portable", "programs/portable-1080p", "--kernels", "kernels",
               "--kernels-portable", "kernels-portable", "--path", "portable",
               "--inputs", str(inputs), "--images", "1", "--image-output", "1",
               "--t", str(phase), "--multiplier", str(multiplier), "--reference", str(reference),
               "--bar", "0", "--frames", "1", "--steps", "1", "--out", str(output)]
    with output.with_suffix(".log").open("w") as log:
        subprocess.run(command, cwd=kit, stdout=log, stderr=subprocess.STDOUT, check=True)
    metadata = next(json.loads(line) for line in output.with_suffix(".log").read_text().splitlines() if line.startswith("{"))
    if abs(metadata["t"] - phase) > 1e-5:
        raise ValueError("Actual SDK phase differs from requested phase")
    actual = np.fromfile(output, "<u4").reshape(HEIGHT, WIDTH)
    if scene == "thin":
        return dict(runtime=metadata["adapter"], **thin.score(actual, phase))
    truth = np.fromfile(reference, "<u4").reshape(HEIGHT, WIDTH)
    absolute = np.zeros((HEIGHT, WIDTH), dtype=float)
    squared = 0.0
    for shift in (0, 10, 20):
        delta = (((actual >> shift) & 1023).astype(float) - ((truth >> shift) & 1023)) * (255.0 / 1023)
        squared += np.mean(delta**2) / 3
        absolute += np.abs(delta) / 3
    motion = np.fromfile(kit / "inputs/timing-1080p/motion10.bin", "<f2").reshape(HEIGHT, WIDTH, 2)
    magnitude = np.linalg.norm(motion * np.array([WIDTH, HEIGHT]), axis=2)
    moving = magnitude > np.percentile(magnitude, 90)
    return {"rgb_psnr_db": float(10*np.log10(255**2/squared)), "rgb_mae_255": float(absolute.mean()),
            "high_motion_mae_255": float(absolute[moving].mean()), "runtime": metadata["adapter"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit", "old", "new", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--scene", choices=("vendor", "thin"), default="vendor",
                        help="Vendor reference or analytically generated foreground and thin lines")
    args = parser.parse_args()
    kit, output = args.kit.resolve(), args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    original = kit / "inputs/timing-1080p"
    if args.scene == "thin":
        original = output / "original"
        thin.inputs(kit, original)
    report = {}
    for name, repo in (("old", args.old), ("new", args.new)):
        with tempfile.TemporaryDirectory() as work:
            rect = selected_region(repo.resolve(), Path(work))
        inputs = output / (name+"-inputs")
        prepare(original, inputs, rect)
        report[name] = {"selected": rect}
        for m in (2, 4):
            report[name][str(m)+"x"] = compare(kit, inputs, output/f"{name}-{m}x.bin", m, args.scene)
    print(json.dumps(report, indent=2))
    (output/"comparison.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    main()
