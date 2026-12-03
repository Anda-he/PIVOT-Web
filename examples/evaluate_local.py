"""Evaluate local gain or retention/loss pairs from frozen features.

Manifest maps task IDs to {"reference": "ref.npz", "events": [
{"before": "before.npy", "after": "after.npy"}, ...]}. For retention/loss,
put lost branches in before and retained branches in after. Each event is
weighted equally, and ties receive half credit.
"""
import argparse, json
from pathlib import Path
import numpy as np
from pivot import fit_reference, score_features
from pivot.metrics import pairwise_accuracy


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('--variant', choices=['full','phase','density'], default='full')
    a = p.parse_args(); base = a.manifest.parent
    groups = json.loads(a.manifest.read_text()); results = {}; all_events = []
    for task, item in groups.items():
        with np.load(base/item['reference'], allow_pickle=False) as ref:
            fit = fit_reference(ref['features'], ref['source_indices'])
        if fit.status != 'ok':
            raise ValueError(f'{task}: {fit.reason}')
        def score(path):
            s = score_features(fit, np.load(base/path, allow_pickle=False))
            return {'full':s.progress,'phase':s.phase,'density':s.log_strength}[a.variant]
        event_scores = [pairwise_accuracy(score(e['before']), score(e['after'])) for e in item['events']]
        all_events.extend(event_scores); results[task] = {'events':len(event_scores),'accuracy':float(np.mean(event_scores))}
    print(json.dumps({'tasks':results,'overall_accuracy':float(np.mean(all_events))},indent=2))


if __name__ == '__main__':
    main()
