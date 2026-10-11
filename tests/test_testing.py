import sys

from tools.terminal import CommandRunner
from tools.testing import parse_pytest_counts, run_tests

PYTEST_CMD = [
    sys.executable,
    "-m",
    "pytest",
    "-q",
    "--tb=short",
    "-p",
    "no:cacheprovider",
]

PASAN = "def test_a():\n    assert True\n\ndef test_b():\n    assert 1 + 1 == 2\n"
UNO_FALLA = PASAN + "\ndef test_falla():\n    assert 1 == 2\n"


def test_parse_counts():
    counts = parse_pytest_counts("2 failed, 14 passed, 1 skipped in 0.50s")
    assert counts == {"failed": 2, "passed": 14, "skipped": 1}


def test_parse_counts_sin_tests():
    assert parse_pytest_counts("no tests ran in 0.01s") == {}


def test_run_tests_todo_ok(tmp_path):
    (tmp_path / "test_ejemplo.py").write_text(PASAN)
    result = run_tests(CommandRunner(tmp_path), PYTEST_CMD)
    assert result.status == "OK"
    assert result.passed == 2
    assert result.failed == 0


def test_run_tests_con_fallas(tmp_path):
    (tmp_path / "test_ejemplo.py").write_text(UNO_FALLA)
    result = run_tests(CommandRunner(tmp_path), PYTEST_CMD)
    assert result.status == "ERROR"
    assert result.passed == 2
    assert result.failed == 1
    assert any("test_falla" in name for name in result.failures)
    assert "Estado: ERROR" in result.to_text()


def test_run_tests_sin_tests_es_error(tmp_path):
    result = run_tests(CommandRunner(tmp_path), PYTEST_CMD)
    assert result.status == "ERROR"
    assert result.total == 0
