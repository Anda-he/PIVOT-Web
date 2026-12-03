"""OpenVLA-7B features from two independent native single-image passes."""

import numpy as np

from .pi import normalize_groups


def pool_openvla_views(scene, wrist):
    """Equal-weight concatenation of the two last non-padding token states."""
    scene = np.asarray(scene)
    wrist = np.asarray(wrist)
    if scene.ndim != 2 or scene.shape != wrist.shape:
        raise ValueError("expected matching (batch, hidden_size) view matrices")
    return normalize_groups(scene, wrist)


def last_text_hidden(hidden, attention_mask, image_tokens):
    """Select the final non-padding text state after inserted image tokens.

    The mask refers to text tokens *before* inserting image tokens after BOS.
    image_tokens is the number inserted into the transformer sequence.
    """
    hidden = np.asarray(hidden)
    attention_mask = np.asarray(attention_mask, dtype=bool)
    if hidden.ndim != 3 or attention_mask.ndim != 2 or image_tokens < 0:
        raise ValueError("invalid hidden states, text mask or inserted token count")
    if hidden.shape[:2] != (len(attention_mask), attention_mask.shape[1] + image_tokens):
        raise ValueError("hidden sequence length does not match inserted token count")
    last = np.where(attention_mask, np.arange(attention_mask.shape[1]), -1).max(axis=1)
    if np.any(last < 1):
        raise ValueError("expected a valid text token after the BOS")
    return hidden[np.arange(len(last)), last + image_tokens]


def encode_openvla_batch(model, processor, scenes, wrists, instruction, block=15,
                         batch_size=24, prompt_builder=None):
    """Read native OpenVLA-7B intermediate states in batches, one view at a time.

    Uses the original projector and language backbone. Block indices are
    one-based; the final block returns the normalized backbone output. Use
    the original evaluation batch size (24 OXE samples) for numerical parity.
    """
    import torch

    scenes, wrists = list(scenes), list(wrists)
    if not scenes or len(scenes) != len(wrists) or batch_size < 1:
        raise ValueError("expected two aligned, nonempty camera streams")
    if prompt_builder is None:
        prompt_builder = lambda task: f"In: What action should the robot take to {task.lower()}?\nOut:"
    language = model.language_model.model
    if not 1 <= block <= len(language.layers):
        raise ValueError("block is one-based")
    model.eval()
    parameter = next(model.parameters())
    device = parameter.device

    def encode_view(images):
        outputs = []
        for start in range(0, len(images), batch_size):
            batch = images[start:start + batch_size]
            text = [prompt_builder(instruction)] * len(batch)
            ids = processor.tokenizer(text, add_special_tokens=True, padding=False)['input_ids']
            ids = [x if x[-1] == 29871 else x + [29871] for x in ids]
            encoded = processor.tokenizer.pad(dict(input_ids=ids), padding=True, return_tensors='pt')
            token_ids = encoded['input_ids'].to(device)
            mask = encoded['attention_mask'].to(device)
            pixels = processor.image_processor(batch, return_tensors='pt')['pixel_values'].to(device=device, dtype=parameter.dtype)
            with torch.inference_mode():
                projected = model.projector(model.vision_backbone(pixels))
                embeddings = model.get_input_embeddings()(token_ids)
                joined = torch.cat([embeddings[:, :1], projected, embeddings[:, 1:]], dim=1)
                patch_mask = torch.ones(projected.shape[:2], dtype=mask.dtype, device=device)
                joined_mask = torch.cat([mask[:, :1], patch_mask, mask[:, 1:]], dim=1)
                positions = mask.sum(dim=-1) - 1 + projected.shape[1]
                rows = torch.arange(len(batch), device=device)
                captured = []
                def tap(module, inputs, result):
                    h = result[0] if isinstance(result, tuple) else result
                    captured.append(h[rows, positions].float())
                handle = None if block == len(language.layers) else language.layers[block - 1].register_forward_hook(tap)
                try:
                    result = language(inputs_embeds=joined, attention_mask=joined_mask, use_cache=False,
                                      output_hidden_states=False, return_dict=True)
                    value = result.last_hidden_state[rows, positions].float() if handle is None else captured[0]
                    outputs.append(value.cpu().numpy())
                finally:
                    if handle is not None:
                        handle.remove()
        return np.concatenate(outputs)

    return pool_openvla_views(encode_view(scenes), encode_view(wrists))


def encode_openvla(model, processor, scene, wrist, instruction, block=15,
                   prompt_builder=None):
    """Convenience interface for a single observation."""
    return encode_openvla_batch(model, processor, [scene], [wrist], instruction,
                                block=block, batch_size=1, prompt_builder=prompt_builder)[0]
