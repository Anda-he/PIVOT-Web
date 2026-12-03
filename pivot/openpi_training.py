"""Small helpers for the paper's reward-weighted OpenPI LoRA training."""
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


class LoRALinear(nn.Module):
    def __init__(self, base, rank=16, alpha=32):
        super().__init__()
        self.base = base
        self.scale = alpha / rank
        self.lora_A = nn.Parameter(torch.empty(rank, base.in_features, device=base.weight.device,dtype=torch.float32))
        self.lora_B = nn.Parameter(torch.zeros(base.out_features, rank, device=base.weight.device,dtype=torch.float32))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))

    @property
    def weight(self):
        return self.base.weight

    @property
    def bias(self):
        return self.base.bias

    def forward(self, x):
        y = self.base(x)
        residual = F.linear(F.linear(x.float(), self.lora_A), self.lora_B) * self.scale
        return y + residual.to(y.dtype)


def add_lora(model, rank=16, alpha=32):
    """Freeze the checkpoint and adapt text-backbone/action-expert projections."""
    model.requires_grad_(False)
    projections = {'q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'}
    names = []
    prefix = '.language_model.layers.'
    last = len(model.paligemma_with_expert.paligemma.language_model.layers) - 1
    for name, module in list(model.named_modules()):
        short = name.rsplit('.', 1)[-1]
        if not isinstance(module, nn.Linear) or short not in projections:
            continue
        if prefix not in name and '.gemma_expert.model.layers.' not in name:
            continue
        if prefix in name and int(name.split(prefix)[1].split('.')[0]) == last and short not in {'k_proj', 'v_proj'}:
            continue
        parent, attr = name.rsplit('.', 1)
        setattr(model.get_submodule(parent), attr, LoRALinear(module, rank, alpha))
        names.append(name)
    if not names or not any('gemma_expert' in x for x in names):
        raise ValueError('Incompatible OpenPI model: expected VLM and action-expert layers')
    return names


def chunk_loss(native_loss, valid, weights):
    """Reduce native unreduced flow-matching MSE over the seven real action dims."""
    if native_loss.ndim != 3 or native_loss.shape[-1] < 7:
        raise ValueError('expected per-control, per-dimension loss')
    valid = torch.as_tensor(valid, device=native_loss.device)
    weights = torch.as_tensor(weights, device=native_loss.device, dtype=native_loss.dtype)
    if weights.ndim == 1:
        weights = weights[:, None].expand(-1, native_loss.shape[1])
    if weights.shape != native_loss.shape[:2] or valid.shape != (len(native_loss),):
        raise ValueError('mismatched weights or valid lengths')
    mask = torch.arange(native_loss.shape[1], device=native_loss.device)[None, :] < valid[:, None]
    if not torch.all((valid > 0) & (valid <= native_loss.shape[1])):
        raise ValueError('invalid chunk lengths')
    return ((native_loss[:, :, :7] * mask[:, :, None] * weights[:, :, None]).sum((1, 2)) / (valid * 7)).mean()


def sample_batch(task, episode, valid, rng, size=64):
    """Equal task probability, then rollout/control-count-weighted chunks."""
    result = []
    for t in rng.choice(np.unique(task), size=size):
        ids = np.flatnonzero(task == t)
        rollouts = np.unique(episode[ids])
        groups = [ids[episode[ids] == e] for e in rollouts]
        mass = np.array([valid[g].sum() for g in groups], dtype=float)
        g = groups[rng.choice(len(groups), p=mass / mass.sum())]
        result.append(rng.choice(g, p=valid[g] / valid[g].sum()))
    return np.array(result)
