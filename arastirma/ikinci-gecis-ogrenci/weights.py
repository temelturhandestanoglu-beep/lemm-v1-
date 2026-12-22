"""Read the packed 2.1.17 NR model supplied locally by the operator."""

from pathlib import Path
from struct import unpack_from
from hashlib import sha256

SHA = "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33"


SILVER_SHA = "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"


class Weights:
    sha = SHA
    filename = "dlssnr-small.bin"

    def __init__(self, path="dlssnr-small.bin"):
        data = Path(path).read_bytes()
        if sha256(data).hexdigest() != self.sha or data[:8] != b"NRMODEL1":
            raise ValueError(f"Expected 2.1.17 {self.filename}, SHA256 {self.sha}")
        self.parts = {}
        pos = 16
        for _ in range(unpack_from("<I", data, 8)[0]):
            (n,) = unpack_from("<I", data, pos)
            pos += 4
            key = data[pos : pos + n].decode()
            pos += n
            off, size = unpack_from("<QQ", data, pos)
            self.parts[key] = data[off : off + size]
            pos += 16

    def __call__(self, name):
        return self.parts[name]


class SilverWeights(Weights):
    sha = SILVER_SHA
    filename = "dlssnr.bin"

    def __init__(self, path="dlssnr.bin"):
        super().__init__(path)
        if len(self.parts) != 599:
            raise ValueError("Unexpected Silver record count")


if __name__ == "__main__":
    for name, buf in Weights().parts.items():
        print(name, len(buf))
