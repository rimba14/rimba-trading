import os
import threading
import time
try:
    import pytest
except ImportError:
    pytest = None
from tools.environments.base import BaseEnvironment, ProcessHandle

class MockProcess:
    def __init__(self, stdout_fd):
        self._stdout_fd = stdout_fd
        self._returncode = None
        self.pid = 12345

    def poll(self):
        return self._returncode

    def kill(self):
        pass

    def wait(self, timeout=None):
        return self._returncode

    @property
    def stdout(self):
        class MockStdout:
            def fileno(self_inner):
                return self._stdout_fd
            def close(self_inner):
                try:
                    os.close(self._stdout_fd)
                except OSError:
                    pass
        return MockStdout()

    @property
    def returncode(self):
        return self._returncode

class DummyEnv(BaseEnvironment):
    def _run_bash(self, cmd_string, **kwargs):
        pass
    def cleanup(self):
        pass

def test_drain_stops_after_process_exit_with_grandchild_output():
    """
    Verify that _wait_for_process stops draining shortly after the process
    exits, even if a grandchild process is still writing to the pipe.
    """
    r, w = os.pipe()
    proc = MockProcess(r)
    env = DummyEnv(cwd=".", timeout=5)

    def grandchild_writer():
        # 1. Write some initial data
        os.write(w, b"initial output\n")
        time.sleep(0.2)

        # 2. Main process "exits"
        proc._returncode = 0

        # 3. Grandchild continues writing for a while
        for i in range(20):
            try:
                os.write(w, f"grandchild output {i}\n".encode())
                time.sleep(0.1)
            except OSError:
                break

        os.close(w)

    writer_thread = threading.Thread(target=grandchild_writer, daemon=True)
    writer_thread.start()

    # This should return within ~300-500ms after proc._returncode is set,
    # NOT waiting for the full 2 seconds of grandchild output.
    start_time = time.monotonic()
    result = env._wait_for_process(proc, timeout=10)
    duration = time.monotonic() - start_time

    assert proc.poll() == 0
    assert "initial output" in result["output"]
    # It should have captured some but not necessarily all grandchild output
    assert "grandchild output" in result["output"]

    # The grandchild writes for 20 * 0.1 = 2 seconds.
    # The main process exits at 0.2s.
    # _wait_for_process should exit around 0.2s + ~0.3s = 0.5s.
    # If it hangs, it would take > 2s.
    assert duration < 1.5, f"Draining took too long: {duration:.2f}s"
    print(f"Draining finished in {duration:.2f}s")

if __name__ == "__main__":
    test_drain_stops_after_process_exit_with_grandchild_output()
