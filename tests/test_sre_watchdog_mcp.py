import pytest
from unittest.mock import patch, MagicMock, mock_open
import sys

# Mock mcp to avoid issues with FastMCP in environments where it's not installed
mcp_instance_mock = MagicMock()
def mock_tool(*args, **kwargs):
    def decorator(func):
        return func
    return decorator
mcp_instance_mock.tool = mock_tool

fastmcp_class_mock = MagicMock(return_value=mcp_instance_mock)

sys.modules['mcp'] = MagicMock()
sys.modules['mcp.server'] = MagicMock()
sys.modules['mcp.server.fastmcp'] = MagicMock()
sys.modules['mcp.server.fastmcp'].FastMCP = fastmcp_class_mock

# Now we can import the agent
from agents.sre_watchdog_mcp import restart_service, patch_codebase, analyze_traceback, update_constitution

def test_restart_service_success():
    # Mock subprocess.run for the kill command
    with patch("agents.sre_watchdog_mcp.subprocess.run") as mock_run:
        # Mock subprocess.Popen for the restart command
        with patch("agents.sre_watchdog_mcp.subprocess.Popen") as mock_popen:
            # Mock notifier
            with patch("agents.sre_watchdog_mcp.notifier.send_intervention_alert") as mock_notifier:
                result = restart_service("slow_loop")

                assert "Service slow_loop restart initiated." == result

                # Assert run was called for killing the process
                mock_run.assert_called_once()
                run_args = mock_run.call_args[0][0]
                assert "wmic" in run_args

                # Assert Popen was called
                mock_popen.assert_called_once()
                args, kwargs = mock_popen.call_args
                assert kwargs["shell"] is False
                assert isinstance(args[0], list)
                assert "SENTINEL RESTART: slow_loop" in args[0]
                assert "call venv\\Scripts\\activate && python sentinel_slow_loop.py" in args[0][-1]

                # Assert notifier was called
                mock_notifier.assert_called_once()
                assert "Restarted service `slow_loop`" in mock_notifier.call_args[0][0]

def test_restart_service_unknown_service():
    result = restart_service("unknown_service")

    assert "Error: No restart command defined for service 'unknown_service'." == result

def test_restart_service_exception():
    # Mock subprocess.Popen to raise an Exception
    with patch("agents.sre_watchdog_mcp.subprocess.Popen", side_effect=Exception("Test Error")):
        # Mock subprocess.run to not interfere
        with patch("agents.sre_watchdog_mcp.subprocess.run"):
            result = restart_service("fast_loop")

            assert "Error during restart: Test Error" in result

def test_patch_codebase_file_not_found():
    with patch("os.path.exists", return_value=False):
        result = patch_codebase("nonexistent_file.py", "old", "new")
        assert "Error: File nonexistent_file.py not found." in result

def test_patch_codebase_exact_match_not_found():
    """
    Test the error path where old_code_block is not found in the file content.
    This addresses the missing error path test for patch_codebase.
    """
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

def test_restart_service_safe_command_construction():
    with patch("agents.sre_watchdog_mcp.subprocess.run") as mock_run:
        with patch("agents.sre_watchdog_mcp.subprocess.Popen") as mock_popen:
            with patch("agents.sre_watchdog_mcp.notifier.send_intervention_alert"):
                # Use a service name that exists in the dictionary
                service_name = "slow_loop"
                result = restart_service(service_name)

                assert "Service slow_loop restart initiated." == result

                # Check how Popen was called
                args, kwargs = mock_popen.call_args

                # Ensure shell=False is used
                assert kwargs.get("shell") is False

                # Ensure it's a list
                cmd_list = args[0]
                assert isinstance(cmd_list, list)

                # Verify the command list contents
                assert "cmd.exe" == cmd_list[0]
                assert "/c" == cmd_list[1]
                assert "start" == cmd_list[2]
                assert f"SENTINEL RESTART: {service_name}" == cmd_list[3]
                assert "/D" == cmd_list[4]
                assert "C:\\Sentinel_Project" == cmd_list[5]
                assert "cmd" == cmd_list[6]
                assert "/k" == cmd_list[7]
                assert "call venv\\Scripts\\activate && python sentinel_slow_loop.py" == cmd_list[8]

                # Verify subprocess.run was called for wmic
                mock_run.assert_called_once()
                run_args, run_kwargs = mock_run.call_args
                assert isinstance(run_args[0], list)
                assert "wmic" == run_args[0][0]
                assert f"commandline like '%{service_name}%'" in run_args[0]

def test_restart_service_malicious_input():
    # Given the dictionary lookup, "malicious" input currently just returns an Error.
    result = restart_service("slow_loop\" & calc.exe & \"")
    assert "Error: No restart command defined" in result

def test_analyze_traceback_file_not_found():
    with patch("os.path.exists", return_value=False):
        result = analyze_traceback("slow_loop")
        assert "Error: Log for service 'slow_loop' not found" in result

def test_analyze_traceback_success():
    mock_content = "line1\nline2\nline3\n"
    with patch("os.path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=mock_content)):
            result = analyze_traceback("slow_loop")
            assert "line1\nline2\nline3\n" == result

def test_update_constitution_success():
    m_open = mock_open()
    with patch("builtins.open", m_open):
        result = update_constitution("new prompt")
        assert "Master Constitution updated successfully." == result
        m_open().write.assert_called_with("new prompt")

def test_update_constitution_exception():
    with patch("builtins.open", side_effect=Exception("Write error")):
        result = update_constitution("new prompt")
        assert "Error updating constitution: Write error" in result
