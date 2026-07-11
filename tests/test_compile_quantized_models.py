import sys
from unittest.mock import MagicMock, patch

def test_compile_quantized_models_timesfm():
    # Setup Mocks
    mock_torch = MagicMock()
    mock_timesfm_class = MagicMock()
    mock_model_class = MagicMock()

    # Configure mock for TimesFM
    mock_fp32_model = MagicMock()
    mock_timesfm_class.from_pretrained.return_value = mock_fp32_model

    # Configure mock for Kronos
    mock_kronos_model = MagicMock()
    mock_model_class.from_pretrained.return_value = mock_kronos_model

    # Inject mocks into sys.modules
    sys.modules["torch"] = mock_torch
    sys.modules["timesfm_internal"] = MagicMock()
    sys.modules["timesfm_internal.timesfm_2p5"] = MagicMock()
    sys.modules["timesfm_internal.timesfm_2p5.timesfm_2p5_torch"] = MagicMock()
    sys.modules["timesfm_internal.timesfm_2p5.timesfm_2p5_torch"].TimesFM_2p5_200M_torch = mock_timesfm_class
    sys.modules["timesfm_internal.configs"] = MagicMock()
    sys.modules["model"] = MagicMock()
    sys.modules["model"].Kronos = mock_model_class

    # Import the compilation functions
    import compile_quantized_models

    # Clear any previous call info
    mock_timesfm_class.from_pretrained.reset_mock()
    mock_model_class.from_pretrained.reset_mock()

    # Run compile_timesfm
    compile_quantized_models.compile_timesfm()

    # Verify TimesFM_2p5_200M_torch.from_pretrained was called with torch_compile=False
    mock_timesfm_class.from_pretrained.assert_called_once_with("google/timesfm-2.5-200m-pytorch", torch_compile=False)

    # Verify quantization was called
    assert mock_torch.ao.quantization.quantize_dynamic.called

    # Verify save was called
    assert mock_torch.save.called

    # Run compile_kronos
    compile_quantized_models.compile_kronos()

    # Verify Kronos.from_pretrained was called
    mock_model_class.from_pretrained.assert_called_once_with("NeoQuasar/Kronos-small")
