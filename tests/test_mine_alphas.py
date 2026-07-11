import sys
from unittest.mock import MagicMock

# Mock qlib and qlib.data to prevent import issues in environments without qlib
mock_qlib = MagicMock()
sys.modules["qlib"] = mock_qlib
sys.modules["qlib.data"] = MagicMock()

# Now import the target function
from opt.sentinel.research.mine_alphas import initialize_offline_factory

def test_initialize_offline_factory():
    # Reset mock to clean state
    mock_qlib.init.reset_mock()

    # Run the function
    initialize_offline_factory()

    # Assert qlib.init was called once with the specified parameters
    mock_qlib.init.assert_called_once_with(
        provider_uri="/app/data/qlib_bin",
        region="us"
    )
