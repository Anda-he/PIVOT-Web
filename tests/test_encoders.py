import unittest

import numpy as np

from pivot.encoders.openvla import last_text_hidden, pool_openvla_views
from pivot.encoders.pi import normalize_groups, pool_image_tokens, pool_pi_groups, pool_pi_prefix


class EncoderTests(unittest.TestCase):
    def test_image_pool_spatial_order(self):
        tokens = np.arange(256, dtype=np.float32).reshape(1, 256, 1)
        result = pool_image_tokens(tokens)[0, :, 0]
        indices = np.arange(256).reshape(16, 16)
        expected = [indices[i:i+4,j:j+4].mean()
                    for i in range(0,16,4) for j in range(0,16,4)]
        np.testing.assert_array_equal(result, expected)

    def test_pi_prefix_groups_and_padding(self):
        rng = np.random.default_rng(7)
        hidden = rng.normal(size=(2, 773, 3)).astype(np.float32)
        valid = np.ones((2,773), dtype=bool)
        valid[:,512:768] = False
        valid[0,771:] = False
        valid[1,772:] = False
        result = pool_pi_prefix(hidden, valid)
        expected = normalize_groups(hidden[np.arange(2), [770,771]],
                    pool_image_tokens(hidden[:,:256]).reshape(2,-1),
                    pool_image_tokens(hidden[:,256:512]).reshape(2,-1))
        np.testing.assert_array_equal(result, expected)
        self.assertEqual(result.dtype, np.float32)
        np.testing.assert_allclose(np.linalg.norm(result, axis=1), 1., atol=1e-6)

    def test_group_balance_and_rejection(self):
        result = pool_pi_groups(np.arange(1, 67, dtype=np.float32).reshape(1,33,2))
        for group in [result[:,:2], result[:,2:34], result[:,34:]]:
            self.assertAlmostEqual(np.linalg.norm(group), 1/np.sqrt(3), places=6)
        with self.assertRaises(ValueError):
            pool_pi_groups(np.zeros((1,33,2)))

    def test_openvla_padded_text_and_image_tokens(self):
        hidden = np.arange(2*8*2).reshape(2,8,2)
        mask = [[True,True,True,False,False],[True,True,True,True,False]]
        np.testing.assert_array_equal(last_text_hidden(hidden, mask, 3),
                                      hidden[np.arange(2), [5,6]])
        result = pool_openvla_views([[2.,0.]], [[0.,20.]])
        np.testing.assert_allclose(result, [[1/np.sqrt(2),0.,0.,1/np.sqrt(2)]])


if __name__ == "__main__":
    unittest.main()
