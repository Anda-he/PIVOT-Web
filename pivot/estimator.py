"""Reference-only PIVOT calibration and scoring (paper Eq. 1–9, Appendix A.4)."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp


_EPS = np.finfo(np.float64).eps
_TINY = np.finfo(np.float64).tiny
_XTOL = np.nextafter(0.0, 1.0)
_MIN_PHI = 2.0 * np.log(2.0) - 1.0


@dataclass
class ReferenceFit:
    features: np.ndarray
    phases: np.ndarray
    source_indices: np.ndarray
    tau: float
    scale: float | None
    offset: float | None
    status: str
    phase_mae: float | None
    reason: str = ""


@dataclass
class Score:
    phase: np.ndarray | float
    log_strength: np.ndarray | float
    progress: np.ndarray | float


def unit_features(features):
    """Normalize the rows of a feature matrix in float64."""
    features = np.asarray(features, dtype=np.float64)
    if features.ndim != 2 or not all(features.shape):
        raise ValueError("features must be a nonempty matrix (observations, dimension)")
    norms = np.linalg.norm(features, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms)) or np.any(norms < 1e-12):
        raise ValueError("nonfinite or near-zero feature norm")
    return features / norms


def sample_uniform_indices(length, count=24):
    """Uniform frame positions, including both endpoints; repeated indices are kept."""
    if length < 2 or count < 2:
        raise ValueError("reference needs two endpoints")
    return np.rint(np.linspace(0, length - 1, count)).astype(np.int64)


def sample_stride_indices(length, stride=5):
    """Every stride-th observation, retaining the actual final observation."""
    if length < 2 or stride < 1:
        raise ValueError("invalid length or stride")
    indices = np.arange(0, length, stride)
    if indices[-1] != length - 1:
        indices = np.append(indices, length - 1)
    return indices


def reference_distances(features):
    """Full pairwise squared distances from a Gram matrix."""
    gram = features @ features.T
    norms_sq = gram.diagonal()
    return np.maximum(norms_sq[:, None] + norms_sq[None, :] - 2 * gram, 0.0)


def anchor_mask(distances, source_indices):
    """True for eligible anchors: exclude duplicates and their sampled neighbors."""
    excluded = ((distances <= 1e-12)
                | (source_indices[:, None] == source_indices[None, :]))
    np.fill_diagonal(excluded, True)
    mask = excluded.copy()
    mask[:, 1:] |= excluded[:, :-1]
    mask[:, :-1] |= excluded[:, 1:]
    return ~mask


def bandwidth_grid(distances):
    adjacent = distances.diagonal(offset=1)
    adjacent = adjacent[adjacent > 128 * _EPS * distances.max()]
    center = float(np.median(adjacent)) if adjacent.size else 0.01
    return center * 2.0 ** np.arange(-3, 4)


def matching(distances, tau, valid=None):
    """Return normalized match weights and log mean raw matching strength."""
    log_k = -distances / (2.0 * tau)
    if valid is None:
        count = distances.shape[-1]
    else:
        log_k = np.where(valid, log_k, -np.inf)
        count = valid.sum(axis=-1)
    normalizer = logsumexp(log_k, axis=-1)
    q = np.exp(log_k - normalizer[..., None])
    return q, normalizer - np.log(count)


def choose_bandwidth(distances, phases, valid):
    """Choose the largest bandwidth within 1e-14 of best held-out phase MAE."""
    grid = bandwidth_grid(distances)
    centers = valid.any(axis=1)
    if not np.any(centers):
        return float(grid[3]), None
    losses = []
    for tau in grid:
        q, _ = matching(distances[centers], tau, valid[centers])
        losses.append(np.mean(np.abs(q @ phases - phases[centers])))
    best = np.flatnonzero(np.asarray(losses) <= min(losses) + 1e-14)[-1]
    return float(grid[best]), float(losses[best])


def weighted_median(values, weights):
    """Midpoint of the weighted-median interval."""
    order = np.argsort(values)
    values, weights = values[order], weights[order]
    cumulative = np.cumsum(weights)
    half = cumulative[-1] / 2
    i = int(np.searchsorted(cumulative, half))
    tol = 4 * _EPS * cumulative[-1]
    # A median interval occurs when exactly half of the mass lies on either side.
    if i > 0 and abs(cumulative[i - 1] - half) <= tol:
        return float((values[i - 1] + values[i]) / 2)
    if i + 1 < len(values) and abs(cumulative[i] - half) <= tol:
        return float((values[i] + values[i + 1]) / 2)
    return float(values[i])


def _root(func, lo, hi):
    if lo == hi:
        return float(lo)
    return float(brentq(func, lo, hi, xtol=_XTOL, rtol=4 * _EPS, maxiter=256))


def _phi(v):
    x = np.abs(v)
    return x + 2 * np.logaddexp(0.0, -x) - 1


def _boundary_derivative(delta, c, w, d0):
    """Minimize the right directional derivative over offset slope eta (Eq. S2)."""
    r0 = delta + d0
    zero = r0 == 0
    wz, cz = w[zero], c[zero]
    wn, cn, sn = w[~zero], c[~zero], np.sign(r0[~zero])
    constant = float(wn @ (sn * cn - 1))
    slope = float(wn @ sn)
    mass = wz.sum()
    if not np.any(zero):
        return constant
    # If the derivative never crosses zero, minimize at the infinite endpoint;
    # there the linear eta terms cancel by the median condition.
    if slope >= mass:
        return constant + float(wz @ (-cz - 1))
    if slope <= -mass:
        return constant + float(wz @ (cz - 1))

    def deriv(eta):
        return slope + float(wz @ np.tanh((cz + eta) / 2))

    lo, hi = -float(cz.max()) - 1.0, -float(cz.min()) + 1.0
    while deriv(lo) > 0:
        lo -= max(1.0, hi - lo)
    while deriv(hi) < 0:
        hi += max(1.0, hi - lo)
    eta = _root(deriv, lo, hi)
    return constant + slope * eta + float(wz @ _phi(cz + eta))


def _loss_gradient(delta, c, w, s, d):
    """Stable Eq. S1 loss and derivatives at positive scale."""
    residual = d - (-delta - s * c)
    with np.errstate(over="ignore"):
        v = residual / s
    x = np.abs(v)
    t = np.tanh(v / 2)
    log_term = 2 * np.logaddexp(0.0, -x) - 1
    loss = float(w @ (np.abs(residual) + s * log_term))
    # phi(v) - v*phi'(v) = log_term + 2*|v|/(1+exp(|v|)).
    # Avoid cancellation in the scale derivative for large |v|.
    correction = np.zeros_like(x)
    finite = np.isfinite(x)
    exp_term = np.exp(-x[finite])
    correction[finite] = 2 * (x[finite] * exp_term) / (1 + exp_term)
    ds = float(w @ (log_term + correction + c * t))
    dd = float(w @ t)
    return loss, ds, dd


def calibrate_scale(delta, c, weights):
    """Fit scale and offset using weighted logistic CRPS. Returns (s, d).

    Each element corresponds to an eligible center/anchor pair; weights are
    q_ij / number of eligible centers. Raises ArithmeticError on unresolved fit.
    """
    positive = weights > 0
    delta = delta[positive]
    c = c[positive]
    w = weights[positive]
    w = w / w.sum()
    d0 = -weighted_median(delta, w)
    loss0 = float(w @ np.abs(delta + d0))
    raw_loss = float(w @ np.abs(delta))
    if loss0 == 0 or _boundary_derivative(delta, c, w, d0) >= 0:
        return 0.0, d0

    # Translate the offset origin to the median fit. This retains precision
    # when the optimum lies almost exactly on a nonzero boundary offset.
    delta = delta + d0
    upper = loss0 / _MIN_PHI
    # Offsets of an optimal pair of parameters must lie in this global bracket.
    offset_at_zero = -delta
    offset_at_upper = -delta - upper * c
    d_lo = min(float(offset_at_zero.min()), float(offset_at_upper.min()))
    d_hi = max(float(offset_at_zero.max()), float(offset_at_upper.max()))

    def profile(s):
        offsets = -delta - s * c
        lo, hi = float(offsets.min()), float(offsets.max())
        # Written in terms of offsets to make endpoint signs exact.
        def derivative(d):
            with np.errstate(over="ignore"):
                return float(w @ np.tanh((d - offsets) / (2 * s)))
        d = _root(derivative, lo, hi)
        loss, ds, dd = _loss_gradient(delta, c, w, s, d)
        return d, loss, ds, dd

    _, _, g_upper, _ = profile(upper)
    if not np.isfinite(g_upper) or g_upper < 0:
        raise ArithmeticError("scale derivative did not bracket an optimum")
    lo, hi = 0.0, upper
    for _ in range(180):
        if hi - lo <= 1e-12 * hi:
            break
        mid = lo + (hi - lo) / 2
        if mid <= 0 or mid == hi or mid == lo:
            break
        _, _, ds, _ = profile(mid)
        if ds < 0:
            lo = mid
        else:
            hi = mid
    if hi - lo > 1e-12 * hi:
        raise ArithmeticError("scale bracket did not converge")
    s = lo + (hi - lo) / 2
    if s <= 0:
        raise ArithmeticError("scale bracket collapsed at zero")
    d, loss, ds, dd = profile(s)
    tolerance = 1e-9 * max(loss0, raw_loss, _TINY)
    gap = (abs(ds) * upper
           + abs(dd) * max(d - d_lo, d_hi - d))
    if not np.all(np.isfinite([s, d, loss, gap])) or gap > tolerance or loss - loss0 > tolerance:
        raise ArithmeticError("calibration failed objective-gap or boundary-loss test")
    return s, d+d0


def fit_reference(features, source_indices=None):
    """Fit PIVOT using one successful reference in chronological order.

    source_indices are original frame/control positions (not sampled ranks).
    An omitted array means the features correspond to consecutive observations.
    Invalid input raises ValueError; unidentified/unresolved fits have no scale.
    """
    features = unit_features(features)
    n = len(features)
    if source_indices is None:
        source_indices = np.arange(n)
    source_indices = np.asarray(source_indices, dtype=np.float64)
    if (source_indices.shape != (n,) or n < 2
            or not np.all(np.isfinite(source_indices))
            or np.any(np.diff(source_indices) < 0)
            or source_indices[-1] <= source_indices[0]):
        raise ValueError("source_indices must be chronological with distinct endpoints")
    phases = (source_indices - source_indices[0]) / (
        source_indices[-1] - source_indices[0])
    distances = reference_distances(features)
    valid = anchor_mask(distances, source_indices)
    tau, phase_mae = choose_bandwidth(distances, phases, valid)
    if phase_mae is None:
        return ReferenceFit(features, phases, source_indices, tau, None, None,
                            "unidentified", None, "no eligible held-out anchors")
    centers = valid.any(axis=1)
    q, strength = matching(distances[centers], tau, valid[centers])
    i, j = np.nonzero(valid[centers])
    delta = phases[j] - phases[centers][i]
    try:
        scale, offset = calibrate_scale(delta, strength[i], q[i, j] / centers.sum())
    except (ArithmeticError, RuntimeError, ValueError) as exc:
        return ReferenceFit(features, phases, source_indices, tau, None, None,
                            "unresolved", phase_mae, str(exc))
    return ReferenceFit(features, phases, source_indices, tau, scale, offset,
                        "ok", phase_mae)


def kernel_logits(fit, queries):
    """Gaussian log matches against the full reference bank."""
    if fit.status != "ok":
        raise ValueError(f"cannot score a {fit.status} reference fit: {fit.reason}")
    queries = np.asarray(queries)
    single = queries.ndim == 1
    if single:
        queries = queries[None, :]
    queries = unit_features(queries)
    if queries.shape[1] != fit.features.shape[1]:
        raise ValueError("query and reference feature dimensions differ")
    distances = np.maximum(
        (queries ** 2).sum(axis=1)[:, None]
        + (fit.features ** 2).sum(axis=1)[None, :]
        - 2 * (queries @ fit.features.T), 0.0)
    logits = -distances / (2 * fit.tau)
    return logits[0] if single else logits


def score_features(fit, queries):
    """Score query vectors with Eq. (9), without clipping or the common offset."""
    logits = kernel_logits(fit, queries)
    single = logits.ndim == 1
    if single:
        logits = logits[None, :]
    normalizer = logsumexp(logits, axis=-1)
    q = np.exp(logits - normalizer[:, None])
    strength = normalizer - np.log(len(fit.features))
    phase = q @ fit.phases
    progress = phase + fit.scale * strength if fit.scale else phase.copy()
    if single:
        return Score(float(phase[0]), float(strength[0]), float(progress[0]))
    return Score(phase, strength, progress)
