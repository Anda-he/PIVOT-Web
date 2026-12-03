"""Train the paper's LoRA BC student using a prepared native OpenPI chunk cache.

The cache format is documented in README. This is a straightforward trainer,
not the original multi-GPU accelerated execution system.
"""
import argparse
import math
from pathlib import Path
import numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('checkpoint', type=Path, help='released PyTorch RLinf SFT checkpoint')
    p.add_argument('cache', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--seed', type=int, default=7)
    p.add_argument('--steps', type=int, default=1200)
    p.add_argument('--microbatch', type=int, default=4)
    p.add_argument('--uniform', action='store_true')
    p.add_argument('--weights', default='weight.npy')
    a = p.parse_args()
    if a.microbatch <= 0 or 64 % a.microbatch or a.steps <= 0:
        p.error('microbatch must divide 64; steps must be positive')
    import dataclasses
    import torch
    from safetensors.torch import load_model
    from openpi.models import model as model_api
    from openpi.models_pytorch.pi0_pytorch import PI0Pytorch
    from openpi.training import config
    from pivot.openpi_training import add_lora, chunk_loss, sample_batch

    rng = np.random.default_rng(a.seed)
    torch.manual_seed(a.seed)
    cfg = config.get_config('pi05_libero')
    model = PI0Pytorch(dataclasses.replace(cfg.model, pytorch_compile_mode=None))
    load_model(model, str(a.checkpoint / 'model.safetensors'), strict=True)
    model.paligemma_with_expert.to_bfloat16_for_selected_params('bfloat16')
    model = model.cuda()
    add_lora(model)
    model.train()
    if hasattr(model, 'gradient_checkpointing_enable'):
        model.gradient_checkpointing_enable()
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=1e-4, weight_decay=.01)
    d = {k: np.load(a.cache / f'{k}.npy', mmap_mode='r', allow_pickle=False)
         for k in ('image', 'state', 'actions', 'tokens', 'token_mask', 'valid', 'task', 'episode')}
    weights = np.ones((len(d['task']), 10), np.float32) if a.uniform else np.load(a.cache / a.weights, mmap_mode='r', allow_pickle=False)
    if weights.shape not in ((len(d['task']),), (len(d['task']), 10)) or not np.isfinite(weights).all() or np.any(weights < 0):
        raise ValueError('invalid training weights')

    def batch(ids):
        def tensor(key):
            return torch.as_tensor(np.array(d[key][ids]), device='cuda')
        images = tensor('image'); b = len(ids)
        obs = model_api.Observation.from_dict(dict(
            image={'base_0_rgb': images[:, 0], 'left_wrist_0_rgb': images[:, 1], 'right_wrist_0_rgb': torch.zeros_like(images[:, 0])},
            image_mask={'base_0_rgb': torch.ones(b, dtype=torch.bool, device='cuda'), 'left_wrist_0_rgb': torch.ones(b, dtype=torch.bool, device='cuda'), 'right_wrist_0_rgb': torch.zeros(b, dtype=torch.bool, device='cuda')},
            state=tensor('state'), tokenized_prompt=tensor('tokens'), tokenized_prompt_mask=tensor('token_mask')))
        actions = tensor('actions')
        return obs, actions, tensor('valid'), np.array(weights[ids])

    for step in range(a.steps):
        lr = (1e-4 * (step + 1) / 100 if step < 100 else
              1e-5 + 9e-5 * .5 * (1 + math.cos(math.pi * min(step + 1 - 100, 1100) / 1100)))
        for g in optimizer.param_groups:
            g['lr'] = lr
        optimizer.zero_grad(set_to_none=True)
        indices = sample_batch(d['task'], d['episode'], d['valid'], rng)
        # Full-batch flow matching noise/time; slice for gradient accumulation.
        noise = torch.randn((64, 10, 32), device='cuda')
        times = .999 * torch.distributions.Beta(torch.tensor(1.5, device='cuda'), torch.tensor(1., device='cuda')).sample((64,)) + .001
        total = 0.
        for start in range(0, 64, a.microbatch):
            sl = slice(start, start + a.microbatch)
            obs, actions, valid, w = batch(indices[sl])
            loss = chunk_loss(model(obs, actions, noise=noise[sl], time=times[sl]), valid, w) * (a.microbatch / 64)
            loss.backward()
            total += float(loss.detach())
        torch.nn.utils.clip_grad_norm_(params, 1.)
        optimizer.step()
        if step % 10 == 0 or step == a.steps - 1:
            print(f'{step + 1}: loss={total:.6f}', flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({k: v.detach().cpu() for k, v in model.state_dict().items() if 'lora_A' in k or 'lora_B' in k}, a.output)


if __name__ == '__main__':
    main()
