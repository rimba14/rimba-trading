import pytest
import os
from unittest.mock import patch, mock_open, MagicMock
from agents.sre_watchdog_mcp import patch_codebase, restart_service, analyze_traceback, update_constitution, notifier

# --- SRENotifier tests ---

def test_sre_notifier_success():
    with patch("requests.post") as mock_post:
        notifier.send_intervention_alert("test message")
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert kwargs["json"]["embeds"][0]["description"] == "test message"

def test_sre_notifier_exception():
    with patch("requests.post", side_effect=Exception("Webhook Error")):
        with patch("logging.error") as mock_log:
            notifier.send_intervention_alert("test message")
            mock_log.assert_called_once()
            assert "SRE Webhook Exception: Webhook Error" in mock_log.call_args[0][0]

def test_sre_notifier_no_url():
    original_url = notifier.webhook_url
    notifier.webhook_url = None
    try:
        with patch("requests.post") as mock_post:
            notifier.send_intervention_alert("test message")
            mock_post.assert_not_called()
    finally:
        notifier.webhook_url = original_url

# --- analyze_traceback tests ---

def test_analyze_traceback_success():
    with patch("os.path.exists", return_value=True):
        log_content = "Line 1\nLine 2\nTraceback:\n  File \"foo.py\", line 10\n"
        with patch("builtins.open", mock_open(read_data=log_content)):
            result = analyze_traceback("slow_loop")
            assert log_content in result

def test_analyze_traceback_log_not_found():
    with patch("os.path.exists", return_value=False):
        result = analyze_traceback("unknown_service")
        assert "Error: Log for service 'unknown_service' not found" in result

def test_analyze_traceback_exception():
    with patch("os.path.exists", return_value=True):
        with patch("builtins.open", side_effect=Exception("Read Error")):
            result = analyze_traceback("slow_loop")
            assert "Error reading log: Read Error" in result

# --- patch_codebase tests ---

def test_patch_codebase_file_not_found():
    with patch("os.path.exists", return_value=False):
        result = patch_codebase("nonexistent_file.py", "old", "new")
        assert "Error: File nonexistent_file.py not found." in result

def test_patch_codebase_exact_match_not_found():
    with patch("os.path.exists", return_value=True):
        with patch("shutil.copy2"):
            # Mock open so that reading returns content without old_code_block
            with patch("builtins.open", mock_open(read_data="some other code")):
                result = patch_codebase("existing_file.py", "old", "new")
                assert "Error: Exact code block to replace not found in target file." in result

def test_patch_codebase_successful():
    with patch("os.path.exists", return_value=True):
        with patch("shutil.copy2") as mock_copy:
            m_open = mock_open(read_data="def foo():\n    return 'old'\n")
            with patch("builtins.open", m_open):
                with patch("agents.sre_watchdog_mcp.notifier.send_intervention_alert") as mock_alert:
                    result = patch_codebase("existing_file.py", "return 'old'", "return 'new'")

                    assert "Patch Applied successfully" in result
                    mock_copy.assert_called_once_with("existing_file.py", "existing_file.py.bak")
                    mock_alert.assert_called_once()

                    # Verify write was called with new content
                    handle = m_open()
                    handle.write.assert_called_with("def foo():\n    return 'new'\n")

def test_patch_codebase_exception_handling():
    with patch("os.path.exists", return_value=True):
        with patch("shutil.copy2", side_effect=Exception("Permission denied")):
            result = patch_codebase("existing_file.py", "old", "new")
            assert "Error during patching: Permission denied" in result

# --- restart_service tests ---

def test_restart_service_success():
    with patch("subprocess.run") as mock_run:
        with patch("subprocess.Popen") as mock_popen:
            with patch("agents.sre_watchdog_mcp.notifier.send_intervention_alert") as mock_notifier:
                service_name = "slow_loop"
                result = restart_service(service_name)

                assert f"Service {service_name} restart initiated." == result

                # Check wmic kill
                mock_run.assert_called_once()
                run_args = mock_run.call_args[0][0]
                assert "wmic" == run_args[0]
                assert f"commandline like '%{service_name}%'" in run_args

                # Check Popen restart
                mock_popen.assert_called_once()
                args, kwargs = mock_popen.call_args
                assert kwargs.get("shell") is False
                cmd_list = args[0]
                assert "cmd.exe" == cmd_list[0]
                assert f"SENTINEL RESTART: {service_name}" in cmd_list
                assert "call venv\\Scripts\\activate && python sentinel_slow_loop.py" == cmd_list[-1]

                # Check notifier
                mock_notifier.assert_called_once()
                assert f"Restarted service `{service_name}`" in mock_notifier.call_args[0][0]

def test_restart_service_unknown_service():
    result = restart_service("unknown_service")
    assert "Error: No restart command defined for service 'unknown_service'." == result

def test_restart_service_exception():
    with patch("subprocess.Popen", side_effect=Exception("Test Error")):
        with patch("subprocess.run"):
            result = restart_service("fast_loop")
            assert "Error during restart: Test Error" in result

def test_restart_service_malicious_input():
    result = restart_service("slow_loop\" & calc.exe & \"")
    assert "Error: No restart command defined" in result

# --- update_constitution tests ---

def test_update_constitution_success():
    m_open = mock_open()
    with patch("builtins.open", m_open):
        result = update_constitution("new constitution")
        assert "Master Constitution updated successfully." == result
        handle = m_open()
        handle.write.assert_called_once_with("new constitution")

def test_update_constitution_exception():
    with patch("builtins.open", side_effect=Exception("Write Error")):
        result = update_constitution("new constitution")
        assert "Error updating constitution: Write Error" in result
