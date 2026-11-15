"""Build the full 1.5.9.1 Windows package on the released 1.5.9 installer."""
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
             version="1.5.9.1", base_version="1.5.9",
             base_hash="bbb7fbd93090d6dde7346bb86e598715fdb6cd10ce241445c1dc336f8395af88",
             notes=HERE / "OKU.md", validation="packaging/v1591/test_install.py",
             evidence=(HERE / "OLCUM.md",))


if __name__ == "__main__":
    main()
