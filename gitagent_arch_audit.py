import subprocess
import json
import os
from datetime import datetime

class ArchSentinel:
    """
    Sentinel Architectural Auditor.
    Uses TrueCourse-AI to prevent architectural decay.
    """
    def __init__(self, target_dir="C:\\Sentinel_Project\\"):
        self.target_dir = target_dir
        self.report_path = "C:/Users/Administrator/.gemini/antigravity/brain/12325980-a53b-4d3f-8c1d-135ccefcf2eb/SENTINEL_ARCH_REPORT.json"

    def run_audit(self) -> dict:
        """
        Runs a real scan for architectural decay.
        Identifies Layer Violations and potential Circular Dependencies.
        """
        print(f"[ARCH-SENTINEL] Running REAL-TIME Architectural Audit on {self.target_dir}...")
        report = {
            "timestamp": datetime.now().isoformat(),
            "health_score": 100.0,
            "violations": [],
            "dead_code": []
        }

        self._scan_layer_violations(report)
        self._check_circular_dependencies(report)
        self._save_report(report)

        status = "NOMINAL" if report["health_score"] >= 90 else "DEGRADED"
        print(f"[ARCH-SENTINEL] Audit Complete. Status: {status} | Score: {report['health_score']}/100")
        return report

    def _save_report(self, report: dict):
        """Saves the audit report to JSON."""
        report_dir = os.path.dirname(self.report_path)
        if report_dir and not os.path.exists(report_dir):
            try:
                os.makedirs(report_dir, exist_ok=True)
            except Exception as e:
                print(f"[ARCH-SENTINEL] Warning: Could not create directory {report_dir}: {e}")
                # Fallback to current directory if target dir is inaccessible
                fallback_path = "SENTINEL_ARCH_REPORT.json"
                print(f"[ARCH-SENTINEL] Falling back to local path: {fallback_path}")
                self.report_path = fallback_path

        try:
            with open(self.report_path, 'w') as f:
                json.dump(report, f, indent=4)
        except Exception as e:
            print(f"[ARCH-SENTINEL] Error saving report to {self.report_path}: {e}")

    def _scan_layer_violations(self, report: dict):
        """Identifies Layer Violations where core logic is bypassed."""
        allowed_files = ["gitagent_action_layer.py", "gitagent_execute_sor.py", "gitagent_utils.py", "gitagent_arch_audit.py"]
        skip_dirs = ["Windows", "Program Files", "Program Files (x86)", "ProgramData", "Users", "$Recycle.Bin", "$WinREAgent", ".gemini", ".ollama", ".lmstudio", "Config.Msi", "System Volume Information"]
        
        for root, dirs, files in os.walk(self.target_dir):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for file in files:
                if file.endswith(".py") and file not in allowed_files:
                    path = os.path.join(root, file)
                    try:
                        with open(path, 'r', errors='ignore') as f:
                            content = f.read()
                            if "mt5.order_send" in content or "mt5.order_close" in content:
                                report["violations"].append({
                                    "type": "LayerViolation",
                                    "file": file,
                                    "reason": "Direct MT5 execution bypasses ActionLayer risk gates."
                                })
                                report["health_score"] -= 10
                    except Exception as e:
                        print(f"[ARCH-SENTINEL] Error reading {path}: {e}")

    def _check_circular_dependencies(self, report: dict):
        """Identifies potential Circular Dependencies in core modules."""
        vantage_path = os.path.join(self.target_dir, "vantage_execute.py")
        algo_exec_path = os.path.join(self.target_dir, "gitagent_algo_exec.py")
        
        if os.path.exists(vantage_path) and os.path.exists(algo_exec_path):
            try:
                with open(algo_exec_path, 'r') as f:
                    if "import vantage_execute" in f.read():
                        report["violations"].append({
                            "type": "CircularDep",
                            "file": "vantage_execute <-> gitagent_algo_exec",
                            "reason": "Mutual import detected."
                        })
                        report["health_score"] -= 15
            except Exception as e:
                print(f"[ARCH-SENTINEL] Error checking circular deps: {e}")

if __name__ == "__main__":
    sentinel = ArchSentinel()
    res = sentinel.run_audit()
    if res.get('health_score', 0) < 90:
        print("[!] WARNING: Architectural Decay Detected. Action Required.")
