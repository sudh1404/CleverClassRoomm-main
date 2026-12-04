"""Runs inside a separate, isolated Python process (see sandbox.py). Do not import app code here.

Reads {"code", "function_name", "test_cases"} as JSON on stdin and prints
{"passed", "total", "results"} as JSON on stdout.
"""
import json
import sys

SAFE_BUILTINS = {
    name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
    for name in (
        "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "isinstance",
        "len", "list", "map", "max", "min", "pow", "range", "reversed", "round", "set", "sorted",
        "str", "sum", "tuple", "zip", "ValueError", "IndexError", "KeyError", "Exception",
    )
}


def _normalize(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (list, tuple)):
        return [_normalize(v) for v in value]
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in value.items()}
    return value


def main() -> None:
    payload = json.loads(sys.stdin.read())
    namespace = {"__builtins__": SAFE_BUILTINS}
    try:
        exec(payload["code"], namespace)
    except Exception as e:
        print(json.dumps({"error": f"code failed to load: {type(e).__name__}: {e}"}))
        return

    func = namespace.get(payload["function_name"])
    if not callable(func):
        print(json.dumps({"error": "function not found"}))
        return

    results = []
    for case in payload["test_cases"]:
        args = case.get("args", case.get("input", []))
        expected = case.get("expected_output", case.get("expected"))
        if not isinstance(args, (list, tuple)):
            args = [args]
        try:
            ok = _normalize(func(*args)) == _normalize(expected)
            results.append({"passed": ok})
        except Exception as e:
            results.append({"passed": False, "error": f"{type(e).__name__}: {e}"})

    print(json.dumps({"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}))


if __name__ == "__main__":
    main()
