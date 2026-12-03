"""Run one PIVOT / Base / Random simulation episode, using installed LIBERO and OpenPI."""
import argparse
import numpy as np
from pivot import fit_reference, score_features
from pivot.action_selection import select_action
from pivot.libero import LiberoSimulator, control_limit, load_actor
from pivot.openpi_reader import OpenPIReader


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actor', required=True, help='local actor checkpoint')
    p.add_argument('--adapter', help='optional BC LoRA adapter checkpoint')
    p.add_argument('--scorer', help='official JAX pi05_libero checkpoint')
    p.add_argument('--reference', help='NPZ with features and source_indices for this task')
    p.add_argument('--suite', default='libero_spatial')
    p.add_argument('--task', type=int, default=0)
    p.add_argument('--initialization', type=int, default=5)
    p.add_argument('--seed', type=int, default=7)
    p.add_argument('--selector', choices=['pivot', 'base', 'random'], default='pivot')
    p.add_argument('--benchmark', choices=['libero', 'libero-pro'], default='libero')
    p.add_argument('--max-controls', type=int, help='optional shortened smoke run')
    args = p.parse_args()
    if args.selector == 'pivot' and not (args.reference and args.scorer):
        p.error('PIVOT needs --reference and --scorer')
    actor = load_actor(args.actor, adapter=args.adapter)
    score = None
    if args.selector == 'pivot':
        reader = OpenPIReader(args.scorer, layer=15, layer_only=True)
        with np.load(args.reference, allow_pickle=False) as data:
            fit = fit_reference(data['features'], data['source_indices'])
        if fit.status != 'ok':
            raise ValueError(fit.reason)

        def score(obs):
            vector = reader.encode(obs['observation/image'], obs['observation/wrist_image'], obs['prompt'])[0]
            return score_features(fit, vector).progress

        def score_batch(observations):
            vectors = []
            for start in range(0, len(observations), 8):
                batch = observations[start:start+8]
                vectors.append(reader.encode(np.stack([o['observation/image'] for o in batch]),
                                             np.stack([o['observation/wrist_image'] for o in batch]),
                                             [o['prompt'] for o in batch]))
            return score_features(fit, np.concatenate(vectors)).progress

        score.score_batch = score_batch

    sim = LiberoSimulator(args.suite, args.task, args.initialization)
    controls = decision = 0
    success = False
    limit = args.max_controls or control_limit(args.suite)
    try:
        while controls < limit and not success:
            result = select_action(sim, actor, score, suite=args.suite, task=sim.task_name,
                                   initialization=args.initialization, decision=decision,
                                   action_sampling_seed=args.seed, benchmark=args.benchmark,
                                   selector=args.selector, remaining_controls=limit-controls)
            controls += len(result.executed_actions)
            decision += 1
            success = result.success
            print(f'controls={controls}, candidate={result.selected_index}, success={success}', flush=True)
    finally:
        sim.close()
    print({'success': success, 'controls': controls, 'decisions': decision})


if __name__ == '__main__':
    main()
