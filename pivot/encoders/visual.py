"""Image-only controls used for the representation-depth comparison."""
import numpy as np
from .pi import normalize_groups, pool_image_tokens


def encode_visual(model, processor, fronts, wrists, *, family, block):
    """Extract equally weighted spatial descriptors from two RGB views.

    Pass native Hugging Face vision model and image processor instances:
    SiglipVisionModel (SigLIP SO400M patch14-224), or Dinov2Model (large).
    The backbone is frozen, and block indices are one-based. For the paper's matched-field-of-view DINOv2 control, supply aligned 224x224 images.
    """
    import torch
    if family not in ('siglip', 'dinov2') or block < 1:
        raise ValueError('choose siglip/dinov2 and a one-based block')
    fronts, wrists = list(fronts), list(wrists)
    if not fronts or len(fronts) != len(wrists):
        raise ValueError('two aligned streams required')
    p = next(model.parameters()); model.eval()
    captured = []
    layers = model.vision_model.encoder.layers if family == 'siglip' else model.encoder.layer
    if block > len(layers):
        raise ValueError('block outside model')
    def hook(module, args, out):
        captured.append(out[0] if isinstance(out, tuple) else out)
    handle = layers[block-1].register_forward_hook(hook)
    try:
        kwargs = {'do_resize': False, 'do_center_crop': False} if family == 'dinov2' else {}
        inputs = processor(images=fronts+wrists, return_tensors='pt', **kwargs)['pixel_values']
        with torch.inference_mode():
            model(pixel_values=inputs.to(device=p.device, dtype=p.dtype))
            hidden = captured[0]
            if family == 'dinov2':
                hidden = model.layernorm(hidden)[:, 1:]
            hidden = hidden.float().cpu().numpy()
    finally:
        handle.remove()
    pooled = pool_image_tokens(hidden).reshape(len(hidden), -1)
    return normalize_groups(pooled[:len(fronts)], pooled[len(fronts):])
