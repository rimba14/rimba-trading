import pytest
import numpy as np
from unittest.mock import patch
from alpha_combiner import randomized_krylov_svd

def test_randomized_krylov_svd_happy_path():
    # Create a rank-2 matrix in 10x10 space
    np.random.seed(42)
    U_true = np.random.randn(10, 2)
    V_true = np.random.randn(2, 10)
    A = U_true @ V_true

    rank = 2
    U, S, Vt = randomized_krylov_svd(A, rank=rank)

    assert U.shape == (10, 2)
    assert S.shape == (2,)
    assert Vt.shape == (2, 10)

    # Check reconstruction
    A_reconstructed = (U * S) @ Vt
    # It's a randomized algorithm, so we don't expect perfection, but it should be close
    # Since A is exactly rank 2, it should be very close.
    np.testing.assert_array_almost_equal(A, A_reconstructed, decimal=5)

def test_randomized_krylov_svd_rank_exceeds_dimensions():
    A = np.random.randn(5, 5)
    rank = 10
    U, S, Vt = randomized_krylov_svd(A, rank=rank)

    # The code does U[:, :rank], if rank > dim, it just returns all columns
    assert U.shape[1] <= 5
    assert S.shape[0] <= 5
    assert Vt.shape[0] <= 5

def test_randomized_krylov_svd_1d_input():
    A = np.array([1, 2, 3])
    # This should trigger the absolute recovery fallback
    # Currently expected to fail due to Vt = np.eye(A.shape[1])
    try:
        U, S, Vt = randomized_krylov_svd(A, rank=1)
        assert U is not None
    except IndexError:
        pytest.fail("randomized_krylov_svd failed with IndexError on 1D input due to bug in fallback logic")
    except Exception as e:
        pytest.fail(f"randomized_krylov_svd raised unexpected exception: {e}")

def test_randomized_krylov_svd_primary_failure_fallback():
    A = np.random.randn(10, 10)
    # Mock QR to fail to trigger first fallback
    with patch('numpy.linalg.qr', side_effect=Exception("QR failed")):
        U, S, Vt = randomized_krylov_svd(A, rank=2)
        # Should fallback to np.linalg.svd
        assert U.shape == (10, 2)
        assert S.shape == (2,)
        assert Vt.shape == (2, 10)

def test_randomized_krylov_svd_total_failure_fallback():
    A = np.random.randn(10, 10)
    # Mock QR and SVD to fail to trigger absolute recovery fallback
    with patch('numpy.linalg.qr', side_effect=Exception("QR failed")):
        with patch('numpy.linalg.svd', side_effect=Exception("SVD failed")):
            U, S, Vt = randomized_krylov_svd(A, rank=2)
            # Should return identity/ones
            assert np.array_equal(U[:, :2], np.eye(10)[:, :2])
            assert np.array_equal(S[:2], np.ones(10)[:2])
            assert np.array_equal(Vt[:2, :], np.eye(10)[:2, :])
