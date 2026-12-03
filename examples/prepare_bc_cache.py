"""Prepare native normalized OpenPI inputs from recorded LIBERO episodes.

Input manifest is a JSON list with task (integer), trajectory (NPZ path), and
weights (NPY path, one scalar per ten-control chunk) for each episode. The NPZ
contains image, wrist_image, image_controls, state, actions, and prompt.
All paths are relative to the manifest; images are RGB uint8 and aligned to
five-control decision boundaries. Outputs are NumPy arrays for train_bc.py.
"""
import argparse
import json
from pathlib import Path
import numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    p.add_argument('checkpoint', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    from openpi import transforms
    from openpi.training import checkpoints, config
    cfg = config.get_config('pi05_libero')
    native = cfg.data.create(cfg.assets_dirs, cfg.model)
    stats_dir = a.checkpoint / 'assets' if (a.checkpoint / 'assets' / native.asset_id).exists() else a.checkpoint
    stats = checkpoints.load_norm_stats(stats_dir, native.asset_id)
    transform = transforms.compose([transforms.InjectDefaultPrompt(None), *native.data_transforms.inputs,
                                    transforms.Normalize(stats, use_quantiles=native.use_quantile_norm),
                                    *native.model_transforms.inputs])
    rows = json.loads(a.manifest.read_text()); base = a.manifest.parent
    sizes = []
    for row in rows:
        with np.load(base / row['trajectory'], allow_pickle=False) as z:
            n = len(z['actions'])
            if n < 10 or n % 10:
                raise ValueError('expected full nonoverlapping 10-control chunks')
            sizes.append(n // 10)
    n = sum(sizes); a.output.mkdir(parents=True, exist_ok=True)
    spec = {'image': ((n, 2, 224, 224, 3), np.uint8), 'state': ((n,32),np.float32),
            'actions': ((n,10,32),np.float32), 'tokens': ((n,200),np.int64),
            'token_mask': ((n,200),bool), 'valid': ((n,),np.int64), 'task': ((n,),np.int64),
            'episode': ((n,),np.int64), 'weight': ((n,10),np.float32)}
    out = {k:np.lib.format.open_memmap(a.output/f'{k}.npy', mode='w+', dtype=d, shape=s) for k,(s,d) in spec.items()}
    cursor = 0
    for i,(row,size) in enumerate(zip(rows,sizes)):
        weights = np.load(base/row['weights'], allow_pickle=False)
        if weights.shape != (size,) or np.any(weights < 0) or not np.isfinite(weights).all():
            raise ValueError('invalid episode weights')
        with np.load(base/row['trajectory'], allow_pickle=False) as z:
            front,wrist,states,actions,times = (z[k] for k in ('image','wrist_image','state','actions','image_controls'))
            prompt = str(z['prompt'])
            if not np.array_equal(times,np.arange(0,len(actions)+1,5)):
                raise ValueError('images must cover the entire five-control grid')
            for j,t in enumerate(range(0,len(actions),10)):
                v = transform({'observation/image':front[t//5], 'observation/wrist_image':wrist[t//5],
                               'observation/state':states[t], 'actions':actions[t:t+10].astype(np.float32), 'prompt':prompt})
                out['image'][cursor] = np.stack([v['image']['base_0_rgb'],v['image']['left_wrist_0_rgb']])
                out['state'][cursor] = v['state'];out['actions'][cursor] = v['actions']
                out['tokens'][cursor] = v['tokenized_prompt'];out['token_mask'][cursor] = v['tokenized_prompt_mask']
                out['valid'][cursor] = 10;out['task'][cursor] = row['task'];out['episode'][cursor] = i
                out['weight'][cursor] = weights[j];cursor += 1
        print(f'{i+1}/{len(rows)} episodes',flush=True)
    for v in out.values():
        v.flush()


if __name__ == '__main__':
    main()
