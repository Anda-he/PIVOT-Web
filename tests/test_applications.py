import hashlib
import unittest
import numpy as np
from pivot.action_selection import proposal_seed, random_candidate_index, proposal_noise
from pivot.metrics import voc0, kendall_tau_b, pairwise_accuracy
from pivot.estimator import fit_reference
from pivot.weighting import compute_bc_weights


class Applications(unittest.TestCase):
    def test_sampling(self):
        key = (7, 'libero_spatial', 'task', 5, 0)
        seed = proposal_seed(*key)
        random_seed = int.from_bytes(hashlib.sha256(f'{seed}/random'.encode()).digest()[:4], 'little')
        self.assertEqual(random_candidate_index(*key), np.random.default_rng(random_seed).integers(16))
        a = proposal_noise(*key)
        np.testing.assert_array_equal(a, np.random.default_rng(seed).standard_normal((16, 10, 32), dtype=np.float32))

    def test_metrics(self):
        self.assertAlmostEqual(voc0([1, 2, 3]), 1.)
        self.assertAlmostEqual(kendall_tau_b([3, 2, 1]), -1.)
        self.assertEqual(voc0([1, 1, 1]), 0.)
        self.assertEqual(pairwise_accuracy([0, 1], [1, 2]), .875)

    def test_bc_weights(self):
        def encode(x):
            return np.stack([np.cos(x), np.sin(x)], axis=-1)
        fit = fit_reference(encode(np.linspace(0, 1.2, 21)), np.arange(21)*5)
        weights = compute_bc_weights(fit, [encode(np.linspace(0, 1.2, 21)), encode(np.full(21,.2))])
        w = np.concatenate(weights)
        self.assertEqual(len(w), 20)
        self.assertTrue(np.all(w >= .05-1e-12))
        self.assertAlmostEqual(w.mean(), 1.)


if __name__ == '__main__':
    unittest.main()
