"""Single entry point. Run from a source tree, no game installation required."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

os.chdir(Path(__file__).resolve().parent)
os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
sys.dont_write_bytecode = True
from tools.common import ROOT, WORK, safe, doctor, run, read, save, build, digest


def arguments():
    parser = argparse.ArgumentParser(description="LNR · bağımsız araştırma")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in (
        "doctor",
        "pilot",
        "generate",
        "train",
        "export",
        "replay",
        "evaluate",
        "benchmark",
        "test",
        "report",
        "verify",
        "clean",
        "parity",
    ):
        p = sub.add_parser(cmd)
        if cmd in ("generate", "evaluate"):
            p.add_argument(
                "--split",
                choices=["dev", "exam"] + (["train", "both"] if cmd == "generate" else []),
                default="dev" if cmd == "evaluate" else "both",
            )
        if cmd == "train":
            p.add_argument("--stage", choices=["A1", "A2", "A4", "single"], default="A1")
            p.add_argument("--preset", choices=["pilot", "full", "temporal"])
            p.add_argument("--parent", type=Path)
            p.add_argument("--resume", type=Path)
            p.add_argument("--seed", type=int)
            p.add_argument("--stop", type=int)
            p.add_argument("--study", action="store_true")
        if cmd in ("export", "parity"):
            p.add_argument("--checkpoint", type=Path, required=True)
        if cmd in ("benchmark", "replay", "test", "parity"):
            p.add_argument("--vk", action="store_true")
        if cmd in ("benchmark", "replay", "evaluate", "parity"):
            p.add_argument("--model", type=Path, default=ROOT / "model/A1.lnm")
            p.add_argument("--mode", type=int, choices=[0, 1, 2], default=0)
        if cmd == "evaluate":
            p.add_argument("--reference", type=Path)
        if cmd in ("benchmark", "replay"):
            p.add_argument("--input", type=Path)
            p.add_argument("--precision", choices=["fp16", "fp32"], default="fp32")
        if cmd == "benchmark":
            p.add_argument("--full", action="store_true")
        if cmd == "replay":
            p.add_argument("--debug", action="store_true")
            p.add_argument(
                "--policy",
                choices=[
                    "full",
                    "legacy",
                    "estimated",
                    "noDepth",
                    "noHUD",
                    "wrong",
                    "reset",
                    "noFlow",
                    "auto",
                ],
                default="full",
            )
    return parser.parse_args()


def main():
    safe(WORK).mkdir(exist_ok=True)
    os.environ["TMPDIR"] = str(WORK)
    args = arguments()
    cmd = args.command
    if cmd == "pilot":
        from tools.pilot import pilot

        return pilot()
    if cmd == "clean":
        from tools.clean import clean

        return clean()
    config = {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()}
    with run(cmd, config) as (p, m):
        if cmd == "doctor":
            m["machine"] = doctor()
            build()
            print(json.dumps(m["machine"], indent=2))
            return
        import numpy as np
        from data.scenes import generate, verify
        from tools.play import binary, stream, frames, execute, replay, check_export
        from tools.delivery import report, check_weights, verify as verify_delivery
        from tools.evaluate import evalset, verify_lock

        root = WORK / "full"
        if cmd == "verify":
            m["result"] = verify_delivery()
            print(m["result"])
            return
        if cmd == "report":
            print(report(p))
            return
        if cmd == "train":
            from model.fit import fit
            from model.study import study

            preset = args.preset or ("temporal" if args.stage in ("A2", "A4") else "full")
            cfg = read(ROOT / f"configs/{preset}.json")
            if cfg["small"]:
                root = WORK / "small"
            if args.seed is not None:
                cfg["seed"] = args.seed
            for s in ("train", "dev"):
                generate(root, s, cfg["small"])
            if args.study:
                if not args.parent or cfg["small"]:
                    raise ValueError("--study needs full A1 --parent last.pt")
                study(args.parent)
                study(args.parent, True)
                return
            m["fit"] = fit(root, p, cfg, args.stage, args.parent, args.resume, args.stop)
            if m["fit"]["interrupted"]:
                print("Kesinti kaydı", p / "last.pt")
                m["decision"] = "interrupted"
            else:
                print(p / "best.lnm", m["fit"]["best"])
            return
        if cmd == "generate":
            if args.split == "exam":
                verify_lock(ROOT / "evidence/exam-lock.json", ROOT / "model")
            for s in ("train", "dev") if args.split == "both" else [args.split]:
                generate(root, s)
            m["counts"] = verify(root)
            print(m["counts"])
            return
        vk = getattr(args, "vk", False)
        if cmd == "test":
            folder = build(vk)
            subprocess.run(
                ["ctest", "--test-dir", folder, "-C", "Release", "--output-on-failure"], check=True
            )
            if vk:
                os.environ["LNR_VK_EXE"] = str(binary(True))
            subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], check=True
            )
            m["decision"] = "GEÇTİ"
            return
        build(vk)
        if cmd == "export":
            import torch
            from model.net import Net, export

            state = torch.load(safe(args.checkpoint), weights_only=True)
            net = Net()
            net.load_state_dict(state["best"])
            m["model"] = export(net, p / "best.lnm")
            d = dict(np.load(generate(root, "dev")[0]))
            m["errors"] = check_export(
                p, args.checkpoint, p / "best.lnm", d, 0 if state["stage"] in ("A1", "single") else 2
            )
            print(p / "best.lnm")
            return
        m["model"] = check_weights(args.model)
        if cmd == "parity":
            from tools.parity import compare

            generate(root, "dev")
            r = compare(p, args.model, safe(args.checkpoint), args.mode, vk)
            if not r["passed"]:
                raise ArithmeticError("precision tolerance")
            print(p / "parity.json")
        if cmd == "replay":
            src = args.input
            if src is None or src.suffix == ".npz":
                if src is None:
                    src = generate(WORK / "small", "dev", True)[0]
                with np.load(src, allow_pickle=False) as f:
                    d = {k: f[k] for k in ("x", "cut", "mv", "depth", "hud") if k in f}
                src = p / "input.lnr"
                stream(src, frames(d, args.policy))
            elif src.suffix == ".json" and args.policy == "full":
                from tools.contract import unpack

                m["descriptor"] = digest(src)
                source = src
                src = p / "input.lnr"
                stream(src, unpack(source))
            elif args.policy != "full":
                raise ValueError("LNR1 stream already normalized")
            dst = p / "result.rgb"
            m["input_hash"] = digest(src)
            stats = execute(args.model, src, dst, args.mode, int(args.debug), vk, args.precision)
            save(p / "timings.json", stats)
            m.update(frames=len(stats["frames"]), output=digest(dst), precision=args.precision)
            print(dst, m["frames"], "kare", m["output"])
        if cmd == "benchmark":
            from tools.bench import bench

            m["precision"] = args.precision
            bench(p, binary(vk), args.model, args.mode, vk, args.precision, args.full, args.input)
            print(p / "benchmark.json")
        if cmd == "evaluate":
            if args.reference:
                from tools.reference import compare

                if args.split == "exam":
                    raise ValueError("external reference separate from synthetic exam")
                m["comparison"] = compare(
                    args.reference, lambda d: replay(p, args.model, d, args.mode, "legacy")
                )
                print(m["comparison"])
            else:
                if args.model != ROOT / "model/A1.lnm" or args.mode:
                    raise ValueError("fixed candidates for synthetic study")
                selected = None
                if args.split == "exam":
                    lock = verify_lock(ROOT / "evidence/exam-lock.json", ROOT / "model")
                    selected = lock["selected"]
                    m["lock"] = digest(ROOT / "evidence/exam-lock.json")
                    m["replication"] = (ROOT / "evidence/exam/rows.json.gz").exists()
                files = generate(root, args.split)
                m["manifest"] = digest(root / args.split / "manifest.json")
                r = evalset(p, files, ROOT / "model", selected)
                m.update(choice=r["selected"], learning=r["learning"])
                print(p / "summary.json", m["choice"])


if __name__ == "__main__":
    main()
