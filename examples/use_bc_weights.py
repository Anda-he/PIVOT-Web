"""Compute offline chunk weights and a batch loss on invented toy features.

This demonstrates the weighting interface, not policy-learning efficacy.
In a real task, encode the successful reference and recorded training
rollouts with the same frozen VLA. Keep all rollout controls and score
observations every five controls, including the endpoint.
"""

import numpy as np

from pivot.estimator import fit_reference
from pivot.weighting import compute_bc_weights, weighted_flow_matching_loss


def encode(position):
    theta = np.asarray(position) * 1.2
    return np.stack([np.cos(theta), np.sin(theta)], axis=-1)


def main():
    ref = encode(np.linspace(0, 1, 21))
    fit = fit_reference(ref, source_indices=np.arange(21) * 5)
    if fit.status != "ok":
        raise RuntimeError(f"toy reference calibration: {fit.status}")

    # Three synthetic 100-control recordings, each with 21 observations.
    rollouts = [
        encode(np.linspace(0, 1, 21)),
        encode(np.r_[np.linspace(0, 0.7, 11), np.linspace(0.65, 0.3, 10)]),
        encode(np.full(21, 0.2))
    ]
    weights = compute_bc_weights(fit, rollouts)
    flat = np.concatenate(weights)
    assert np.all(flat > 0) and np.isclose(flat.mean(), 1)

    # Example integration in a native flow-matching training loop:
    # noise and normalized actions both have (batch, controls, dims).
    batch_weights = weights[0][:3]
    actions = np.zeros((3, 10, 32))
    noise = np.random.default_rng(7).standard_normal(actions.shape)
    target = noise - actions
    prediction = np.zeros_like(target)  # Replace with the trainable policy.
    loss = weighted_flow_matching_loss(prediction, target, batch_weights)
    print("Synthetic weights (not an empirical result)")
    print("chunks per rollout:", [len(w) for w in weights])
    print("task-average weight:", flat.mean())
    print("example batch loss:", loss)


if __name__ == "__main__":
    main()
