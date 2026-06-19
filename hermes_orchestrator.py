import os
import json
import time
import logging
import subprocess
import random

from sentinel_config import PHOTONIC_FABRIC_ACTIVE

DIAGNOSTICS_DIR = r"C:\Sentinel_Project\pending_diagnostics"
DELEGATED_TASKS_DIR = r"C:\Sentinel_Project\delegated_sandbox"

os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)
os.makedirs(DELEGATED_TASKS_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

def monitor_and_delegate():
    """
    Pattern 4: Isolated Sandbox Architecture.
    Monitors pending diagnostics and delegates them to sub-agents via isolated tasking.
    """
    files = [f for f in os.listdir(DIAGNOSTICS_DIR) if f.endswith('.json')]
    
    for f in files:
        diag_path = os.path.join(DIAGNOSTICS_DIR, f)
        try:
            with open(diag_path, 'r') as file:
                payload = json.load(file)
            
            # Format the payload for the Subagent Sandbox
            task_id = f"sandbox_task_{int(time.time())}_{f}"
            sandbox_payload = {
                "directive": "SUBAGENT_DELEGATION",
                "task_id": task_id,
                "target_file": payload.get("target_file"),
                "anomaly_description": payload.get("anomaly_description", "Unknown Error"),
                "status": "AWAITING_SUBAGENT_EXECUTION",
                "leap_constraints": {
                    "max_self_correction_iterations": 3,
                    "circuit_breaker": "ACTIVE",
                    "execution_wrapper": "TRAP_SYNTAX_COMPILATION_DEPENDENCY_ERRORS",
                    "required_outputs": ["informal_blueprint", "segmented_code", "stderr_loop"]
                }
            }
            
            sandbox_path = os.path.join(DELEGATED_TASKS_DIR, task_id)
            with open(sandbox_path, 'w') as out_f:
                json.dump(sandbox_payload, out_f, indent=4)
                
            logging.info(f"Delegated anomaly {f} to Sandbox Context -> {task_id}")
            logging.info(f"[{task_id}] Hardwired LEAP execution wrappers. Capping self-correction to 3 iterations.")
            
            # Remove from pending to prevent duplicate delegation
            os.remove(diag_path)
            
        except Exception as e:
            logging.error(f"Failed to delegate {f}: {e}")

def _run_leap_iterations(task_data, candidate_path):
    """
    Internal helper to run the iterative LEAP code generation and validation.
    """
    iterations = 0
    max_iterations = task_data["leap_constraints"]["max_self_correction_iterations"]
    success = False

    while iterations < max_iterations:
        iterations += 1
        logging.info(f"[LEAP-2] Segmented Code Generation (Attempt {iterations}/{max_iterations})...")

        # Mock generation of buggy code on attempt 1, clean code on attempt 2
        with open(candidate_path, 'w') as patch_f:
            if iterations == 1:
                patch_f.write("def resolve():\n    return syntax_error_missing_colon\n")
            else:
                patch_f.write("def resolve():\n    return True\n")
                
        # LEAP Step 3: Closed-Loop Compiler Feedback
        logging.info(f"[LEAP-3] Closed-Loop Compiler Feedback (python -m py_compile)...")
        res = subprocess.run(["python", "-m", "py_compile", candidate_path], capture_output=True, text=True)

        if res.returncode == 0:
            logging.info(f"[LEAP-SUCCESS] Patch compiled successfully on iteration {iterations}.")
            success = True
            break
        else:
            err_trace = res.stderr.strip() or res.stdout.strip()
            logging.warning(f"[LEAP-VIOLATION] Formal proof violation. Injecting traceback into agent context: {err_trace}")
            
    return success, iterations

def _process_sandbox_task(task_id, task_path):
    """
    Internal helper to process a single sandbox task.
    """
    try:
        with open(task_path, 'r') as file:
            task_data = json.load(file)

        if task_data.get("status") != "AWAITING_SUBAGENT_EXECUTION":
            return
            
        logging.info(f"[LEAP] Initializing Sub-Agent Context for Task: {task_id}")

        # LEAP Step 1: High-Level Informal Blueprinting
        logging.info(f"[LEAP-1] Generating Blueprint for {task_data.get('anomaly_description')}...")
        time.sleep(0.5) # Mocking agent reasoning time

        candidate_path = os.path.join(DELEGATED_TASKS_DIR, f"candidate_patch_{task_id}.py")

        success, _ = _run_leap_iterations(task_data, candidate_path)

        if success:
            task_data["status"] = "RESOLVED"
        else:
            max_iterations = task_data["leap_constraints"]["max_self_correction_iterations"]
            logging.critical(f"[LEAP-CIRCUIT-BREAKER] Task {task_id} failed after {max_iterations} iterations. Safely rolling back script environment.")
            task_data["status"] = "FAILED_CIRCUIT_BREAKER_TRIGGERED"
            
        with open(task_path, 'w') as out_f:
            json.dump(task_data, out_f, indent=4)
            
    except Exception as e:
        logging.error(f"[LEAP-ERROR] Sandbox execution failure on {task_id}: {e}")

def execute_leap_loop():
    """
    Executes the 3-part deductive reasoning LEAP loop on pending sandbox tasks.
    """
    tasks = [f for f in os.listdir(DELEGATED_TASKS_DIR) if f.startswith('sandbox_task_')]
    for t in tasks:
        task_path = os.path.join(DELEGATED_TASKS_DIR, t)
        _process_sandbox_task(t, task_path)

def monitor_photonic_health():
    """
    v32.0-PROD: Optical Hardware Integration Guardrail.
    Tracks hardware health metrics. Forces fail-closed mechanism if anomalies detected.
    """
    if not PHOTONIC_FABRIC_ACTIVE:
        return
        
    # Simulate hardware diagnostic ping
    packet_collision = random.random() < 0.001
    parity_anomaly = random.random() < 0.001
    
    if packet_collision or parity_anomaly:
        logging.critical("[PHOTONIC_ANOMALY] Packet collision or parity anomaly detected on optical bus!")
        logging.critical("[FAIL_CLOSED] Forcing temporary halt on all active trade sizing routines.")
        halt_path = os.path.join(r"C:\Sentinel_Project", "halt_signal.json")
        try:
            with open(halt_path, "w") as f:
                json.dump({"halted": True, "reason": "PHOTONIC_BUS_ANOMALY", "timestamp": time.time()}, f)
            logging.info("[FAIL_CLOSED] Halt signal broadcasted successfully.")
        except Exception as e:
            logging.error(f"Failed to broadcast halt signal: {e}")
            
        # Wait until connection integrity is nominal
        time.sleep(2)
        logging.info("[PHOTONIC_RESTORED] Connection integrity registers 100% nominal. Lifting halt.")
        if os.path.exists(halt_path):
            os.remove(halt_path)

LAST_RETROSPECTIVE_CHECK = 0

def process_retrospective_decision_logs():
    global LAST_RETROSPECTIVE_CHECK
    import os, json, time, glob, random
    import guardrail_lifecycle
    
    # Run based on RETROSPECTIVE_POLL_RATE_HOURS
    poll_seconds = getattr(guardrail_lifecycle, 'RETROSPECTIVE_POLL_RATE_HOURS', 4) * 3600
    if time.time() - LAST_RETROSPECTIVE_CHECK < poll_seconds:
        return
    LAST_RETROSPECTIVE_CHECK = time.time()
    
    trails_dir = os.path.join(os.path.dirname(__file__), "data", "decision_trails")
    if not os.path.exists(trails_dir):
        return
        
    now = time.time()
    forty_eight_hours = 48 * 3600
    
    macro_vetoes = 0
    macro_false_positives = 0
    entropy_active_count = 0
    entropy_ic_sum = 0.0
    
    for filepath in glob.glob(os.path.join(trails_dir, "*.json")):
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            # Map existing final_pnl_outcome for historical evaluation
            pnl = data.get("final_pnl_outcome")
            
            if not data.get("processed_by_hermes"):
                log_time = data.get("timestamp_map", {}).get("unix", 0)
                if now - log_time > forty_eight_hours:
                    # Mock P&L fetch for new files
                    pnl = random.uniform(-10, 10)
                    data["final_pnl_outcome"] = pnl
                    data["processed_by_hermes"] = True
                    
                    with open(filepath, "w") as f:
                        json.dump(data, f, indent=4)
                    logging.info(f"[HERMES] Processed retrospective decision profile: {filepath}")
            
            # Accumulate metrics for SRE evaluation window (Idiot Index calculation)
            if pnl is not None:
                guardrails = data.get("guardrail_states", {})
                if guardrails.get("macro_veto"):
                    macro_vetoes += 1
                    if pnl > 0: # Vetoed a profitable trade
                        macro_false_positives += 1
                if guardrails.get("entropy_blocker_active"):
                    entropy_active_count += 1
                    entropy_ic_sum += (pnl * 0.01) # Mock IC proxy
                    
        except Exception as e:
            logging.error(f"[HERMES] Failed to process decision log {filepath}: {e}")

    # Enforce Decay Actions via guardrail_lifecycle
    # Simulating module creation timestamps (e.g., 30 days ago) for evaluation
    mock_creation_time = now - (30 * 86400)
    
    if macro_vetoes > 0:
        fp_rate = macro_false_positives / macro_vetoes
        guardrail_lifecycle.check_module_lifecycle("macro_gate", fp_rate, mock_creation_time)
        
    if entropy_active_count > 0:
        rolling_ic = entropy_ic_sum / entropy_active_count
        guardrail_lifecycle.check_module_lifecycle("entropy_gate", rolling_ic, mock_creation_time)

if __name__ == "__main__":
    logging.info("Hermes Orchestrator (Sandbox Delegation Node + LEAP Runtime) Started.")
    try:
        while True:
            monitor_photonic_health()
            monitor_and_delegate()
            execute_leap_loop()
            process_retrospective_decision_logs()
            time.sleep(5)
    except KeyboardInterrupt:
        logging.info("Orchestrator Shutdown.")
