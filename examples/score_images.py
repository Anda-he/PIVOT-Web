"""Extract frozen OpenPI features from an image trajectory NPZ and save them.

Input arrays: image (N,H,W,3) uint8, wrist_image (optional), prompt (string),
controls or source_indices (optional original observation times).
"""
import argparse
import numpy as np
from pivot.openpi_reader import OpenPIReader
from pivot import sample_uniform_indices, sample_stride_indices


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input')
    p.add_argument('output')
    p.add_argument('--checkpoint', required=True)
    p.add_argument('--layer', type=int, default=13)
    p.add_argument('--pi0', action='store_true')
    p.add_argument('--layer-only', action='store_true', help='native single-block LIBERO scorer readout')
    p.add_argument('--batch-size', type=int, default=8)
    sampling = p.add_mutually_exclusive_group()
    sampling.add_argument('--uniform', type=int)
    sampling.add_argument('--stride', type=int)
    a = p.parse_args()
    if a.batch_size < 1:
        p.error('batch size must be positive')
    with np.load(a.input, allow_pickle=False) as data:
        images = data['image']; wrists = data['wrist_image'] if 'wrist_image' in data else None
        prompt = str(data['prompt'])
        times = data['controls'] if 'controls' in data else data['source_indices'] if 'source_indices' in data else np.arange(len(images))
    indices = (sample_uniform_indices(len(images), a.uniform) if a.uniform else
               sample_stride_indices(len(images), a.stride) if a.stride else np.arange(len(images)))
    reader = OpenPIReader(a.checkpoint, layer=a.layer, pi05=not a.pi0, layer_only=a.layer_only)
    features = []
    for i in range(0, len(indices), a.batch_size):
        ix = indices[i:i+a.batch_size]
        features.append(reader.encode(images[ix], None if wrists is None else wrists[ix], prompt))
    np.savez_compressed(a.output, features=np.concatenate(features), source_indices=times[indices])


if __name__ == '__main__':
    main()
