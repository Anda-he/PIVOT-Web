"""Evaluate temporal ordering from per-group reference and query feature files.

Manifest JSON maps group names to {"reference": "ref.npz", "queries": ["q.npz", ...]}.
Each NPZ contains features and, for references, source_indices. Relative paths
are relative to the manifest. No calibration is performed on query trajectories.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from pivot import fit_reference, score_features
from pivot.metrics import grouped_temporal_metrics


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('--variant', choices=['full', 'phase', 'density'], default='full')
    a = p.parse_args()
    groups = json.loads(a.manifest.read_text())
    curves = {}
    for name, group in groups.items():
        with np.load(a.manifest.parent / group['reference'], allow_pickle=False) as ref:
            fit = fit_reference(ref['features'], ref['source_indices'])
        if fit.status != 'ok':
            raise ValueError(f'{name}: {fit.status}: {fit.reason}')
        curves[name] = []
        for filename in group['queries']:
            with np.load(a.manifest.parent / filename, allow_pickle=False) as q:
                result = score_features(fit, q['features'])
            curves[name].append({'full': result.progress, 'phase': result.phase,
                                  'density': result.log_strength}[a.variant])
    print(json.dumps(grouped_temporal_metrics(curves), indent=2))


if __name__ == '__main__':
    main()
