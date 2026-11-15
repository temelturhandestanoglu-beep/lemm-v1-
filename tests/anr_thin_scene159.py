"""Analytic moving thin objects for anr_atlas_replay159.py --scene thin."""
import struct
import numpy as np

WIDTH, HEIGHT = 1920, 1080
Y, X = np.ogrid[:HEIGHT, :WIDTH]


def render(phase):
    start = 720 + round(24 * phase)
    block = (X >= start) & (X < start + 220) & (Y >= 380) & (Y < 700)
    line = (X >= start + 375) & (X < start + 378) & (Y >= 370) & (Y < 720)
    wire = (X == start + 445) & (Y >= 370) & (Y < 720)
    background = 35 + ((X // 11 + Y // 13) % 2) * 27
    texture = 174 + (((X - start) // 7 + Y // 7) % 2) * 37
    color = np.where(block, texture, np.where(line | wire, 235, background))
    return color, block | line | wire, line, wire


def inputs(kit, output):
    output.mkdir()
    for name in ("frame.bin", "frame0.bin"):
        data = bytearray((kit / "inputs/timing-1080p" / name).read_bytes())
        if len(data) != 204 or struct.unpack_from("<4I", data, 36) != (WIDTH, HEIGHT, WIDTH, HEIGHT):
            raise ValueError("Unexpected B16 fixture metadata")
        data[76:140] = data[140:204] = np.eye(4, dtype="<f4").tobytes()
        (output / name).write_bytes(data)
    for index in (0, 1):
        color, obj, _, _ = render(index)
        channel = np.rint(color * (1023.0 / 255)).astype("<u4")
        packed = channel | (channel << 10) | (channel << 20) | np.uint32(3 << 30)
        for name in ("color", "backbuffer"):
            packed.tofile(output / f"{name}{index}.bin")
        np.where(obj, 0.94, 0.99).astype("<f4").tofile(output / f"depth{index}.bin")
        velocity = np.zeros((HEIGHT, WIDTH, 2), dtype="<f2")
        velocity[:, :, 0][obj] = -24.0 / WIDTH
        velocity.tofile(output / ("motion0.bin" if index == 0 else "motion10.bin"))


def score(words, phase):
    truth, active, line, wire = render(phase)
    _, old, old_line, _ = render(0)
    _, _, next_line, _ = render(1)
    error = np.zeros((HEIGHT, WIDTH))
    for shift in (0, 10, 20):
        actual = ((words >> shift) & 1023) * (255.0 / 1023)
        error += np.abs(actual - truth) / 3
    region = (X >= 680) & (X < 1250) & (Y >= 370) & (Y < 720)
    masks = {"endpoint_ghost_3px": (old_line | next_line) & ~line,
             "thin_3px": line, "thin_1px": wire, "revealed": old & ~active, "moving_area": region}
    return {key: float(error[mask].mean()) for key, mask in masks.items()}
