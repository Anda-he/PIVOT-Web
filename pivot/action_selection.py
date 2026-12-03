"""Simulator-backed selection of policy proposals (Appendix E).

The simulator and frozen actor are supplied by the caller. Previewing requires
reversible simulator state; this is not a real-robot exploration procedure.
"""

from dataclasses import dataclass
import hashlib
from typing import Callable, Protocol

import numpy as np


class Simulator(Protocol):
    """Adapter contract: snapshot includes all state needed for exact restore.

    observe() must return an independent observation, and step() returns the
    task-success flag. Preview steps must remain valid after a success flag
    (the full preview horizon is evaluated).
    """

    def snapshot(self): ...
    def restore(self, snapshot) -> None: ...
    def observe(self): ...
    def step(self, action: np.ndarray) -> bool: ...


LIBERO_NOISE_SCALES = (1.0,) * 16
LIBERO_PRO_NOISE_SCALES = (1.0,) * 6 + (1.5,) * 5 + (2.0,) * 5
CHUNK_LENGTH = 10
PREVIEW_LENGTH = 5
FLOW_STEPS = 10


def _proposal_key(action_sampling_seed, suite, task, initialization, decision):
    return "/".join(map(str, (action_sampling_seed, suite, task, initialization, decision)))


def proposal_seed(action_sampling_seed, suite, task, initialization, decision):
    """SHA-256 seed in Appendix C.4; pass the full task name as task."""
    key = _proposal_key(action_sampling_seed, suite, task, initialization, decision)
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "little")


def _scales(benchmark):
    if benchmark == "libero":
        return LIBERO_NOISE_SCALES
    if benchmark == "libero-pro":
        return LIBERO_PRO_NOISE_SCALES
    raise ValueError("benchmark must be 'libero' or 'libero-pro'")


def random_candidate_index(action_sampling_seed, suite, task, initialization,
                           decision, *, benchmark="libero"):
    """Independent candidate-index draw for the Random selector (Appendix E)."""
    _scales(benchmark)
    key = _proposal_key(action_sampling_seed, suite, task, initialization, decision)
    if benchmark == "libero":
        key, n_bytes = str(proposal_seed(action_sampling_seed, suite, task, initialization, decision)) + "/random", 4
    else:
        key, n_bytes = "random-choice-v1/" + key, 8
    seed = int.from_bytes(hashlib.sha256(key.encode()).digest()[:n_bytes], "little")
    return int(np.random.default_rng(seed).integers(0, 16))


def proposal_noise(action_sampling_seed, suite, task, initialization, decision,
                   *, benchmark="libero"):
    """Sixteen 10 x 32 noise tensors, in generation order.

    LIBERO draws directly in float32; LIBERO-PRO casts Gaussian draws to
    float32 before scaling. See Appendix C.4/E.
    """
    scales = _scales(benchmark)
    rng = np.random.default_rng(
        proposal_seed(action_sampling_seed, suite, task, initialization, decision)
    )
    if benchmark == "libero":
        return rng.standard_normal((16, CHUNK_LENGTH, 32), dtype=np.float32)
    noise = rng.standard_normal((16, CHUNK_LENGTH, 32)).astype(np.float32)
    return noise * np.asarray(scales, dtype=np.float32)[:, None, None]


@dataclass
class DecisionResult:
    selected_index: int
    executed_actions: np.ndarray
    endpoint_scores: np.ndarray | None
    success: bool
    preview_controls: int


def select_action(simulator: Simulator, actor: Callable, score: Callable | None,
                  *, suite, task, initialization, decision, action_sampling_seed,
                  benchmark="libero", selector="pivot", remaining_controls=None):
    """Generate proposals and execute a five-control prefix.

    actor(observation, noise, flow_steps) returns a finite array with ten
    controls along its first axis, converted to the simulator action space.
    score(observation) returns the scalar PIVOT score G_R of an endpoint.
    Its caller should close over one fitted reference, encoder and instruction.

    For selector='pivot', preview all 16 candidates for five controls from
    the same saved state; rank by endpoint score, with ties going to the
    lowest candidate index. Restore the start before real execution, including
    when previewing or scoring raises. 'base' and 'random' skip all previews.
    Base uses the first unit-noise draw. Execution stops at task success or
    remaining_controls, while previews always run their full allotted horizon.
    """
    if selector not in {"pivot", "base", "random"}:
        raise ValueError("selector must be 'pivot', 'base', or 'random'")
    if selector == "pivot" and score is None:
        raise ValueError("pivot selection requires an endpoint score")
    if remaining_controls is not None:
        if int(remaining_controls) != remaining_controls or remaining_controls < 1:
            raise ValueError("remaining_controls must be a positive integer")
        execution_length = min(PREVIEW_LENGTH, int(remaining_controls))
    else:
        execution_length = PREVIEW_LENGTH

    noise = proposal_noise(action_sampling_seed, suite, task, initialization,
                           decision, benchmark=benchmark)
    observation = simulator.observe()

    def validate(actions):
        actions = np.asarray(actions)
        if actions.ndim != 2 or actions.shape[0] != CHUNK_LENGTH:
            raise ValueError("actor must return a ten-control action chunk")
        if not np.all(np.isfinite(actions)):
            raise ValueError("actor returned nonfinite actions")
        return actions[:PREVIEW_LENGTH].copy()

    def propose(i):
        return validate(actor(observation, noise[i], FLOW_STEPS))

    scores = None
    preview_controls = 0
    if selector == "pivot":
        if hasattr(actor, 'sample_batch'):
            chunks = actor.sample_batch(observation, noise, FLOW_STEPS)
            if len(chunks) != 16:
                raise ValueError('expected sixteen candidate chunks')
            candidates = [validate(chunk) for chunk in chunks]
        else:
            candidates = [propose(i) for i in range(16)]
        snapshot = simulator.snapshot()
        endpoints = []
        try:
            for actions in candidates:
                simulator.restore(snapshot)
                for action in actions:
                    simulator.step(action)
                    preview_controls += 1
                endpoints.append(simulator.observe())
            if hasattr(score, 'score_batch'):
                scores = np.asarray(score.score_batch(endpoints), dtype=np.float64)
            else:
                scores = np.array([float(score(obs)) for obs in endpoints], dtype=np.float64)
            if scores.shape != (16,) or not np.isfinite(scores).all():
                raise ValueError("expected sixteen finite endpoint scores")
        finally:
            simulator.restore(snapshot)
        selected = int(np.argmax(scores))
        actions = candidates[selected]
    else:
        selected = (0 if selector == "base" else random_candidate_index(
            action_sampling_seed, suite, task, initialization, decision,
            benchmark=benchmark
        ))
        if selector == 'random' and hasattr(actor, 'sample_batch'):
            size = actor.microbatch
            start = selected // size * size
            actions = validate(actor.sample_batch(observation, noise[start:start+size], FLOW_STEPS)[selected-start])
        else:
            actions = propose(selected)

    success = False
    n_executed = 0
    for action in actions[:execution_length]:
        success = bool(simulator.step(action))
        n_executed += 1
        if success:
            break
    return DecisionResult(selected, actions[:n_executed].copy(), scores,
                          success, preview_controls)
