import sys
import unittest.mock as mock
import pytest

# Defensively mock MetaTrader5 and tp_placement_engine only if they are not already mocked/imported,
# to prevent overriding mocks from other test files during a full test suite run.
if 'MetaTrader5' not in sys.modules:
    mt5_mock = mock.MagicMock()
    mt5_mock.initialize.return_value = True
    sys.modules['MetaTrader5'] = mt5_mock

if 'tp_placement_engine' not in sys.modules:
    sys.modules['tp_placement_engine'] = mock.MagicMock()

# Now import profit_manager_v28_34 (reuses the cached module if loaded by other tests)
import profit_manager_v28_34 as pm

def test_psr_min_samples_is_25():
    """Verify that PSR_MIN_SAMPLES is set to a statistically significant value of 25."""
    assert pm.PSR_MIN_SAMPLES == 25

def test_calculate_psr_uses_min_samples():
    """Verify that calculate_psr delegates to gitagent_utils.calculate_psr with PSR_MIN_SAMPLES."""
    returns = [0.01] * 30

    # We patch the imported utils.calculate_psr inside profit_manager_v28_34 to verify correct delegation.
    # This works regardless of whether utils is mocked or real.
    with mock.patch("profit_manager_v28_34.utils.calculate_psr") as mock_calc:
        mock_calc.return_value = 0.95

        result = pm.calculate_psr(returns)

        # Verify the utility function was called with min_samples=pm.PSR_MIN_SAMPLES
        mock_calc.assert_called_once_with(returns=returns, min_samples=pm.PSR_MIN_SAMPLES)
        assert result == 0.95
