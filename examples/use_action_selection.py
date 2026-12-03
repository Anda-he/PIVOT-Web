"""Synthetic smoke example of the simulator/actor/scorer interface.

This is a scalar toy simulator, not a LIBERO benchmark or real-robot run.
Replace the three adapters with a reversible simulator, frozen policy,
and the reference-calibrated VLA scorer to use the actual protocol.
"""

import numpy as np

from pivot.action_selection import select_action
from pivot.estimator import fit_reference, score_features


def encode(position):
    # Invented unit features for toy positions, not VLA embeddings.
    theta = np.asarray(position) * 1.2
    return np.stack([np.cos(theta), np.sin(theta)], axis=-1)


class ToySimulator:
    def __init__(self):
        self.position = 0.0

    def snapshot(self):
        return self.position

    def restore(self, snapshot):
        self.position = snapshot

    def observe(self):
        return self.position

    def step(self, action):
        self.position = float(np.clip(self.position + action[0], 0, 1))
        return self.position >= 1.0


def actor(observation, noise, flow_steps):
    """Toy ten-control proposals; a real adapter uses native flow inference."""
    return (0.02 + 0.045 * noise[:, :1]).astype(float)


def main():
    fit = fit_reference(encode(np.linspace(0, 1, 21)),
                        source_indices=np.arange(21) * 5)
    if fit.status != "ok":
        raise RuntimeError(f"toy reference calibration: {fit.status}")

    def score(observation):
        return float(score_features(fit, encode(observation)).progress)

    sim = ToySimulator()
    decision = select_action(
        sim, actor, score, suite="toy", task="scalar toy task",
        initialization=0, decision=0, action_sampling_seed=7
    )
    assert decision.preview_controls == 80
    assert decision.selected_index == int(np.argmax(decision.endpoint_scores))
    print("Synthetic decision (not an empirical result)")
    print("candidate:", decision.selected_index)
    print("preview controls:", decision.preview_controls)
    print("executed controls:", len(decision.executed_actions))
    print("resulting toy state:", sim.observe())


if __name__ == "__main__":
    main()
