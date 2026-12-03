"""Progress-evaluation metrics with the averaging units of the paper."""

import numpy as np


def _scores(values):
    x = np.asarray(values, dtype=np.float64)
    if x.ndim != 1 or x.size == 0 or not np.all(np.isfinite(x)):
        raise ValueError("expected a nonempty finite vector of scores")
    return x


def _average_ranks(x):
    order = np.argsort(x, kind="stable")
    sorted_x = x[order]
    ranks = np.empty(x.size)
    start = 0
    while start < x.size:
        end = start + 1
        while end < x.size and sorted_x[end] == sorted_x[start]:
            end += 1
        # Zero-based average ranks; Pearson correlation is shift-invariant.
        ranks[order[start:end]] = (start + end - 1) / 2
        start = end
    return ranks


def voc0(scores):
    """Spearman correlation with chronological order; constant scores -> 0."""
    x = _scores(scores)
    if np.all(x == x[0]):
        return 0.0
    r = _average_ranks(x)
    r -= r.mean()
    t = np.arange(x.size, dtype=np.float64)
    t -= t.mean()
    return float(np.dot(r, t) / (np.linalg.norm(r) * np.linalg.norm(t)))


def kendall_tau_b(scores):
    """Kendall tau-b against chronological order, with constant scores -> 0."""
    x = _scores(scores)
    if np.all(x == x[0]):
        return 0.0
    # Time is strictly ordered: only scores may tie.
    concordant, discordant = 0, 0
    for i, value in enumerate(x[:-1]):
        concordant += int(np.count_nonzero(x[i + 1:] > value))
        discordant += int(np.count_nonzero(x[i + 1:] < value))
    n = x.size * (x.size - 1) / 2
    return float((concordant - discordant) / np.sqrt(n * (concordant + discordant)))


def grouped_temporal_metrics(groups):
    """Mean VOC0 and tau-b per task-domain group, then equal-group mean.

    groups maps group IDs to sequences of chronological score vectors.
    """
    by_group = {}
    for name, trajectories in groups.items():
        pairs = [(voc0(g), kendall_tau_b(g)) for g in trajectories]
        if not pairs:
            raise ValueError(f"empty group: {name}")
        v, tau = np.mean(pairs, axis=0)
        by_group[name] = {"voc0": float(v), "kendall_tau_b": float(tau)}
    if not by_group:
        raise ValueError("at least one group is required")
    overall = {m: float(np.mean([g[m] for g in by_group.values()]))
               for m in ("voc0", "kendall_tau_b")}
    return {"by_group": by_group, "overall": overall}


def pairwise_accuracy(before, after):
    """Fraction of Cartesian before/after pairs ordered correctly, tie = 1/2."""
    earlier, later = _scores(before), _scores(after)
    return float(np.mean((later[:, None] > earlier[None, :])
                         + 0.5 * (later[:, None] == earlier[None, :])))


def local_event_accuracy(events):
    """Equal-event mean of pairwise accuracies, returned as a fraction.

    events is an iterable of (before_scores, after_scores). The paper uses
    two before and four after scores per event; the eight comparisons are
    dependent and are not eight independent events.
    """
    results = [pairwise_accuracy(b, a) for b, a in events]
    if not results:
        raise ValueError("at least one event is required")
    return float(np.mean(results))
