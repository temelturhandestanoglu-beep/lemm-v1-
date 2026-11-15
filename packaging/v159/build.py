"""Build the full 1.5.9 Windows package on the released 1.5.8 installer."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v158"))
from build import assemble


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base-zip", "addon", "core", "tests", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    assemble(args.base_zip, args.addon, args.core, args.tests, args.out,
             version="1.5.9", base_version="1.5.8",
             base_hash="8b37eb8345e4a8cfcafcbdc23e09c2edcf004a43f6eff37ae70418aea4aa8d8c",
             notes=HERE / "OKU.md", validation="packaging/v159/test_install.py",
             evidence=(HERE / "OLCUM.md", HERE / "anr-b16-1080p.json"))


if __name__ == "__main__":
    main()
