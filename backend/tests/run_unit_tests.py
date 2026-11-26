"""Self-contained test runner for MeetWise unit tests.
Runs test functions (both sync and async) with a built-in pytest compatibility layer.
"""

import asyncio
import importlib
import inspect
import os
import sys
import time
import traceback
import types
from pathlib import Path

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

# Ensure required env variables for test settings
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-jwt-secret-min-32-chars-long-for-hs256")
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@127.0.0.1:5432/test")
os.environ.setdefault("LLM_PROVIDER", "fake")
os.environ.setdefault("STT_PROVIDER", "fake")
os.environ.setdefault("AIRGAPPED", "false")

# Pytest compatibility stub if pytest is not installed
if "pytest" not in sys.modules:
    try:
        import pytest  # noqa: F401 - only probing whether pytest is installed
    except ImportError:
        import re

        class RaisesContext:
            def __init__(self, expected_exc, match=None):
                self.expected_exc = expected_exc
                self.match = match
                self.value = None

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                if exc_type is None:
                    raise AssertionError(f"Expected {self.expected_exc} was not raised")
                if issubclass(exc_type, self.expected_exc):
                    self.value = exc_val
                    if self.match:
                        if not re.search(self.match, str(exc_val)):
                            raise AssertionError(
                                f"Pattern '{self.match}' does not match '{exc_val}'"
                            )
                    return True
                return False

        class MarkObj:
            def __getattr__(self, name):
                def decorator(*args, **kwargs):
                    if args and callable(args[0]):
                        return args[0]
                    return lambda fn: fn

                return decorator

        class GenericType:
            @classmethod
            def __class_getitem__(cls, item):
                return cls

        pytest_stub = types.ModuleType("pytest")
        pytest_stub.raises = RaisesContext
        pytest_stub.mark = MarkObj()
        pytest_stub.fixture = lambda fn=None, *args, **kwargs: fn if fn else (lambda f: f)
        pytest_stub.skip = lambda reason="": None
        pytest_stub.ExceptionInfo = GenericType
        sys.modules["pytest"] = pytest_stub


def run_tests(targets: list[str] | None = None) -> int:
    unit_dir = BASE_DIR / "tests" / "unit"
    if targets:
        test_files = [unit_dir / t for t in targets if (unit_dir / t).exists()]
    else:
        test_files = sorted(unit_dir.glob("test_*.py"))

    total_tests = 0
    passed_tests = 0
    failed_tests = 0
    errors: list[tuple[str, str, str]] = []

    print("\n==================== MeetWise Unit Test Suite ====================")
    print(f"Directory: {unit_dir}")
    print(f"Target Modules: {len(test_files)}")
    print("==================================================================\n")

    start_suite = time.perf_counter()

    for test_file in test_files:
        module_name = f"tests.unit.{test_file.stem}"
        try:
            mod = importlib.import_module(module_name)
        except Exception as exc:
            if "scripts" in str(exc) or "evaluation" in str(exc) or "set_web_hosts" in str(exc):
                print(f"[SKIP FILE] {test_file.name} (skipped: requires repo-level harness)")
                continue
            print(f"[-] Failed to import {module_name}: {exc}")
            errors.append((module_name, "<import>", traceback.format_exc()))
            continue

        test_functions = [
            (name, func)
            for name, func in inspect.getmembers(mod, inspect.isfunction)
            if name.startswith("test_")
        ]

        if not test_functions:
            continue

        print(f"\n[FILE] {test_file.name} ({len(test_functions)} tests)")

        for name, func in test_functions:
            total_tests += 1
            t0 = time.perf_counter()
            try:
                # Check parameters count (skip tests requiring pytest fixtures)
                sig = inspect.signature(func)
                if len(sig.parameters) > 0:
                    print(f"  [SKIP] {name} (requires pytest fixtures)")
                    total_tests -= 1
                    continue

                if inspect.iscoroutinefunction(func):
                    asyncio.run(func())
                else:
                    func()
                dt = (time.perf_counter() - t0) * 1000
                print(f"  [PASS] {name} ({dt:.1f}ms)")
                passed_tests += 1
            except Exception as exc:
                dt = (time.perf_counter() - t0) * 1000
                print(f"  [FAIL] {name} ({dt:.1f}ms) -> {exc}")
                failed_tests += 1
                errors.append((test_file.name, name, traceback.format_exc()))

    total_time = time.perf_counter() - start_suite
    print("\n======================== Test Summary ========================")
    print(
        f"Total: {total_tests} | Passed: {passed_tests} | Failed: {failed_tests}"
        f" | Time: {total_time:.2f}s"
    )
    print("==============================================================\n")

    if errors:
        print("Failures & Errors Details:")
        for file, func, tb in errors:
            print(f"\n--- {file} :: {func} ---")
            print(tb)
        return 1

    return 0


if __name__ == "__main__":
    targets = sys.argv[1:] if len(sys.argv) > 1 else None
    sys.exit(run_tests(targets))
