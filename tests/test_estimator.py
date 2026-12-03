"""Small deterministic numerical tests for the paper's estimator."""

import unittest

import numpy as np
from scipy.optimize import minimize

from pivot.estimator import (
    _loss_gradient,
    anchor_mask,
    bandwidth_grid,
    calibrate_scale,
    choose_bandwidth,
    fit_reference,
    kernel_logits,
    matching,
    reference_distances,
    sample_stride_indices,
    sample_uniform_indices,
    score_features,
    unit_features,
    weighted_median,
)


class EstimatorTests(unittest.TestCase):
    def test_sampling_and_original_phases(self):
        np.testing.assert_array_equal(sample_stride_indices(13, 5), [0, 5, 10, 12])
        np.testing.assert_array_equal(sample_uniform_indices(3, 5), [0, 0, 1, 2, 2])
        fit = fit_reference(np.eye(4), [0, 5, 10, 12])
        np.testing.assert_allclose(fit.phases, [0, 5/12, 10/12, 1])

    def test_mask_removes_neighbors_of_all_duplicates(self):
        # Node 1 shares its source with 2 and its feature with 5.
        z = np.eye(9)
        z[5] = z[1]
        positions = np.array([0, 1, 1, 3, 4, 5, 6, 7, 8])
        mask = anchor_mask(reference_distances(z), positions)
        np.testing.assert_array_equal(np.flatnonzero(mask[1]), [7, 8])
        self.assertFalse(mask[8, 7])

    def test_bandwidth_largest_tie(self):
        z = np.eye(5)
        d = reference_distances(z)
        phases = np.linspace(0, 1, 5)
        tau, _ = choose_bandwidth(d, phases, anchor_mask(d, np.arange(5)))
        self.assertEqual(tau, 16.0)
        np.testing.assert_allclose(bandwidth_grid(np.zeros((3, 3))),
                                   .01 * 2.0 ** np.arange(-3, 4))

    def test_bandwidth_against_direct_computation(self):
        angles = np.array([0., .2, .3, .65, .94, 1.2, 1.7])
        z = unit_features(np.column_stack([np.cos(angles), np.sin(angles)]))
        d = reference_distances(z)
        phases = np.linspace(0, 1, len(z))
        valid = anchor_mask(d, np.arange(len(z)))
        grid = bandwidth_grid(d)
        scores = []
        for tau in grid:
            errors = []
            for i in range(len(z)):
                a = valid[i]
                if a.any():
                    k = np.exp(-d[i, a] / (2 * tau))
                    errors.append(abs(k @ phases[a] / k.sum() - phases[i]))
            scores.append(np.mean(errors))
        expected = grid[np.flatnonzero(np.asarray(scores) <= min(scores) + 1e-14)[-1]]
        tau, _ = choose_bandwidth(d, phases, valid)
        self.assertEqual(tau, expected)

    def test_matching_logspace(self):
        q, c = matching(np.array([[1000., 1002.]]), .5)
        np.testing.assert_allclose(q[0], np.array([1., np.exp(-2)]) / (1 + np.exp(-2)))
        self.assertAlmostEqual(c[0], -1000 + np.log1p(np.exp(-2)) - np.log(2))

    def test_unidentified(self):
        fit = fit_reference(np.ones((8, 2)))
        self.assertEqual(fit.status, "unidentified")
        self.assertIsNone(fit.scale)
        self.assertAlmostEqual(fit.tau, .01)
        with self.assertRaisesRegex(ValueError, "unidentified"):
            score_features(fit, [1, 1])

    def test_weighted_median_interval_and_zero_scale(self):
        self.assertEqual(weighted_median(np.array([-1., 1.]), np.array([.5, .5])), 0.)
        scale, offset = calibrate_scale(np.array([.25, .25]), np.array([-1., -2.]),
                                        np.array([.5, .5]))
        self.assertEqual(scale, 0.)
        self.assertEqual(offset, -.25)
        # Nonzero boundary loss but an insufficient reason to widen prediction.
        delta = np.array([-.1, .1, .8])
        c = np.zeros(3)
        w = np.array([.01, .98, .01])
        scale, offset = calibrate_scale(delta, c, w)
        self.assertEqual(scale, 0.)
        self.assertEqual(offset, -.1)

    def test_positive_scale_against_independent_minimizer(self):
        delta = np.array([-.3, .1, .6, -.2, .4, .15])
        c = np.array([-1., -1., -1., -.2, -.2, -.2])
        w = np.array([.15, .3, .05, .2, .1, .2])
        s, d = calibrate_scale(delta, c, w)
        self.assertGreater(s, 0.)
        actual, ds, dd = _loss_gradient(delta, c, w, s, d)
        self.assertLess(abs(ds), 1e-9)
        self.assertLess(abs(dd), 1e-9)

        def risk(x):
            scale, offset = x
            v = (delta + offset + scale*c)/scale
            return np.sum(w * scale * (2*np.log(np.cosh(v/2)) + 2*np.log(2) - 1))

        result = minimize(risk, [0.3, 0.1], bounds=[(.001, 10.), (None, None)],
                          method="L-BFGS-B")
        self.assertTrue(result.success)
        self.assertAlmostEqual(actual, result.fun, places=8)

    def test_score_uses_full_reference_and_omits_offset(self):
        angles = np.linspace(0, np.pi, 24)
        features = np.column_stack([np.cos(angles), np.sin(angles)])
        fit = fit_reference(features)
        self.assertEqual(fit.status, "ok")
        self.assertGreater(fit.scale, 0.)
        self.assertNotEqual(fit.offset, 0.)
        query = np.array([-.1, .9])
        q_unit = query/np.linalg.norm(query)
        logits = -np.sum((fit.features - q_unit)**2, axis=-1)/(2*fit.tau)
        np.testing.assert_allclose(kernel_logits(fit, query), logits)
        k = np.exp(logits)
        phase = k @ fit.phases / k.sum()
        log_strength = np.log(k.mean())
        actual = score_features(fit, query)
        self.assertAlmostEqual(actual.phase, phase)
        self.assertAlmostEqual(actual.log_strength, log_strength)
        self.assertAlmostEqual(actual.progress, phase+fit.scale*log_strength)
        self.assertLess(score_features(fit, features[0]).progress, 0.)
        batch = score_features(fit, np.vstack([query, query*2]))
        np.testing.assert_allclose(batch.progress, [actual.progress]*2)

    def test_invalid_features(self):
        with self.assertRaises(ValueError):
            fit_reference(np.zeros((3, 2)))
        with self.assertRaises(ValueError):
            fit_reference(np.eye(3), [1, 0, 2])
        with self.assertRaises(ValueError):
            fit_reference(np.eye(3), [1, 1, 1])


if __name__ == "__main__":
    unittest.main()
