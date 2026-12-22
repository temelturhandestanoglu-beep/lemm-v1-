"""Apply RENK-PLAN.md without rounding or approval override."""

import json, argparse
from pathlib import Path
import numpy as np
from .sade_renk import FROZEN
from .color_train import LIMITS, decide
from .scenes import PAIRED, TRAIN, LENGTH, WARM


def verdict(train, test):
    selected, checks = decide(train["methods"])
    if (
        selected != train["selected"]
        or FROZEN != selected
        or train["train"] != list(TRAIN)
    ):
        raise ValueError("training lock mismatch")
    if test["reference_offsets"] != [0, 1009, 2027]:
        raise ValueError("references")
    passed = checks[selected]["pass_training"]
    tests = {}
    for group, size in (("local", 10), ("shared", 8)):
        v = test[group]
        if len(set(v["clips"])) != size or v["frames"] != size * (LENGTH - WARM):
            raise ValueError("incomplete exam")
        for key, ref in LIMITS.items():
            if group == "shared" and key.startswith("trail"):
                continue
            score = v["methods"]["candidate"][key]
            limit = v["methods"][ref][key]
            tests[group + "." + key] = dict(
                score=score,
                ref=ref,
                limit=limit,
                delta=score - limit,
                ok=score <= limit,
            )
    success = all(t["ok"] for t in tests.values())
    return dict(
        selected=selected,
        training_pass=passed,
        exam=tests,
        exam_pass=success,
        accept=passed and success,
    )


def audit(root, test):
    checks = {}
    for name in (
        test["shared"]["clips"]
        + test["local"]["clips"]
        + ["paired_" + str(k) for k in PAIRED]
    ):
        with np.load(root / (name + ".npz"), allow_pickle=False) as z:
            if (
                str(z["variant"]) != FROZEN
                or int(z["slot_checks"]) != 2 * LENGTH
                or z["counts"].tolist() != [5, 6]
            ):
                raise ValueError("wrong variant or count")
            checks[name] = dict(
                calls=z["counts"].tolist(),
                slots=int(z["slot_checks"]),
                max_abs_A_B_screen=z["drift"].tolist(),
            )
    worst = np.max([v["max_abs_A_B_screen"] for v in checks.values()], axis=0)
    return dict(
        clips=checks,
        inputs_checked=sum(sum(v["calls"]) for v in checks.values()),
        slots_checked=sum(v["slots"] for v in checks.values()),
        max_abs_A_B_screen=worst.tolist(),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("candidate", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    train = json.loads(Path(__file__).with_name("color_training.json").read_text())
    test = json.loads((a.out / "color_summary.json").read_text())
    result = verdict(train, test)
    result["audit"] = audit(a.candidate, test)
    if any(result["audit"]["max_abs_A_B_screen"]):
        result["accept"] = False
    (a.out / "color_verdict.json").write_text(
        json.dumps(result, indent=1, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
