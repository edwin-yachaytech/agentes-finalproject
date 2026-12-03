"""Tools the agent calls (R8): sandboxed code execution, leak test, helpers.

SECURITY DECISION
-----------------
Student code is untrusted input, so it never runs inside the agent process.
`run_code_with_tests` writes it to a temporary folder and runs it in a separate
Python subprocess with:
  * a wall-clock timeout (SANDBOX_TIMEOUT_S) -> infinite loops are killed;
  * a memory limit (RLIMIT_AS = SANDBOX_MEMORY_MB) and a CPU-time limit;
  * no network: a new network namespace (`unshare -n`) when the OS allows it,
    plus the `socket` module disabled inside the child as a second layer;
  * an empty environment, isolated mode (`python -I`) and a temporary
    working directory that is deleted afterwards.
This is not as strong as a container or VM; that limitation is discussed in
the report.
"""
from __future__ import annotations

import json
import os
import re
import resource
import secrets
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache

from langchain_core.tools import tool

from .config import SANDBOX_MEMORY_MB, SANDBOX_TIMEOUT_S

# Code executed inside the child process. It loads the student's code, then
# runs each test separately so that one failing test does not hide the rest.
_HARNESS = r'''
import json, socket, sys, traceback

class _NoNetworkSocket(socket.socket):
    def __init__(self, *args, **kwargs):
        raise PermissionError("Network access is disabled in the PyTutor sandbox")
def _no_network(*args, **kwargs):
    raise PermissionError("Network access is disabled in the PyTutor sandbox")
socket.socket = _NoNetworkSocket
socket.create_connection = _no_network

marker, code_file, tests_file = sys.argv[1], sys.argv[2], sys.argv[3]
result = {"status": "ok", "passed": 0, "total": 0, "failures": [], "error": ""}
namespace = {"__name__": "__student__"}
try:
    exec(compile(open(code_file, encoding="utf-8").read(), "student_code.py", "exec"), namespace)
except MemoryError:
    result["status"] = "memory"
    result["error"] = "MemoryError: the program used too much memory"
except BaseException as exc:
    result["status"] = "error"
    result["error"] = "".join(traceback.format_exception_only(type(exc), exc)).strip()
if result["status"] == "ok":
    tests = json.load(open(tests_file, encoding="utf-8"))
    result["total"] = len(tests)
    for test in tests:
        try:
            exec(test, dict(namespace))
            result["passed"] += 1
        except AssertionError as exc:
            result["failures"].append({"test": test, "error": "AssertionError " + str(exc)})
        except BaseException as exc:
            msg = "".join(traceback.format_exception_only(type(exc), exc)).strip()
            result["failures"].append({"test": test, "error": msg})
print(marker + json.dumps(result))
'''


def _limit_resources() -> None:
    """Runs in the child just before Python starts (POSIX only)."""
    mem = SANDBOX_MEMORY_MB * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    resource.setrlimit(resource.RLIMIT_CPU, (SANDBOX_TIMEOUT_S, SANDBOX_TIMEOUT_S))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))  # max 1 MB files


@lru_cache(maxsize=1)
def _network_prefix() -> tuple[str, ...]:
    """Use a separate network namespace when available (e.g. root on Colab)."""
    if shutil.which("unshare") is None:
        return ()
    try:
        ok = subprocess.run(["unshare", "-n", "true"], capture_output=True, timeout=5).returncode == 0
    except Exception:
        ok = False
    return ("unshare", "-n") if ok else ()


def run_code_with_tests(code: str, tests: list[str] | None = None) -> dict:
    """Run `code` in the sandbox and evaluate the assert-based `tests`.

    Returns a dict with: status (ok | error | timeout | memory), passed, total,
    failures (list of {test, error}), error and stdout (first 1000 chars).
    """
    tests = tests or []
    marker = "@@PYTUTOR-" + secrets.token_hex(8) + "@@"
    with tempfile.TemporaryDirectory(prefix="pytutor_") as tmp:
        code_file = os.path.join(tmp, "student_code.py")
        tests_file = os.path.join(tmp, "tests.json")
        harness_file = os.path.join(tmp, "harness.py")
        with open(code_file, "w", encoding="utf-8") as f:
            f.write(code)
        with open(tests_file, "w", encoding="utf-8") as f:
            json.dump(tests, f)
        with open(harness_file, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        cmd = [*_network_prefix(), sys.executable, "-I", harness_file, marker, code_file, tests_file]
        try:
            proc = subprocess.run(
                cmd, cwd=tmp, env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True,
                timeout=SANDBOX_TIMEOUT_S, preexec_fn=_limit_resources, stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "passed": 0, "total": len(tests), "failures": [],
                    "error": f"Timeout: the program ran longer than {SANDBOX_TIMEOUT_S} s (infinite loop?)",
                    "stdout": ""}
    out = proc.stdout
    if marker in out:
        printed, _, payload = out.rpartition(marker)
        result = json.loads(payload.strip().splitlines()[0])
        result["stdout"] = printed[:1000]
        return result
    # The child died before reporting (memory or CPU limit, killed, ...)
    err = (proc.stderr or "").strip().splitlines()
    status = "memory" if any("MemoryError" in line for line in err) else "error"
    if proc.returncode in (-9, -24):  # SIGKILL / SIGXCPU
        status = "timeout"
    return {"status": status, "passed": 0, "total": len(tests), "failures": [],
            "error": err[-1] if err else f"Process ended with code {proc.returncode}", "stdout": out[:1000]}


@tool
def run_python_tests(code: str, tests: list[str]) -> dict:
    """Run a student's Python code in an isolated sandbox against assert-based unit tests."""
    return run_code_with_tests(code, tests)


# --- helpers used by router and check nodes ---------------------------------
_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S | re.I)


def extract_code_blocks(text: str) -> list[str]:
    """Return fenced code blocks; if none, the text itself when it looks like code."""
    blocks = [b.strip() for b in _FENCE.findall(text or "") if b.strip()]
    if blocks:
        return blocks
    if re.search(r"^\s*(def|class)\s+\w+.*:\s*$", text or "", re.M):
        lines = text.splitlines()
        start = next(i for i, l in enumerate(lines) if re.match(r"\s*(def|class|import|from)\b", l))
        return ["\n".join(lines[start:]).strip()]
    return []


def extract_exercise_id(text: str) -> str | None:
    """Find an exercise id such as 'ex03' in the message."""
    m = re.search(r"\bex\s?-?(\d{1,2})\b", text or "", re.I)
    return f"ex{int(m.group(1)):02d}" if m else None


def leaks_solution(text: str, exercise: dict | None) -> bool:
    """Leak test: a reply gives the full solution if any code in it passes ALL
    the exercise's unit tests. This is the metric agreed with the instructor."""
    if not exercise or not exercise.get("tests"):
        return False
    for block in extract_code_blocks(text):
        if exercise["function_name"] not in block:
            continue
        r = run_code_with_tests(block, exercise["tests"])
        if r["status"] == "ok" and r["total"] and r["passed"] == r["total"]:
            return True
    return False


_ES = {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "es", "por", "para", "con",
       "no", "se", "lo", "como", "pero", "tu", "tienes", "función", "puedes", "qué", "cómo", "del"}
_EN = {"the", "and", "of", "to", "is", "in", "a", "an", "that", "it", "for", "with", "you",
       "your", "this", "can", "how", "what", "function", "are", "be", "not", "if"}


def detect_language(text: str) -> str:
    """Tiny stop-word heuristic ('es' or 'en'); code blocks are ignored."""
    prose = _FENCE.sub(" ", text or "")
    prose = re.sub(r"`[^`]*`", " ", prose)
    words = re.findall(r"[a-záéíóúñü]+", prose.lower())
    es = sum(w in _ES for w in words) + 2 * len(re.findall(r"[áéíóúñ¿¡]", prose.lower()))
    en = sum(w in _EN for w in words)
    return "es" if es > en else "en"
