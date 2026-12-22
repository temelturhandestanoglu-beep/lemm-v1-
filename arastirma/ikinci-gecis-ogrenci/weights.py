"""Read the packed 2.1.17 Small FP8 model supplied locally by the operator."""

from pathlib import Path
from struct import unpack_from
from hashlib import sha256

SHA = "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33"


class Weights:
    def __init__(self, path="dlssnr-small.bin"):
        data = Path(path).read_bytes()
        if sha256(data).hexdigest() != SHA or data[:8] != b"NRMODEL1":
            raise ValueError("Expected 2.1.17 dlssnr-small.bin, SHA256 " + SHA)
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


if __name__ == "__main__":
    for name, buf in Weights().parts.items():
        print(name, len(buf))
