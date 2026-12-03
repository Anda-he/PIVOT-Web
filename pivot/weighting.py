"""Offline PIVOT reward-weighted imitation (Appendix F, Eqs. S5–S9).

Fit a reference once per task. Compute weights jointly for that task's
recorded rollouts, then attach the resulting scalar to each ten-control
action chunk. No reward-model or policy training is performed here.
"""

import numpy as np


SCORE_STRIDE = 5
BLOCK_LENGTH = 30
CHUNK_LENGTH = 10
EPS_V = 1e-12
BETA_R, BETA_Q = 8.0, 2.0
ROLLOUT_MEDIAN, STAGE_MEDIAN = 7, 3
N_STAGES, POSITIVE_NODES, BACKGROUND_NODES = 4, 3, 6
FUTURE_OFFSETS = (10, 20, 25)
STAGE_THRESHOLD, MIN_GAIN, STAGE_GAIN = 0.5, 0.02, 8.0
EPS_A = 1e-6
FUTURE_SHARE, WEIGHT_FLOOR = 0.5, 0.05


def _finite_array(x, ndim):
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != ndim or not a.size or not np.all(np.isfinite(a)):
        raise ValueError(f"expected a nonempty finite {ndim}-dimensional array")
    return a


def _check_grid(values):
    # Full ten-control chunks on a five-control grid including both endpoints.
    n_controls = (len(values) - 1) * SCORE_STRIDE
    if n_controls < CHUNK_LENGTH or n_controls % CHUNK_LENGTH:
        raise ValueError("rollout must include both endpoints on a five-control "
                         "grid and comprise full ten-control chunks")
    return n_controls


def trailing_median(values, width):
    """Causal median, using all available past observations near the start."""
    x = _finite_array(values, 1)
    if width < 1 or int(width) != width:
        raise ValueError("width must be a positive integer")
    width = int(width)
    return np.array([np.median(x[max(0, i - width + 1):i + 1])
                     for i in range(x.size)])


def weighted_midrank(values, weights):
    """Control-weighted midranks on [0, 1], including exact score ties."""
    x, w = _finite_array(values, 1), _finite_array(weights, 1)
    if x.shape != w.shape or np.any(w <= 0):
        raise ValueError("weights must be positive and match values")
    order = np.argsort(x, kind="stable")
    out = np.empty_like(x)
    total = w.sum()
    cumulative = 0.0
    start = 0
    while start < x.size:
        end = start + 1
        while end < x.size and x[order[end]] == x[order[start]]:
            end += 1
        tied = order[start:end]
        mass = w[tied].sum()
        out[tied] = (cumulative + 0.5 * mass) / total
        cumulative += mass
        start = end
    return out


def _local_blocks(progress):
    """Return r_b, Q_e, durations and chunk-to-block indices."""
    p = _finite_array(progress, 1)
    n_controls = _check_grid(p)
    gains, durations = [], []
    for start in range(0, n_controls, BLOCK_LENGTH):
        end = min(start + BLOCK_LENGTH, n_controls)
        segment = p[start // SCORE_STRIDE:end // SCORE_STRIDE + 1]
        delta = max(segment[-1] - segment[0], 0.0)
        variation = np.abs(np.diff(segment)).sum()
        gains.append(SCORE_STRIDE / (end - start) * delta**2 /
                     max(variation, EPS_V))
        durations.append(end - start)
    quality = float(trailing_median(p, ROLLOUT_MEDIAN).max() - p[0])
    chunk_blocks = np.arange(0, n_controls, CHUNK_LENGTH) // BLOCK_LENGTH
    return np.array(gains), quality, np.array(durations), chunk_blocks


def _local_weights(normalized_rollouts):
    """Task-wide ranks and duration-weighted normalization of equation S7."""
    blocks = [_local_blocks(p) for p in normalized_rollouts]
    r = np.concatenate([b[0] for b in blocks])
    q = np.concatenate([np.full(len(b[0]), b[1]) for b in blocks])
    duration = np.concatenate([b[2] for b in blocks])
    rank_r = weighted_midrank(r, duration)
    rank_q = weighted_midrank(q, duration)
    v = np.exp(BETA_R * (rank_r - 1) + BETA_Q * (rank_q - 1))
    local = WEIGHT_FLOOR + (1 - WEIGHT_FLOOR) * v / np.average(v, weights=duration)
    result, cursor = [], 0
    for rewards, _, _, chunk_blocks in blocks:
        result.append(local[cursor:cursor + len(rewards)][chunk_blocks])
        cursor += len(rewards)
    return result


def _log_mean_kernel(logits, indices):
    return np.logaddexp.reduce(logits[:, indices], axis=1) - np.log(len(indices))


def _contrast(logits, positive, background):
    return _log_mean_kernel(logits, positive) - _log_mean_kernel(logits, background)


def _stages(reference_log_kernels, usable_reference_nodes):
    n = reference_log_kernels.shape[0]
    usable = n if usable_reference_nodes is None else usable_reference_nodes
    if int(usable) != usable or not POSITIVE_NODES + 1 <= usable <= n:
        raise ValueError("usable_reference_nodes must be between four and the "
                         "number of reference nodes")
    usable = int(usable)
    stages = []
    for j in range(1, N_STAGES + 1):
        stop = max(POSITIVE_NODES + 1, j * usable // N_STAGES)
        start = max(1, stop - POSITIVE_NODES)
        positive = np.arange(start, stop)
        background = np.arange(max(0, start - BACKGROUND_NODES), start)
        ref = _contrast(reference_log_kernels, positive, background)
        lo, hi = ref[background].mean(), ref[positive].mean()
        if hi <= lo + 1e-8:
            raise ValueError(f"stage {j} lacks an identifiable positive contrast")
        stages.append((positive, background, lo, hi))
    return stages


def _future_allocation(logits, stages):
    n_controls = _check_grid(logits)
    n_chunks = n_controls // CHUNK_LENGTH
    times = np.arange(n_controls // SCORE_STRIDE)  # exclude terminal boundary
    credits = []
    for positive, background, lo, hi in stages:
        u = trailing_median(
            (_contrast(logits, positive, background) - lo) / (hi - lo),
            STAGE_MEDIAN
        )
        credit = np.zeros(len(times), dtype=np.float64)
        for h in FUTURE_OFFSETS:
            future = u[np.minimum(times + h // SCORE_STRIDE, len(u) - 1)]
            delta = future - u[times]
            good = (future >= STAGE_THRESHOLD) & (delta >= MIN_GAIN)
            # At eligible points the sigmoid argument is nonnegative.
            value = np.zeros_like(credit)
            value[good] = delta[good] / (
                1 + np.exp(-STAGE_GAIN * (future[good] - STAGE_THRESHOLD))
            )
            credit = np.maximum(credit, value)
        credits.append(credit.reshape(n_chunks, CHUNK_LENGTH // SCORE_STRIDE).mean(axis=1))
    credits = np.stack(credits, axis=1)  # chunks x stages
    mass = credits.sum(axis=0)
    active = mass > EPS_A
    if not np.any(active):
        return np.zeros(n_chunks)
    return (credits[:, active] / mass[active]).mean(axis=1)


def weights_from_scores(normalized_rollouts, reference_log_kernels,
                       rollout_log_kernels, *, usable_reference_nodes=None):
    """Compute per-chunk weights from already computed progress and matches.

    Inputs refer to ONE task and ONE fitted reference:
      normalized_rollouts: list of (T_e,) progress vectors on the stride-five
        grid, affinely reference-normalized, including the final observation;
      reference_log_kernels: (n, n) log k_j(z_i), using the calibrated bandwidth;
      rollout_log_kernels: list of (T_e, n) log k_j(z_t) matrices;
      usable_reference_nodes: optional count of initial reference nodes used
        for constructing future stages only, not for progress normalization.

    Returns a list of one-dimensional weight arrays, aligned to each
    rollout's nonoverlapping ten-control action chunks. All controls in a
    chunk share its positive, uncapped weight. The duration-weighted mean is
    one across the task. Future-stage credit preserves each rollout mean.
    """
    progress = [_finite_array(p, 1) for p in normalized_rollouts]
    ref = _finite_array(reference_log_kernels, 2)
    queries = [_finite_array(k, 2) for k in rollout_log_kernels]
    if not progress or len(progress) != len(queries):
        raise ValueError("expected a nonempty aligned set of rollouts")
    n = ref.shape[0]
    if ref.shape != (n, n):
        raise ValueError("reference_log_kernels must be square")
    for p, q in zip(progress, queries):
        _check_grid(p)
        if q.shape != (len(p), n):
            raise ValueError("rollout_log_kernels must match progress and reference")

    stages = _stages(ref, usable_reference_nodes)
    locals_ = _local_weights(progress)
    result = []
    for local, query in zip(locals_, queries):
        allocation = _future_allocation(query, stages)
        a_mean = allocation.mean()
        if a_mean == 0:
            result.append(local)
        else:
            future = WEIGHT_FLOOR + (local.mean() - WEIGHT_FLOOR) * allocation / a_mean
            result.append((1 - FUTURE_SHARE) * local + FUTURE_SHARE * future)
    return result


def compute_bc_weights(fit, rollout_features, *, usable_reference_nodes=None):
    """Apply Appendix F to features with a fitted PIVOT reference.

    Each feature matrix contains one observation every five controls,
    beginning at control zero and ending at the actual rollout endpoint.
    All rollouts must be from the same task. References and queries must
    use the same frozen encoder and observation convention.
    """
    from .estimator import kernel_logits, score_features

    reference_progress = score_features(fit, fit.features).progress
    start, end = reference_progress[0], reference_progress[-1]
    if end <= start + 1e-8:
        raise ValueError("reference endpoint must score above its start")
    rollouts = list(rollout_features)
    p = [(score_features(fit, x).progress - start) / (end - start) for x in rollouts]
    return weights_from_scores(
        p, kernel_logits(fit, fit.features),
        [kernel_logits(fit, x) for x in rollouts],
        usable_reference_nodes=usable_reference_nodes
    )


def topreward_weights(raw_scores):
    """Appendix F baseline mapping, on raw TOPReward score increments.

    Caller supplies native causal-prefix scores on the same five-control
    grid. No progress or weight normalization is applied.
    """
    scores = _finite_array(raw_scores, 1)
    n_controls = _check_grid(scores)
    weights = []
    for start in range(0, n_controls, BLOCK_LENGTH):
        end = min(start + BLOCK_LENGTH, n_controls)
        delta = scores[end // SCORE_STRIDE] - scores[start // SCORE_STRIDE]
        w = np.exp(min(0.2 * delta, np.log(2.0)))
        weights.extend([w] * ((end - start) // CHUNK_LENGTH))
    return np.array(weights)


def weighted_flow_matching_loss(prediction, target, weights):
    """Mean weighted per-chunk MSE, for NumPy or differentiable PyTorch.

    prediction and target have shape (batch, controls, action_dimensions).
    The native flow-matching target is Gaussian noise minus normalized
    action. One scalar weight applies across all controls/dimensions of
    each chunk. Average over controls and dimensions first, then average
    w_i * loss_i over the batch (do not divide by sum of weights).
    """
    if type(prediction).__module__.split(".")[0] == "torch":
        import torch

        target = torch.as_tensor(target, dtype=prediction.dtype, device=prediction.device)
        w = torch.as_tensor(weights, dtype=prediction.dtype, device=prediction.device)
        if (prediction.ndim != 3 or target.shape != prediction.shape or
                w.shape != (prediction.shape[0],)):
            raise ValueError("expected (batch, controls, dims) and (batch,) weights")
        if not bool(torch.all(torch.isfinite(w) & (w > 0))):
            raise ValueError("weights must be finite and positive")
        return (w * (prediction - target).square().mean(dim=(1, 2))).mean()
    prediction = np.asarray(prediction)
    target = np.asarray(target)
    w = _finite_array(weights, 1)
    if (prediction.ndim != 3 or target.shape != prediction.shape or
            w.shape != (prediction.shape[0],)):
        raise ValueError("expected (batch, controls, dims) and (batch,) weights")
    if np.any(w <= 0):
        raise ValueError("weights must be positive")
    return np.mean(w * np.mean(np.square(prediction - target), axis=(1, 2)))
