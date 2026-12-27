"""Ton deneyi, aynı süreçteki diğer Odak testlerinin modül seçimini korur."""
from pathlib import Path
import unittest
import subprocess
import sys


class ImportIsolation(unittest.TestCase):
    def test_local_model(self):
        subprocess.run([sys.executable, '-B', '-c', """
from pathlib import Path
import sys
prior = tuple(sys.path)
import fastpair
import model
assert Path(model.__file__).resolve() == Path('model.py').resolve(), model.__file__
assert (Path.cwd().parent / 'koruma').as_posix() not in set(sys.path).difference(prior)
"""], cwd=Path(__file__).resolve().parent, check=True)


if __name__ == '__main__':
    unittest.main()
