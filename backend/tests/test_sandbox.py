import asyncio

from app.agents.sandbox import extract_function_name, run_test_cases

CASES = [{"args": [2, 3], "expected": 5}, {"args": [-1, 1], "expected": 0}, {"args": [0, 0], "expected": 0}]


def run(code, cases=CASES, timeout=5.0):
    return asyncio.run(run_test_cases(code, cases, timeout_s=timeout))


def test_correct_code_passes_all_cases():
    result = run("def add(a, b):\n    return a + b\n")
    assert result["passed"] == 3 and result["pass_rate"] == 1.0


def test_partially_correct_code():
    result = run("def add(a, b):\n    return a + b if a > 0 else 99\n")
    assert result["passed"] == 1 and result["total"] == 3


def test_infinite_loop_is_killed_by_timeout():
    result = run("def add(a, b):\n    while True:\n        pass\n", timeout=1.0)
    assert "timed out" in result["error"] and result["pass_rate"] == 0.0


def test_imports_are_blocked():
    # Restricted builtins: the code cannot load, so grading falls back to the model.
    assert run("import os\ndef add(a, b):\n    return os.getpid()\n") is None


def test_exceptions_in_student_code_count_as_failures():
    result = run("def add(a, b):\n    return a / 0\n")
    assert result["passed"] == 0 and result["total"] == 3


def test_nothing_to_run():
    assert run("print('no function')") is None
    assert run("def f():\n    return 1\n", cases=[]) is None
    assert extract_function_name("def solve_it(x):\n  pass") == "solve_it"
