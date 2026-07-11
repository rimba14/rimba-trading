import numpy as np
import pytest
from unittest.mock import patch
from gitagent_algebraic_manifold import AlgebraicLatticeProjector

def test_transform_unfitted_raises_value_error():
    """Test that transform() raises ValueError if projector is not fitted."""
    projector = AlgebraicLatticeProjector(n_components=8)
    X = np.random.normal(size=(10, 50))
    with pytest.raises(ValueError, match="Projector must be fitted before transformation loops."):
        projector.transform(X)

def test_fit_and_transform_happy_path():
    """Test standard fit and transform flow (happy path)."""
    projector = AlgebraicLatticeProjector(n_components=8)
    X = np.random.normal(size=(100, 50))
    projector.fit(X)

    assert projector.projection_matrix is not None
    assert projector.projection_matrix.shape == (50, 8)

    X_projected = projector.transform(X)
    assert X_projected.shape == (100, 8)
    # Tanh bounds are [-1, 1]
    assert np.all(X_projected >= -1.0)
    assert np.all(X_projected <= 1.0)

def test_transform_fallback_on_exception():
    """Test that when an exception is raised in transform, it falls back to slicing X[:, :n_components]."""
    projector = AlgebraicLatticeProjector(n_components=8)
    X = np.random.normal(size=(10, 50))
    projector.fit(X)

    # Mock np.dot to raise an exception
    with patch("numpy.dot", side_effect=RuntimeError("Simulated linear algebra failure")):
        X_projected = projector.transform(X)

    # The fallback should return X[:, :self.n_components]
    expected_fallback = X[:, :8]
    assert np.array_equal(X_projected, expected_fallback)
