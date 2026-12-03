"""Read intermediate visual-language features from a released JAX OpenPI model.

OpenPI is optional. The progress estimator itself works on NumPy features.
"""
import types
from pathlib import Path

import numpy as np


def _prefix_reader(configs, dtype):
    import flax.linen as nn
    import jax
    import jax.numpy as jnp
    from openpi.models import gemma

    def pool_image(x):
        b, n, d = x.shape
        if n != 256:
            raise ValueError("Expected a 16 x 16 spatial token grid")
        return x.astype(jnp.float32).reshape(b, 4, 4, 4, 4, d).mean(axis=(2, 4)).reshape(b, 16, d)

    def vl_pool(x, valid):
        b = x.shape[0]
        h = x.astype(jnp.float32)
        last = jnp.max(jnp.where(valid, jnp.arange(valid.shape[1])[None], -1), axis=1)
        text_mask = valid[:, 768:].astype(jnp.float32)
        text = (h[:, 768:] * text_mask[..., None]).sum(axis=1) / jnp.maximum(text_mask.sum(axis=1, keepdims=True), 1)
        return jnp.concatenate([h[jnp.arange(b), last, None], text[:, None],
                                pool_image(x[:, :256]), pool_image(x[:, 256:512])], axis=1)

    class ReadBlock(gemma.Block):
        @nn.compact
        def __call__(self, xs, cache, positions, mask, cond, deterministic, valid):
            xs, cache = super().__call__(xs, cache, positions, mask, cond, deterministic)
            return xs, (cache, vl_pool(xs[0], valid))

    class Reader(nn.Module):
        def setup(self):
            block = nn.remat(ReadBlock, prevent_cse=False, static_argnums=(5,),
                             policy=jax.checkpoint_policies.nothing_saveable)
            self.layers = nn.scan(block, variable_axes={"params": 0},
                                  split_rngs={"params": True, "dropout": True},
                                  in_axes=(0, nn.broadcast, nn.broadcast, nn.broadcast,
                                           nn.broadcast, nn.broadcast), length=configs[0].depth)(configs=tuple(configs))
            self.final_norms = [gemma.RMSNorm(name=gemma._name('final_norm', i)) for i in range(len(configs))]

        def __call__(self, embedded, positions, mask, valid, cond=None, kv_cache=None):
            embedded = jax.tree.map(lambda e: e.astype(dtype), embedded)
            cond = [None] * len(configs) if cond is None else cond
            embedded, (cache, pooled) = self.layers(embedded, kv_cache, positions, mask[:, None], cond, True, valid)
            outputs = [f(e, a)[0] if e is not None else None for f, e, a in zip(self.final_norms, embedded, cond)]
            final = vl_pool(outputs[0], valid)
            return outputs, cache, jnp.concatenate([pooled, final[None]], axis=0)

    return Reader()


class OpenPIReader:
    """Frozen pi0/pi0.5 prefix features. No action sampling is needed.

    checkpoint is the JAX checkpoint directory containing params/. Images are
    RGB uint8; use the same camera convention for reference and query.
    """
    def __init__(self, checkpoint, layer=13, pi05=True, action_horizon=None, layer_only=False):
        import jax
        import jax.numpy as jnp
        from flax.core import meta
        from flax.nnx.bridge import variables as bridge_variables
        from openpi.models import model, pi0_config, tokenizer
        from openpi.models.pi0 import make_attn_mask
        from openpi.shared import nnx_utils

        checkpoint = Path(checkpoint).expanduser()
        if not (checkpoint / 'params').is_dir():
            raise FileNotFoundError(f"Expected JAX checkpoint with params/: {checkpoint}")
        if action_horizon is None:
            action_horizon = 10 if pi05 else 50
        config = pi0_config.Pi0Config(pi05=pi05, action_horizon=action_horizon,
                                      discrete_state_input=False)
        self.tokenizer = tokenizer.PaligemmaTokenizer(config.max_token_len)
        self.model = config.load(model.restore_params(checkpoint / 'params', dtype=jnp.bfloat16))
        llm = self.model.PaliGemma.llm
        if not 1 <= layer <= llm.module.configs[0].depth:
            raise ValueError("layer is one-based and must refer to a transformer block")
        self.layer = layer
        self.pi05 = pi05
        self.layer_only = layer_only
        depth = llm.module.configs[0].depth
        attrs = {name: getattr(llm, name) for name in llm.linen_attributes}
        variables = bridge_variables.nnx_attrs_to_linen_vars(attrs)
        self.variables = jax.tree.map(lambda x: x.unbox() if isinstance(x, meta.AxisMetadata) else x,
                                     variables, is_leaf=lambda x: isinstance(x, meta.AxisMetadata))
        module = _prefix_reader(llm.module.configs, llm.module.embed_dtype)

        def forward(model_instance, obs, variables):
            obs = model.preprocess_observation(None, obs, train=False)
            tokens, valid, ar = model_instance.embed_prefix(obs)
            _, _, features = module.apply(variables, [tokens, None], jnp.cumsum(valid, axis=1) - 1,
                                           make_attn_mask(valid, ar), valid)
            hidden = features[:depth]
            # LIBERO scoring originally returned the selected block within the JIT.
            if layer_only:
                h = hidden[layer - 1]
                return jnp.concatenate([h[:, :1], h[:, 2:34]], axis=1)
            # Preserve the original full-stack readout before selecting a block.
            if pi05:
                pooled = jnp.concatenate([hidden[:, :, :1], hidden[:, :, 2:34]], axis=2)
                return jnp.swapaxes(pooled, 0, 1)
            return hidden

        self.forward = nnx_utils.module_jit(types.MethodType(forward, self.model))

    def encode(self, fronts, wrists, instruction):
        import jax.numpy as jnp
        from openpi.models import model

        fronts = np.asarray(fronts)
        if fronts.ndim == 3:
            fronts = fronts[None]
        if fronts.ndim != 4 or fronts.shape[-1] != 3 or fronts.dtype != np.uint8:
            raise ValueError('fronts should be uint8 RGB images [N,H,W,3]')
        n = len(fronts)
        if wrists is None:
            wrists = np.zeros_like(fronts)
            wrist_valid = np.zeros(n, dtype=bool)
        else:
            wrists = np.asarray(wrists)
            if wrists.ndim == 3:
                wrists = wrists[None]
            if wrists.shape != fronts.shape or wrists.dtype != np.uint8:
                raise ValueError('wrist and front images must have the same shape and dtype')
            wrist_valid = np.ones(n, dtype=bool)
        instructions = [instruction] * n if isinstance(instruction, str) else list(instruction)
        if len(instructions) != n:
            raise ValueError('One instruction per observation is needed')
        tokens, masks = zip(*(self.tokenizer.tokenize(s) for s in instructions))
        obs = model.Observation.from_dict(dict(
            image={'base_0_rgb': jnp.asarray(fronts), 'left_wrist_0_rgb': jnp.asarray(wrists),
                   'right_wrist_0_rgb': jnp.zeros_like(fronts)},
            image_mask={'base_0_rgb': jnp.ones(n, dtype=bool), 'left_wrist_0_rgb': jnp.asarray(wrist_valid),
                        'right_wrist_0_rgb': jnp.zeros(n, dtype=bool)},
            state=jnp.zeros((n, 32), dtype=jnp.float32), tokenized_prompt=jnp.asarray(tokens),
            tokenized_prompt_mask=jnp.asarray(masks)))
        pooled = np.asarray(self.forward(obs, self.variables), dtype=np.float32)
        from .encoders.pi import pool_pi_groups
        if self.layer_only:
            raw = pooled
        elif self.pi05:
            raw = pooled[:, self.layer - 1]
        else:
            hidden = pooled[self.layer - 1]
            raw = np.concatenate([hidden[:, :1], hidden[:, 2:34]], axis=1)
        return pool_pi_groups(raw)
