"""Optional CPU-only inference adapter. Call install() before constructing a teacher."""

from pathlib import Path
from ctypes import CDLL, c_void_p, c_int64, c_int
import torch

_apply = CDLL(str(Path(__file__).with_name("fast.so"))).apply
_apply.argtypes = [c_void_p, c_void_p, c_int64, c_int, c_int]
_apply.restype = None


def run(x, mode):
    if (
        x.device.type != "cpu"
        or x.dtype != torch.float32
        or x.requires_grad
        or x.is_neg()
    ):
        raise ValueError("CPU float32 inference only")
    y = torch.empty_like(x)
    if y.stride() != x.stride():
        if mode == 2:
            raise ValueError("expected dense logits")
        # Match PyTorch preserved format even for QKV channel slices.
        y.copy_(x)
        x = y
    _apply(x.data_ptr(), y.data_ptr(), x.numel(), mode, torch.get_num_threads())
    return y


def q(x):
    return run(x, 0)


def half_q(x):
    return run(x.float(), 1)


def exp(x):
    return run(x, 2)


def activation_q(x):
    return run(x, 3)


def install():
    import outer, middle

    outer._round8 = q
    outer._swin_exp = exp
    middle._q = half_q
