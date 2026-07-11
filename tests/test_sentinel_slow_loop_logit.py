import numpy as np
import pytest
from opt.sentinel.production.sentinel_slow_loop import logit

def test_logit_standard_values():
    """Test standard probability inputs for logit."""
    # logit(0.5) should be exactly 0
    assert pytest.approx(logit(0.5)) == 0.0

    # logit(0.9) should be ln(0.9 / 0.1) = ln(9) ~= 2.1972245773362196
    assert pytest.approx(logit(0.9)) == np.log(9.0)

    # logit(0.1) should be ln(0.1 / 0.9) = ln(1/9) ~= -2.1972245773362196
    assert pytest.approx(logit(0.1)) == np.log(1.0 / 9.0)

def test_logit_edge_cases_clipping():
    """Test logit values at the boundary or outside bounds to verify clipping."""
    # Since p is clipped to [1e-5, 1.0 - 1e-5]:
    # logit(0.0) -> logit(1e-5) = ln(1e-5 / (1 - 1e-5))
    expected_clipped_low = np.log(1e-5 / (1.0 - 1e-5))
    assert pytest.approx(logit(0.0)) == expected_clipped_low
    assert pytest.approx(logit(-0.5)) == expected_clipped_low

    # logit(1.0) -> logit(1.0 - 1e-5) = ln((1 - 1e-5) / 1e-5)
    expected_clipped_high = np.log((1.0 - 1e-5) / 1e-5)
    assert pytest.approx(logit(1.0)) == expected_clipped_high
    assert pytest.approx(logit(1.5)) == expected_clipped_high

def test_logit_vectorized_support():
    """Test logit vectorized support on NumPy arrays."""
    inputs = np.array([0.0, 0.5, 1.0])
    expected_clipped_low = np.log(1e-5 / (1.0 - 1e-5))
    expected_clipped_high = np.log((1.0 - 1e-5) / 1e-5)

    outputs = logit(inputs)

    assert isinstance(outputs, np.ndarray)
    assert len(outputs) == 3
    assert pytest.approx(outputs[0]) == expected_clipped_low
    assert pytest.approx(outputs[1]) == 0.0
    assert pytest.approx(outputs[2]) == expected_clipped_high
