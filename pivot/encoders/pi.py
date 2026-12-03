"""Feature pooling for the frozen pi0 and pi0.5 vision-language prefixes."""

import numpy as np


def normalize_groups(*groups):
    """Normalize each group and concatenate with equal Euclidean weight.

    Each group is a matrix (batch, values); the stored descriptor is float32.
    The estimator performs the final unit normalization in float64.
    """
    output = []
    for group in groups:
        group = np.asarray(group, dtype=np.float64)
        if group.ndim != 2 or not all(group.shape):
            raise ValueError("each feature group must be a nonempty matrix")
        norm = np.linalg.norm(group, axis=-1, keepdims=True)
        if not np.all(np.isfinite(norm)) or np.any(norm < 1e-12):
            raise ValueError("nonfinite or near-zero group norm")
        output.append((group / norm).astype(np.float32))
    return (np.concatenate(output, axis=-1).astype(np.float64) / np.sqrt(float(len(output)))).astype(np.float32)


def pool_image_tokens(tokens):
    """Average-pool 16x16 tokens to 4x4 in row-major spatial order."""
    tokens = np.asarray(tokens, dtype=np.float32)
    if tokens.ndim != 3 or tokens.shape[1] != 256:
        raise ValueError("expected image tokens of shape (B,256,H)")
    b, _, h = tokens.shape
    return tokens.reshape(b, 4, 4, 4, 4, h).mean(axis=(2, 4)).reshape(b, 16, h)


def pool_pi_groups(pooled):
    """Compose descriptors from [last prompt, 16 scene, 16 wrist] tokens."""
    pooled = np.asarray(pooled, dtype=np.float32)
    if pooled.ndim != 3 or pooled.shape[1] != 33:
        raise ValueError("expected pooled tokens of shape (B,33,H)")
    return normalize_groups(pooled[:, 0], pooled[:, 1:17].reshape(len(pooled), -1),
                            pooled[:, 17:33].reshape(len(pooled), -1))


def pool_pi_prefix(prefix_hidden, prefix_valid, image_slots=3):
    """Extract features from a pre-final-RMSNorm pi0/pi0.5 backbone block.

    Prefix tokens are three 16x16 image grids (scene, wrist, unused masked
    camera), followed by instruction tokens. The final valid token must be
    an instruction token; discrete robot-state tokens are not supported.
    If an upstream reader constructs just two image slots, set image_slots=2.
    Reference and queries must follow the same input convention.
    """
    hidden = np.asarray(prefix_hidden, dtype=np.float32)
    valid = np.asarray(prefix_valid, dtype=bool)
    if hidden.ndim != 3 or valid.shape != hidden.shape[:2] or image_slots not in (2, 3):
        raise ValueError("expected hidden (B,N,H), valid (B,N), and 2 or 3 image slots")
    instruction_start = image_slots * 256
    if hidden.shape[1] <= instruction_start or not valid[:, :512].all():
        raise ValueError("two valid image grids and instruction tokens are required")
    if image_slots == 3 and valid[:, 512:768].any():
        raise ValueError("the third image slot must be masked")
    if not valid[:, instruction_start:].any(axis=1).all():
        raise ValueError("missing valid instruction tokens")
    last = np.where(valid, np.arange(valid.shape[1]), -1).max(axis=1)
    prompt = hidden[np.arange(len(hidden)), last][:, None, :]
    scene = pool_image_tokens(hidden[:, :256])
    wrist = pool_image_tokens(hidden[:, 256:512])
    return pool_pi_groups(np.concatenate([prompt, scene, wrist], axis=1))
