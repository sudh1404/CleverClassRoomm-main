"""Run student code against test cases in a separate process with a timeout.

Student code never runs inside the API process: an infinite loop or crash only affects the
child process, which is killed after `timeout_s`. On Linux (and in Docker) the child also
gets CPU-time and memory limits. Builtins are restricted, so `import`, `open` and `eval`
are unavailable to the student code.
"""
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

RUNNER = Path(__file__).with_name("sandbox_runner.py")
MAX_MEMORY_BYTES = 256 * 1024 * 1024


def extract_function_name(code: str) -> Optional[str]:
    match = re.search(r"def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", code or "")
    return match.group(1) if match else None


def _limit_resources():  # pragma: no cover - only runs in the child process on POSIX
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))


async def run_test_cases(code: str, test_cases: list, timeout_s: float = 5.0) -> Optional[dict[str, Any]]:
    """Return {"passed", "total", "pass_rate"}, {"error": ...}, or None if there is nothing to run."""
    function_name = extract_function_name(code)
    if not test_cases or not function_name:
        return None

    payload = json.dumps({"code": code, "function_name": function_name, "test_cases": test_cases})
    kwargs = {}
    if sys.platform != "win32":
        kwargs["preexec_fn"] = _limit_resources

    def _run() -> subprocess.CompletedProcess:
        # subprocess.run in a worker thread works on every OS and event loop (incl. Windows).
        return subprocess.run(
            [sys.executable, "-I", str(RUNNER)],
            input=payload.encode(),
            capture_output=True,
            timeout=timeout_s,
            **kwargs,
        )

    try:
        proc = await asyncio.to_thread(_run)
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout_s:g}s", "passed": 0, "total": len(test_cases), "pass_rate": 0.0}

    try:
        result = json.loads(proc.stdout.decode() or "{}")
    except json.JSONDecodeError:
        return {"error": "sandbox crashed", "passed": 0, "total": len(test_cases), "pass_rate": 0.0}
    if "error" in result:
        return None  # code could not load (e.g. uses imports); let the model grade it alone
    result["pass_rate"] = result["passed"] / result["total"] if result["total"] else 0.0
    return result
