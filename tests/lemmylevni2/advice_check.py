"""Run the advisor checks from a committed checkout. No downloads, packaging or GPU required."""
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]


def run(*args):
    print('+', *(str(a) for a in args), flush=True)
    subprocess.run(args, cwd=root, check=True)


run('git','rev-parse','HEAD')
with tempfile.TemporaryDirectory() as work:
    for name in ('game_advisor', 'advice_routes', 'advice_comparison', 'advice_profile', 'advice_games'):
        exe = Path(work) / name
        run('g++', '-std=c++20', '-IOptiScaler', '-Wall', '-Wextra', '-Werror', '-no-pie',
            '-fsanitize=address,undefined', '-fno-sanitize-recover=all', here/(name+'.cpp'), '-o', exe)
        run(exe)
for name in ('advice_live', 'benchmark222', 'audit_sequence', 'status222', 'inventory_status222', 'advice_review'):
    run(sys.executable, '-IB', here/(name+'.py'))
run(sys.executable, '-IB', here/'timing_review217.py', '--restore-tree')
