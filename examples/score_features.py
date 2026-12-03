"""Fit one successful reference and score queries stored as NumPy arrays.

Usage: python examples/score_features.py reference.npz queries.npy
reference.npz must contain features (N,D) and source_indices (N,).
queries.npy or queries.npz (features key) contains query descriptors (M,D) from the same frozen encoder.
"""

import argparse
import sys

import numpy as np

from pivot.estimator import fit_reference, score_features


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("queries")
    parser.add_argument("--output", help="optional .npz file for score arrays")
    args = parser.parse_args()

    with np.load(args.reference, allow_pickle=False) as reference:
        fit = fit_reference(reference["features"], reference["source_indices"])
    print(f"Calibration: {fit.status}; tau={fit.tau:.8g}; "
          f"scale={fit.scale}; held-out MAE={fit.phase_mae}", file=sys.stderr)
    if fit.status != "ok":
        parser.exit(1, fit.reason + "\n")
    query = np.load(args.queries, allow_pickle=False)
    if hasattr(query, "files"):
        with query:
            query = query["features"]
    result = score_features(fit, query)
    values = np.column_stack([result.phase, result.log_strength, result.progress])
    np.savetxt(sys.stdout, values, delimiter=",", header="phase,log_strength,progress",
               comments="")
    if args.output:
        np.savez(args.output, phase=result.phase, log_strength=result.log_strength,
                 progress=result.progress)


if __name__ == "__main__":
    main()
