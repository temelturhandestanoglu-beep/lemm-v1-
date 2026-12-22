"""Paired SDR clip metrics, in 0–255 codes unless the name says fraction.

Input clips must be aligned float32 (T,H,W,RGB) with values in [0,1].
Masks select pixels, not individual channels. No gamma conversion, resampling,
quantization or automatic clipping is performed.
"""

import numpy as np


def _codes(x, shape=None):
    a = np.asarray(x)
    if a.ndim != 4 or min(a.shape) == 0 or a.shape[-1] != 3:
        raise ValueError("expected nonempty T,H,W,3 clip")
    if shape is not None and a.shape != shape:
        raise ValueError("clip shapes differ")
    if a.dtype != np.float32 or not (a.min() >= 0 and a.max() <= 1):
        raise ValueError("expected finite float32 SDR values in [0,1]")
    # Scale separately before subtraction so 8-bit samples n/255 recover n.
    return a * np.float32(255)


def _mask(mask, shape):
    a = np.asarray(mask)
    if a.dtype != np.bool_ or a.shape != shape or not a.any():
        raise ValueError("expected a nonempty boolean T,H,W pixel selection")
    return a


def _mean(a):
    return float(np.mean(a, dtype=np.float64))


def quality(pred, target, mask=None):
    """Compare a candidate to its reference. Positive bias means brighter.

    Percentiles pool absolute channel errors, not RGB maxima. Spatial differences
    pool every horizontal/vertical neighbor pair with equal weight (0 for 1x1).
    Temporal error measures changes in the residual at the same screen pixel.
    It includes moving edges and is not an isolated flicker or ghosting score.
    Only revealed_mae is restricted to the optional mask.
    """
    err = _codes(pred)
    err -= _codes(target, err.shape)
    absolute = np.abs(err)
    p95, p99 = np.percentile(absolute, (95, 99))
    total, count = 0.0, 0
    for axis in (1, 2):
        diff = np.abs(np.diff(err, axis=axis))
        total += float(np.sum(diff, dtype=np.float64))
        count += diff.size
        del diff
    result = {
        "mae": _mean(absolute),
        "rmse": _mean(err * err) ** 0.5,
        "p95": float(p95),
        "p99": float(p99),
        "grad_mae": total / count if count else 0.0,
        "temporal_mae": _mean(np.abs(np.diff(err, axis=0))) if len(err) > 1 else None,
    }
    for i, channel in enumerate("rgb"):
        result["mae_" + channel] = _mean(absolute[..., i])
        result["bias_" + channel] = _mean(err[..., i])
    if mask is not None:
        result["revealed_mae"] = _mean(absolute[_mask(mask, err.shape[:-1])])
    return result


def excess(trial_a, trial_b, target_a, target_b, mask):
    """Measure the difference in response to two distinct histories.

    Use the same mask for all candidates, over aligned frames with matching
    current inputs. This measures disagreement in either direction, not proof of
    perceptibility. The fraction counts a pixel once if any channel exceeds 2.
    """
    trial = _codes(trial_a)
    selection = _mask(mask, trial.shape[:-1])
    trial -= _codes(trial_b, trial.shape)
    reference = _codes(target_a, trial.shape)
    reference -= _codes(target_b, trial.shape)
    trial -= reference
    error = np.abs(trial[selection])
    return {
        "excess_mae": _mean(error),
        "excess_fraction_gt2": _mean(np.max(error, axis=-1) > 2),
    }
