"""Calculate PIVOT's offline chunk weights for one task.

Manifest JSON: {"reference": "ref.npz", "rollouts": ["rollout1.npz", ...],
"usable_reference_nodes": optional integer}. Each rollout feature NPZ represents
observations spaced five controls apart, including the last endpoint.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from pivot import fit_reference
from pivot.weighting import compute_bc_weights


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    task = json.loads(a.manifest.read_text()); base = a.manifest.parent
    with np.load(base / task['reference'], allow_pickle=False) as ref:
        fit = fit_reference(ref['features'], ref['source_indices'])
    if fit.status != 'ok':
        raise ValueError(fit.reason)
    rollouts = []
    for name in task['rollouts']:
        with np.load(base / name, allow_pickle=False) as data:
            if 'source_indices' in data and not np.all(np.diff(data['source_indices']) == 5):
                raise ValueError(f'{name}: expected five-control grid')
            rollouts.append(data['features'])
    weights = compute_bc_weights(fit, rollouts, usable_reference_nodes=task.get('usable_reference_nodes'))
    np.savez_compressed(a.output, **{f'rollout_{i}': w for i, w in enumerate(weights)})
    print(f'{len(weights)} rollouts, {sum(map(len, weights))} chunks')


if __name__ == '__main__':
    main()
